"""Comparar perfumes: bug KeyError 'clave', comparación local y comparación con IA (web) con identidad verificada. Todo simulado."""
import json
from pathlib import Path

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from scentpilot import comparacion, ia, usuario
from scentpilot.state import get_all

PAGINA = str(Path(__file__).resolve().parents[1] / "views" / "comparar_aromas.py")
FUENTES = [{"titulo": "Ficha Casa", "url": "https://casa.example/uno", "consultado": "2026-12-13"}]


@pytest.fixture
def real(monkeypatch):
    monkeypatch.setenv("SCENTPILOT_MODE", "AI_ENABLED")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "clave-falsa-de-prueba")
    ia.guardar_limites({"limite_solicitudes_dia": 50})


@pytest.fixture
def claves():
    """Dos del catálogo importado (sin notas) y una registrada a mano con datos olfativos."""
    _, cat, _ = get_all()
    ok, k = usuario.agregar_perfume("Manual Uno", "Casa Propia", "Eau de Parfum", [100], cat)
    assert ok
    return list(cat["clave"][:2]) + [k]


def abrir(sel):
    at = AppTest.from_file(PAGINA, default_timeout=90).run()
    assert not at.exception
    at.multiselect[0].set_value(sel).run()
    return at


@pytest.mark.parametrize("n", [2, 3])
def test_seleccionar_dos_y_tres_renderiza_sin_keyerror(claves, n):
    at = abrir(claves[-n:] if n == 2 else claves)           # n=2 incluye la registrada a mano; n=3 incluye metadatos faltantes
    assert not at.exception
    assert any(c.label == "Tipo de comparación" for c in at.radio)
    assert any("Datos que faltan" in m.value for m in at.markdown)            # perfumes sin metadatos: se declara, no se inventa
    at.radio(key="cmp_modo").set_value("ia").run()
    assert not at.exception and any(b.label == "Comparar con IA" for b in at.button)    # ficha_ia() ya recibe la clave canónica


def test_ficha_ia_recibe_claves_canonicas(claves):
    _, cat, _ = get_all()
    rows = cat.drop_duplicates("clave").set_index("clave", drop=False).loc[claves[:2]].reset_index(drop=True)
    assert [ia_["clave"] for ia_ in [__import__("scentpilot.ui_ia", fromlist=["x"]).ficha_ia(r) for _, r in rows.iterrows()]] == claves[:2]


def test_comparacion_local_determinista_sin_inventar():
    df = pd.DataFrame([
        {"clave": "A", "perfume": "A", "marca": "M", "acordes": ["Cítrico", "Amaderado"], "notas_salida": ["Limón"], "notas_corazon": [],
         "notas_fondo": [], "temporadas": ["Verano"], "ocasiones": [], "duracion": "Larga", "proyeccion": None, "familia": "Fresca", "publico": None},
        {"clave": "B", "perfume": "B", "marca": "M", "acordes": ["Cítrico", "Dulce"], "notas_salida": ["Limón"], "notas_corazon": [],
         "notas_fondo": [], "temporadas": ["Invierno"], "ocasiones": [], "duracion": "Corta", "proyeccion": None, "familia": "Fresca", "publico": None}])
    r = comparacion.comparar_local(df)
    assert r["compartido"]["acordes"] == ["Cítrico"] and r["compartido"]["notas_salida"] == ["Limón"] and r["compartido"]["temporadas"] == []
    assert any(x.startswith("Duración") for x in r["diferencias"]) and "proyección" in r["faltantes"]["A"]
    assert "%" not in " ".join(r["lecturas"])


def prov(texto, fuentes, n):
    def f(cfg, system, user, max_salida, busqueda):
        n.append({"busqueda": busqueda, "system": system, "user": json.loads(user)})
        return ia.Respuesta(json.dumps(texto), 1000, 500, 2, fuentes, cfg.modelo)
    return f


