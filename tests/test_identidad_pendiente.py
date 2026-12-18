"""Identidad faltante vs. contradictoria en «Investigar con IA»: confirmación manual local (sin API), guardado selectivo,
refresco de la ficha y reutilización por ADN, comparación y asesor. Sin red, sin claves y con carpetas temporales."""
import json

import pytest

from scentpilot import adn, comparacion, herramientas as H, ia, personal, usuario, verificacion as v
from tests.test_asesor import HOY, _d, _offers
from tests.test_asesor import _cat as _catalogo

K = "Afnan | Turathi Blue | EDP"
FUENTES = [{"titulo": "Afnan Turathi Blue Eau de Parfum", "url": "https://resena.example/turathi", "consultado": "2026-12-16"},
           {"titulo": "Turathi Blue - ficha", "url": "https://ficha.example/turathi", "consultado": "2026-12-16"}]
FECHA = "2026-12-16T10:00:00"


def datos(conc=None, confirmada=False, **ident):
    """Caso real: la IA investigó bien, pero omitió la concentración en la identidad estructurada."""
    campos = {c: {"valor": [] if c in ia.CAMPOS_LISTA else None, "tipo": "interpretacion", "respaldo": []} for c in ia.CAMPOS_INVESTIGACION}
    campos.update({
        "familia": {"valor": "Aromática", "tipo": "verificado", "respaldo": ["https://resena.example/turathi"]},
        "acordes": {"valor": ["Cítrico", "Amaderado"], "tipo": "reportado", "respaldo": []},
        "notas_salida": {"valor": ["Bergamota"], "tipo": "verificado", "respaldo": ["https://ficha.example/turathi"]},
        "notas_fondo": {"valor": ["Ámbar"], "tipo": "verificado", "respaldo": []},
        "duracion": {"valor": "Larga", "tipo": "reportado", "respaldo": []},
        "proyeccion": {"valor": "Moderada", "tipo": "reportado", "respaldo": []},
        "temporadas": {"valor": ["Verano"], "tipo": "interpretacion", "respaldo": []},
        "ocasiones": {"valor": ["Diario"], "tipo": "interpretacion", "respaldo": []},
        "publico": {"valor": "Unisex", "tipo": "reportado", "respaldo": []},
        "tendencia_olfativa": {"valor": "Masculina", "tipo": "reportado", "respaldo": []},
        "descripcion": {"valor": "Un aroma fresco y amaderado.", "tipo": "interpretacion", "respaldo": [], "notas_mencionadas": []}})
    return {"identidad": {"nombre": "Turathi Blue", "marca": "Afnan", "concentracion": conc, "edicion": None,
                          "confirmada": confirmada, "nota": None, **ident}, "campos": campos, "contradicciones": [], "advertencias": []}


def _guardar_cache(d, base):
    ia._guardar_cache(f"investigar:{K}", "h", ia.Resultado(d, "ia", FECHA, "modelo-falso", FUENTES, True, 0.1234), base)


def _res(d=None):
    return ia.Resultado(d or datos(), "cache", FECHA, "modelo-falso", FUENTES, True, 0.1234)


# ------------------------------------------------------------------ faltante vs. contradictorio
def test_concentracion_omitida_es_pendiente_y_resoluble_no_contradictoria():
    i = v.evaluar(datos(), FUENTES, K)["identidad"]
    assert i["estado"] == "pendiente" and i["resoluble"] and not i["ok"] and not i["contradicciones"]
    assert any("no indicó la concentración" in m for m in i["faltantes"])
    ev = v.evaluar(datos(), FUENTES, K)
    assert not ev["guardable"] and ev["campos"]["notas_salida"]["estado"] == "verificado"      # la propuesta se calcula aun pendiente


def test_titulo_de_fuente_es_evidencia_orientativa_no_prueba():
    assert not v.evaluar(datos(), FUENTES, K)["identidad"]["ok"]                                # el título «Eau de Parfum» no confirma nada
    e = v.evidencia_identidad(FUENTES, K)
    assert e[0]["concentraciones"] == ["EDP"] and e[0]["coincide"] is True and e[1]["coincide"] is None