def _resp(claves, conc_b="EDP", confirmada_b=True):
    def perfil(k, conc, ok):
        marca, nombre, _c = (k.split(" | ") + ["", "", ""])[:3]
        return {"clave": k, "identidad": {"nombre": nombre, "marca": marca, "concentracion": conc, "confirmada": ok, "nota": None if ok else "No se halló"},
                "campos": {"acordes": {"valor": ["Cítrico"], "tipo": "verificado", "respaldo": ["https://casa.example/uno"]},
                           "duracion": {"valor": "Larga", "tipo": "reportado", "respaldo": []}}}
    return {"perfiles": [perfil(claves[0], "EDP", True), perfil(claves[1], conc_b, confirmada_b)], "notas_compartidas": [], "acordes_compartidos": ["Cítrico"],
            "diferencias": ["Uno es más fresco que el otro. Y el segundo es más"], "redundancia": "Algo redundantes.", "versatilidad": "Ambos versátiles.",
            "usos_complementarios": "Uno de día y otro de noche.", "complementariedad": "Se complementan.", "advertencias": []}


def test_comparacion_web_exige_busqueda_y_no_guarda_metadatos(real):
    k = ["Casa | Uno | EDP", "Casa | Dos | EDP"]
    n = []
    with pytest.raises(ia.ErrorIA) as e:
        ia.comparar_con_web([{"clave": x} for x in k], llamar=prov(_resp(k), [], n))
    assert e.value.codigo == "sin_busqueda" and n[0]["busqueda"] is True
    assert "nunca precios, tiendas" in n[0]["system"] and ia.consultar_cache("comparar_web:" + "|".join(sorted(k)), None) is None
    r = ia.comparar_con_web([{"clave": x} for x in k], llamar=prov(_resp(k), FUENTES, n))
    assert r.origen == "ia" and r.datos["diferencias"][0].endswith("más fresco que el otro.")      # texto cortado a oración completa
    v = ia.perfiles_verificados(r)
    assert v[k[0]]["ok"] and v[k[0]]["campos"]["acordes"]["estado"] == "verificado" and v[k[0]]["campos"]["duracion"]["estado"] == "reportado"
    assert ia.comparar_con_web([{"clave": x} for x in k], llamar=prov(_resp(k), FUENTES, n)).origen == "cache" and len(n) == 2


def test_identidad_no_confirmada_o_de_otra_concentracion_se_explica(real):
    k = ["Casa | Uno | EDP", "Casa | Dos | EDP"]
    r = ia.comparar_con_web([{"clave": x} for x in k], llamar=prov(_resp(k, conc_b="EDT", confirmada_b=True), FUENTES, []))
    v = ia.perfiles_verificados(r)
    assert v[k[0]]["ok"] and not v[k[1]]["ok"] and any("Concentración distinta" in m for m in v[k[1]]["motivos"])


def test_pagina_ia_no_consulta_al_seleccionar_y_usa_investigacion_previa(real, claves, monkeypatch):
    n = []
    monkeypatch.setattr(ia, "llamar_anthropic", lambda cfg, s, u, m, b: n.append(b) or ia.Respuesta(json.dumps(_resp(claves[:2])), 10, 10, 1, FUENTES, cfg.modelo))
    at = abrir(claves[:2])
    at.radio(key="cmp_modo").set_value("ia").run()
    at.checkbox(key="cmp_web").set_value(True).run()
    assert not at.exception and not n                                          # seleccionar / marcar casillas no consulta
    [b for b in at.button if b.label == "Comparar con IA"][0].click().run()
    assert not at.exception and n == [True]
    assert any("Lo investigado" in m.value for m in at.markdown)
    at.run()
    assert n == [True]


def test_modo_simulado_ia_no_llama_ni_guarda(claves, monkeypatch):
    monkeypatch.setattr(ia, "llamar_anthropic", lambda *a, **k: pytest.fail("no debe llamar"))
    at = abrir(claves[:2])
    at.radio(key="cmp_modo").set_value("ia").run()
    assert at.checkbox(key="cmp_web").disabled
    [b for b in at.button if b.label == "Comparar con IA"][0].click().run()
    assert not at.exception


# ------------------------------------------------------------------ respuestas mal formadas (error real: «se esperaba una lista»)
K3 = ["Afnan | 9PM Night Out | EDP", "Ahuja | Moon Whisper | EDP", "Al Haramain | Emotion Irisee | Extrait"]


def _perfil(k, **campos):
    marca, nombre, c = k.split(" | ")
    base = {"acordes": {"valor": ["Cítrico"], "tipo": "verificado", "respaldo": ["https://casa.example/uno"]}}
    base.update(campos)
    return {"clave": k, "identidad": {"nombre": nombre, "marca": marca, "concentracion": c, "confirmada": True}, "campos": base}


def _resp3(**cambios):
    d = {"perfiles": [_perfil(k) for k in K3], "notas_compartidas": [], "acordes_compartidos": ["Cítrico"], "diferencias": ["Distintos."],
         "redundancia": "Poca.", "versatilidad": "Alta.", "usos_complementarios": "Día y noche.", "complementariedad": "Se complementan.", "advertencias": []}
    d.update(cambios)
    return d


@pytest.mark.parametrize("n", [2, 3])
def test_formas_alternativas_se_normalizan_sin_perder_verificacion(real, n):
    k = K3[:n]
    perfiles = {x: _perfil(x, acordes={"valor": "Cítrico, Amaderado", "tipo": "verificado", "respaldo": "https://casa.example/uno"},
                           notas_salida={"valor": None, "tipo": "interpretacion"}) for x in k}                  # dict por clave, textos en vez de listas
    r = ia.comparar_con_web([{"clave": x} for x in k], llamar=prov(_resp3(perfiles=perfiles, diferencias=[{"aspecto": "Intensidad", "detalle": "Uno es más fuerte."}],
                                                                      acordes_compartidos="Cítrico; Amaderado", advertencias=None), FUENTES, []))
    v = ia.perfiles_verificados(r)
    assert set(v) == set(k) and all(x["ok"] for x in v.values())
    assert v[k[0]]["campos"]["acordes"]["valor"] == ["Cítrico", "Amaderado"] and v[k[0]]["campos"]["acordes"]["estado"] == "verificado"   # la fuente sigue exigida
    assert r.datos["diferencias"] == ["Intensidad: Uno es más fuerte."] and r.datos["acordes_compartidos"] == ["Cítrico", "Amaderado"] and r.datos["advertencias"] == []


def test_clave_alterada_se_asocia_solo_por_identidad_y_confirmada_debe_ser_booleana(real):
    k = K3[:2]
    p0 = _perfil(k[0]); p0["clave"] = "otra clave"
    p1 = _perfil(k[1]); p1["identidad"]["confirmada"] = "true"                  # texto, no booleano: no cuenta como confirmada
    r = ia.comparar_con_web([{"clave": x} for x in k], llamar=prov(_resp3(perfiles=[p0, p1]), FUENTES, []))
    v = ia.perfiles_verificados(r)
    assert v[k[0]]["ok"] and not v[k[1]]["ok"]
    assert any("no pudo confirmar" in m for m in v[k[1]]["motivos"])


@pytest.mark.parametrize("malo,campo", [
    ({"perfiles": "texto"}, "perfiles"),
    ({"perfiles": [{**_perfil(K3[0]), "campos": {"acordes": {"valor": {"a": 1}, "tipo": "verificado"}}}, _perfil(K3[1])]}, "perfiles[0].campos.acordes.valor"),
    ({"perfiles": [_perfil(K3[0]), _perfil(K3[1], acordes={"valor": ["x"], "respaldo": {"u": 1}})]}, "perfiles[1].campos.acordes.respaldo"),
    ({"perfiles": [{**_perfil(K3[0]), "identidad": "Afnan"}, _perfil(K3[1])]}, "perfiles[0].identidad"),
    ({"diferencias": {"a": "b"}}, "diferencias"),
    ({"redundancia": {"a": "b"}}, "redundancia"),
    ({"advertencias": 3}, "advertencias"),
])
def test_estructura_invalida_error_descriptivo_con_costo_registrado_y_sin_reintento(real, tmp_path, malo, campo):
    n = []
    with pytest.raises(ia.ErrorIA) as e:
        ia.comparar_con_web([{"clave": x} for x in K3[:2]], llamar=prov(_resp3(**malo), FUENTES, n))
    assert e.value.codigo == "respuesta_invalida" and f"«{campo}»" in e.value.mensaje and "no se reintenta automáticamente" in e.value.mensaje
    assert len(n) == 1 and ia.resumen_uso()["total"] == 1                       # una sola solicitud y ya contabilizada (tokens consumidos)
    assert ia.consultar_cache("comparar_web:" + "|".join(sorted(K3[:2])), None) is None
    diag = json.loads((Path(ia._dir(None)) / "ia_errores.json").read_text(encoding="utf-8"))
    assert campo in diag[-1]["detalle"] and "Afnan" not in json.dumps(diag)   # solo campo y tipo, sin el contenido recibido