def test_contradiccion_explicita_edt_vs_edp_sigue_bloqueada(tmp_path):
    d = datos("EDT", confirmada=True)
    i = v.evaluar(d, FUENTES, K)["identidad"]
    assert i["estado"] == "contradictoria" and not i["resoluble"] and any("EDT" in m for m in i["contradicciones"])
    with pytest.raises(ia.ErrorIA) as e:
        ia.confirmar_identidad(K, _res(d), tmp_path)                                            # no se puede «forzar» a mano
    assert e.value.codigo == "identidad"
    assert not (tmp_path / ia.CONFIRMACIONES).exists()
    d2 = datos(None)
    d2["identidad"]["nombre"] = "Turathi Brown"                                                 # otro nombre + concentración omitida: tampoco
    assert v.evaluar(d2, FUENTES, K)["identidad"]["estado"] == "contradictoria"
    with pytest.raises(ia.ErrorIA):
        ia.confirmar_identidad(K, _res(d2), tmp_path)


def test_variante_sin_concentracion_no_es_resoluble(tmp_path):
    assert v.evaluar(datos(), FUENTES, "Afnan | Turathi Blue | ")["identidad"]["estado"] == "no_resoluble"


# ------------------------------------------------------------------ confirmación manual sin consumir la API
def test_confirmacion_manual_es_local_y_conserva_la_investigacion(tmp_path):
    _guardar_cache(datos(), tmp_path)
    previo = ia.cache_investigacion(K, tmp_path)                                                # reutiliza la investigación guardada
    assert not ia.evaluar_investigacion(K, previo, tmp_path)["identidad"]["ok"]
    # conftest bloquea cualquier cliente/red real: si esto consultara la API, la prueba fallaría
    ia.confirmar_identidad(K, previo, tmp_path)
    ev = ia.evaluar_investigacion(K, ia.cache_investigacion(K, tmp_path), tmp_path)
    assert ev["identidad"]["ok"] and ev["identidad"]["modo"] == "manual" and ev["guardable"]
    c = ia.cache_investigacion(K, tmp_path)                                                     # investigación original intacta
    assert (c.fecha, c.costo_usd, c.fuentes, c.datos) == (FECHA, 0.1234, FUENTES, datos())
    assert not (tmp_path / "ia_uso.json").exists()                                              # sin uso ni costo nuevos


def test_confirmacion_no_sobrevive_a_una_investigacion_nueva_ni_al_revocar(tmp_path):
    ia.confirmar_identidad(K, _res(), tmp_path)
    nueva = ia.Resultado(datos(), "ia", "2026-12-18T09:00:00", "m", FUENTES)
    assert ia.confirmacion_identidad(K, nueva, tmp_path) is None and not ia.evaluar_investigacion(K, nueva, tmp_path)["identidad"]["ok"]
    assert ia.confirmacion_identidad(K, _res(), tmp_path)
    ia.revocar_confirmacion(K, tmp_path)
    assert ia.confirmacion_identidad(K, _res(), tmp_path) is None


def test_simulado_no_se_puede_confirmar(tmp_path):
    with pytest.raises(ia.ErrorIA):
        ia.confirmar_identidad(K, ia.Resultado(datos(), "simulado", FECHA), tmp_path)


# ------------------------------------------------------------------ guardado selectivo
def test_guardar_exige_identidad_y_es_selectivo_sin_sobrescribir(tmp_path):
    res = _res()
    with pytest.raises(ia.ErrorIA):
        ia.aplicar_investigacion(K, res, ["familia"], {}, base=tmp_path)                        # pendiente: bloqueado
    ia.confirmar_identidad(K, res, tmp_path)
    out = ia.aplicar_investigacion(K, res, ["familia", "notas_salida", "duracion"], {"familia": "Floral"}, base=tmp_path)
    assert out["aplicados"] == ["notas_salida", "duracion"] and out["omitidos"] == ["familia"]  # lo existente no se pisa sin aprobación
    meta = json.loads((tmp_path / "metadatos.json").read_text(encoding="utf-8"))[K]
    assert meta == {"notas_salida": ["Bergamota"], "duracion": "Larga"}                          # solo lo elegido
    reg = ia.datos_investigacion(K, tmp_path)
    assert reg["identidad"]["modo"] == "manual" and reg["fecha_investigacion"] == FECHA and reg["costo_usd"] == 0.1234
    assert reg["campos"]["notas_salida"]["estado"] == "verificado" and reg["campos"]["duracion"]["estado"] == "reportado"
    assert ia.aplicar_investigacion(K, res, ["familia"], {"familia": "Floral"}, sobrescribir=["familia"], base=tmp_path)["aplicados"] == ["familia"]


def test_campo_contradictorio_no_se_guarda_aun_con_identidad_confirmada(tmp_path):
    d = datos()
    d["contradicciones"] = [{"campo": "familia", "detalle": "Las fuentes difieren."}]
    res = _res(d)
    ia.confirmar_identidad(K, res, tmp_path)
    out = ia.aplicar_investigacion(K, res, ["familia", "acordes"], {}, base=tmp_path)
    assert out["aplicados"] == ["acordes"] and "familia" in out["bloqueados"]