def test_pagina_muestra_el_campo_que_fallo_con_dos_y_tres_perfumes(real, claves, monkeypatch):
    for sel in (claves[:2], claves):
        malo = _resp3(perfiles=[{**_perfil(K3[0]), "campos": {"acordes": {"valor": {"x": 1}}}}])
        monkeypatch.setattr(ia, "llamar_anthropic", lambda cfg, s, u, m, b: ia.Respuesta(json.dumps(malo), 10, 10, 1, FUENTES, cfg.modelo))
        at = abrir(sel)
        at.radio(key="cmp_modo").set_value("ia").run()
        at.checkbox(key="cmp_web").set_value(True).run()
        [b for b in at.button if b.label == "Comparar con IA"][0].click().run()
        assert not at.exception and any("«perfiles[0].campos.acordes.valor»" in e.value for e in at.error)


# ------------------------------------------------------------------ tabla enriquecida, revisión individual y coherencia
def _resp_para(claves, ok=(True, True)):
    from scentpilot.verificacion import identidad_de_clave
    perfiles = []
    for k, conf in zip(claves, ok):
        i = identidad_de_clave(k)
        perfiles.append({"clave": k, "identidad": {"nombre": i["nombre"], "marca": i["marca"], "concentracion": i["concentracion"], "confirmada": conf,
                                                    "nota": None if conf else "No se halló esa edición"},
                         "campos": {"acordes": {"valor": ["Cítrico", "Fresco"], "tipo": "verificado", "respaldo": ["https://casa.example/uno"]},
                                    "duracion": {"valor": "Larga", "tipo": "reportado", "respaldo": []},
                                    "temporadas": {"valor": ["Verano"], "tipo": "interpretacion", "respaldo": []}}})
    return _resp3(perfiles=perfiles, advertencias=["La identidad fue confirmada en las fuentes.", "Faltan datos de proyección."])


def _fila(clave, **meta):
    import pandas as pd
    return pd.DataFrame([{"clave": clave, "perfume": "P", "marca": "M", **{c: None for c in comparacion.CAMPOS_TABLA}, **meta}])


def test_tabla_enriquecida_distingue_procedencias_y_no_mezcla_identidades_sin_confirmar(real):
    k = ["Casa | Uno | EDP", "Casa | Dos | EDP"]
    r = ia.comparar_con_web([{"clave": x} for x in k], llamar=prov(_resp_para(k, ok=(True, False)), FUENTES, []))
    import pandas as pd
    rows = pd.concat([_fila(k[0], acordes=["Amaderado"]), _fila(k[1])], ignore_index=True)
    t = comparacion.tabla_enriquecida(rows, r)
    c = t["celdas"]
    assert c[(k[0], "acordes")]["origen"] == "registrado" and c[(k[0], "acordes")]["valor"] == ["Amaderado"]       # lo registrado se conserva
    assert c[(k[0], "acordes")]["ia"]["valor"] == ["Cítrico", "Fresco"]                                            # la IA solo se anota aparte
    assert c[(k[0], "duracion")]["origen"] == "reportado" and c[(k[0], "temporadas")]["origen"] == "provisional"
    assert c[(k[0], "familia")]["origen"] == "no_disponible"
    assert all(c[(k[1], f)]["origen"] == "no_disponible" for f in comparacion.CAMPOS_TABLA)                          # identidad sin confirmar: ni un dato
    assert t["sin_confirmar"] == [k[1]] and t["provisionales"][k[1]]["acordes"]["valor"] == ["Cítrico", "Fresco"]
    assert comparacion.tabla_enriquecida(rows, None)["celdas"][(k[0], "acordes")]["origen"] == "registrado"


def test_narrativa_coherente_con_la_verificacion_de_identidad(real):
    k = ["Casa | Uno | EDP", "Casa | Dos | EDP"]
    r = ia.comparar_con_web([{"clave": x} for x in k], llamar=prov(_resp_para(k, ok=(True, False)), FUENTES, []))
    s = ia.narrativa_segura(r, k)
    assert s["provisional"] and s["sin_confirmar"] == [k[1]] and s["advertencias"] == ["Faltan datos de proyección."]   # la afirmación contradictoria se descarta
    r2 = ia.comparar_con_web([{"clave": x} for x in k], forzar=True, llamar=prov(_resp_para(k), FUENTES, []))
    assert not ia.narrativa_segura(r2, k)["provisional"] and len(ia.narrativa_segura(r2, k)["advertencias"]) == 2


def test_textos_no_se_cortan_a_media_palabra_ni_a_media_oracion():
    largo = "Es un aroma fresco y versátil para el día. " * 30
    t = ia._txt(largo, 100)
    assert len(t) <= 101 and t.endswith(".")
    sin_punto = ia._txt("palabra larga " * 20, 50)
    assert sin_punto.endswith("…") and not sin_punto[:-1].endswith("palab")
    assert ia.terminar_natural("Primera oración. Segunda cortada a me") == "Primera oración."          # resultados viejos ya guardados
    assert ia._lista(["x" * 5 + " " + "y" * 200], 3, 40)[0].endswith("…")


def test_pagina_tabla_se_actualiza_desde_cache_y_se_guarda_solo_lo_aprobado(real, claves, monkeypatch):
    import json as _j
    llamadas = []
    sel = claves[:2]
    monkeypatch.setattr(ia, "llamar_anthropic", lambda cfg, s, u, m, b: llamadas.append(b) or ia.Respuesta(_j.dumps(_resp_para(sel)), 10, 10, 1, FUENTES, cfg.modelo))
    at = abrir(sel)
    at.radio(key="cmp_modo").set_value("ia").run()
    at.checkbox(key="cmp_web").set_value(True).run()
    [b for b in at.button if b.label == "Comparar con IA"][0].click().run()
    assert not at.exception and llamadas == [True]
    tabla = next(m.value for m in at.markdown if "sp-cmp" in m.value)
    assert "sp-tag verificado" in tabla and "sp-tag reportado" in tabla and "sp-tag provisional" in tabla and "No disponible" in tabla
    assert not (Path(usuario.USER) / "metadatos.json").exists()                          # nada se guarda solo
    # una sesión nueva muestra la tabla enriquecida desde la caché, sin otra solicitud pagada
    at2 = abrir(sel)
    assert "sp-tag verificado" in next(m.value for m in at2.markdown if "sp-cmp" in m.value) and llamadas == [True]
    at2.toggle(key="cmp_tabla_ia").set_value(False).run()
    assert "sp-tag" not in next(m.value for m in at2.markdown if "sp-cmp" in m.value)      # modo local intacto
    # revisión individual: se aprueba un campo de UN perfume
    at.radio(key="cmp_modo").set_value("ia").run()
    [b for b in at.button if b.label == "Revisar y guardar información en el catálogo"][0].click().run()
    assert not at.exception
    assert not (Path(usuario.USER) / "metadatos.json").exists()                          # revisar no guarda
    at.checkbox(key="cmprv_0_ck_duracion").set_value(False)                              # aprobación campo por campo (dentro del formulario)
    at.checkbox(key="cmprv_0_ck_temporadas").set_value(False)
    [b for b in at.button if b.label == "Guardar lo seleccionado"][0].click().run()
    meta = _j.loads((Path(usuario.USER) / "metadatos.json").read_text(encoding="utf-8"))
    assert meta[sel[0]]["acordes"] == ["Cítrico", "Fresco"] and "duracion" not in meta[sel[0]] and sel[1] not in meta and llamadas == [True]