def test_estados_distinguen_verificado_reportado_e_interpretacion(tmp_path):
    ia.confirmar_identidad(K, _res(), tmp_path)
    c = ia.evaluar_investigacion(K, _res(), tmp_path)["campos"]
    assert (c["notas_salida"]["estado"], c["acordes"]["estado"], c["temporadas"]["estado"], c["notas_fondo"]["estado"]) == \
        ("verificado", "reportado", "interpretacion", "sin_respaldo")


# ------------------------------------------------------------------ ficha y funciones existentes tras guardar
CAMPOS = ("familia", "acordes", "notas_salida", "notas_corazon", "notas_fondo", "duracion", "proyeccion", "temporadas", "ocasiones",
          "publico", "tendencia_olfativa", "descripcion")


def test_la_ficha_se_refresca_y_las_funciones_existentes_reutilizan_lo_guardado(tmp_path):
    cat0 = _catalogo()
    k = cat0.iloc[0]["clave"]                                                                   # variante del catálogo de prueba
    marca, nombre, conc = k.split(" | ")
    d = datos(None, nombre=nombre, marca=marca)
    res = _res(d)
    antes = usuario.aplicar(cat0, tmp_path)
    ia.confirmar_identidad(k, res, tmp_path)
    out = ia.aplicar_investigacion(k, res, ["acordes", "notas_salida", "notas_fondo", "duracion", "proyeccion", "temporadas", "ocasiones",
                                            "publico", "tendencia_olfativa", "descripcion", "familia"], {}, base=tmp_path)
    assert set(out["aplicados"]) >= {"duracion", "proyeccion", "temporadas", "ocasiones", "publico", "tendencia_olfativa", "descripcion", "notas_fondo"}
    assert antes[antes["clave"] == k].iloc[0]["duracion"] is None                              # antes de guardar, la ficha estaba vacía
    despues = usuario.aplicar(cat0, tmp_path)                                                   # lo que lee la ficha (cada tarjeta)
    r = despues[despues["clave"] == k].iloc[0]
    assert r["duracion"] == "Larga" and r["proyeccion"] == "Moderada" and r["temporadas"] == ["Verano"] and r["ocasiones"] == ["Diario"]
    assert r["publico"] == "Unisex" and r["tendencia_olfativa"] == "Masculina" and r["notas_fondo"] == ["Ámbar"]
    assert r["descripcion"] == "Un aroma fresco y amaderado." and r["acordes"] == ["Cítrico", "Amaderado"]
    # ADN olfativo y comparación local usan lo guardado
    assert "Ámbar" in adn._info(despues)[k]["notas"] and "Cítrico" in adn._info(despues)[k]["acordes"]
    dos = despues.iloc[:2]
    cmp = comparacion.comparar_local(dos)                                                       # la comparación local ve la ficha enriquecida
    assert cmp["perfumes"][0]["duracion"] == "Larga" and cmp["perfumes"][0]["acordes"] == ["Cítrico", "Amaderado"]
    # Descubrir / asesor: herramientas de solo lectura sobre el catálogo con metadatos
    ctx = H.Contexto(despues, _offers(), _d(), {}, ia._leer(tmp_path, ia.INVESTIGACIONES, {}), HOY)
    p = H.buscar_catalogo(ctx, {"publico": "Unisex con tendencia masculina"})
    assert p["coincidencias_totales"] == 1 and p["perfumes"][0]["nombre"] == nombre
    # lo investigado y confirmado queda disponible para la comparación con IA (investigación previa) sin gasto
    _guardar_cache(datos(), tmp_path)
    cc = ia.cache_investigacion(K, tmp_path)
    assert ia.previa_compacta(K, tmp_path) is None                                              # K sin confirmar: no se reutiliza
    ia.confirmar_identidad(K, cc, tmp_path)
    assert ia.previa_compacta(K, tmp_path)["notas_salida"] == ["Bergamota"]


def test_interfaz_en_espanol_con_accion_compacta():
    from pathlib import Path
    fuente = (Path(__file__).resolve().parents[1] / "scentpilot" / "ui_ia.py").read_text(encoding="utf-8")
    for txt in ("Revisar y confirmar identidad", "no consume tokens", "Confirmar identidad", "Tu catálogo", "Lo que investigó la IA"):
        assert txt in fuente
