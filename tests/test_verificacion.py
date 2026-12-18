"""Calidad de datos de la investigación con IA: identidad exacta, respaldo por fuente, contradicciones y corrección
de identidad. Solo respuestas simuladas, directorios temporales y sin red."""
import json

import pandas as pd
import pytest

from scentpilot import identidad, ia, personal, usuario, verificacion as v

K = "Carolina Herrera | 212 Men NYC | EDP"
FUENTES = [{"titulo": "212 Men NYC Eau de Toilette 6.8 fl oz", "url": "https://marca.example/edt", "consultado": "2026-12-13"},
           {"titulo": "212 Men NYC Eau de Parfum", "url": "https://tienda.example/edp", "consultado": "2026-12-13"},
           {"titulo": "Guía 212 Men NYC", "url": "https://guia.example/212", "consultado": "2026-12-13"}]


def datos(conc="EDT", confirmada=False, **campos):
    """Respuesta como la del caso real: la IA investigó la EDT cuando se pidió la EDP."""
    base = {"descripcion": {"valor": "Aroma fresco con gardenia y pachulí.", "tipo": "verificado",
                            "respaldo": ["https://marca.example/edt"], "notas_mencionadas": ["gardenia", "pachulí"]},
            "notas_corazon": {"valor": ["Gardenia", "Lavanda"], "tipo": "verificado", "respaldo": ["https://tienda.example/edp"]},
            "notas_fondo": {"valor": ["Sándalo"], "tipo": "verificado", "respaldo": []}}
    base.update(campos)
    return {"identidad": {"nombre": "212 Men NYC", "marca": "Carolina Herrera", "concentracion": conc, "confirmada": confirmada,
                          "nota": "La página oficial lista EDT."},
            "campos": base, "contradicciones": [], "advertencias": []}


def test_identidad_bloquea_concentracion_distinta_o_no_confirmada():
    r = v.evaluar(datos("EDT", confirmada=False), FUENTES, K)
    assert not r["identidad"]["ok"] and not r["guardable"]
    assert any("EDT" in m and "EDP" in m for m in r["identidad"]["motivos"])
    assert not v.evaluar(datos("EDT", confirmada=True), FUENTES, K)["identidad"]["ok"]      # confirmó otra variante
    assert not v.evaluar(datos(None, confirmada=True), FUENTES, K)["identidad"]["ok"]      # sin concentración
    assert v.evaluar(datos("Eau de Parfum", confirmada=True), FUENTES, K)["identidad"]["ok"]


def test_variante_sin_concentracion_nunca_se_confirma():
    assert not v.evaluar(datos("EDP", confirmada=True), FUENTES, "Carolina Herrera | 212 Men NYC | ")["identidad"]["ok"]


def test_nombre_o_marca_distintos_bloquean():
    d = datos("EDP", confirmada=True)
    d["identidad"]["nombre"] = "212 VIP Men"
    assert not v.evaluar(d, FUENTES, K)["identidad"]["ok"]
    d = datos("EDP", confirmada=True)
    d["identidad"]["marca"] = "Otra"
    assert not v.evaluar(d, FUENTES, K)["identidad"]["ok"]


def test_fuente_de_otra_concentracion_no_respalda():
    r = v.evaluar(datos("EDP", confirmada=True), FUENTES, K)["campos"]
    assert r["notas_corazon"]["estado"] == "verificado" and r["notas_corazon"]["respaldo"][0]["url"] == "https://tienda.example/edp"
    assert r["descripcion"]["estado"] != "verificado"                  # su única fuente dice «Eau de Toilette»
    assert r["notas_fondo"]["estado"] == "sin_respaldo"                # «verificado» sin fuente no cuenta
    assert not r["notas_fondo"]["motivos"] == []


def test_url_inventada_no_cuenta_como_respaldo():
    d = datos("EDP", confirmada=True, familia={"valor": "Aromática", "tipo": "verificado", "respaldo": ["https://inventada.example"]})
    assert v.evaluar(d, FUENTES, K)["campos"]["familia"]["estado"] == "sin_respaldo"


def test_descripcion_contradictoria_no_se_puede_guardar():
    r = v.evaluar(datos("EDP", confirmada=True), FUENTES, K)
    c = r["campos"]["descripcion"]
    assert c["estado"] == "contradictorio" and not c["guardable"] and "pachulí" in " ".join(c["motivos"])
    assert r["campos"]["notas_corazon"]["guardable"]


def test_advertencia_de_error_en_descripcion_la_bloquea():
    d = datos("EDP", confirmada=True)
    d["campos"]["descripcion"].pop("notas_mencionadas")
    d["advertencias"] = ["En la descripción, la mención a pachulí es un error: ninguna fuente lo lista. Ignórala."]
    assert v.evaluar(d, FUENTES, K)["campos"]["descripcion"]["estado"] == "contradictorio"


def test_contradiccion_declarada_por_la_ia_y_otra_concentracion_en_texto():
    d = datos("EDP", confirmada=True, familia={"valor": "Aromática", "tipo": "reportado"})
    d["contradicciones"] = [{"campo": "familia", "detalle": "Las fuentes difieren."}]
    assert v.evaluar(d, FUENTES, K)["campos"]["familia"]["estado"] == "contradictorio"
    d = datos("EDP", confirmada=True)
    d["campos"]["descripcion"] = {"valor": "Una Eau de Toilette fresca.", "tipo": "reportado"}
    assert v.evaluar(d, FUENTES, K)["campos"]["descripcion"]["estado"] == "contradictorio"


def test_caso_real_en_cache_antiguo_queda_bloqueado():
    """Resultado ya guardado (sin campos nuevos): identidad sin confirmar -> nada guardable."""
    d = datos(None, confirmada=False)
    for c in d["campos"].values():
        c.pop("respaldo", None)
    d.pop("contradicciones")
    assert not v.evaluar(d, FUENTES, K)["guardable"]


# ------------------------------------------------------------------ guardado bloqueado en ia.aplicar_investigacion
def _res(d, fuentes=FUENTES):
    return ia.Resultado(d, "cache", "2026-12-13T00:00:00", "m", fuentes)


def test_aplicar_se_niega_sin_identidad_confirmada(entorno_tmp):
    with pytest.raises(ia.ErrorIA) as e:
        ia.aplicar_investigacion(K, _res(datos("EDT")), ["notas_corazon"], {})
    assert e.value.codigo == "identidad"
    assert not (usuario.USER / "metadatos.json").exists()


def test_aplicar_omite_campos_contradictorios_y_guarda_fuentes(entorno_tmp):
    out = ia.aplicar_investigacion(K, _res(datos("EDP", confirmada=True)), ["descripcion", "notas_corazon"], {})
    assert out["aplicados"] == ["notas_corazon"] and "descripcion" in out["bloqueados"]
    meta = usuario._read(usuario.USER / "metadatos.json", {})[K]
    assert "descripcion" not in meta
    reg = ia.datos_investigacion(K)["campos"]["notas_corazon"]
    assert reg["estado"] == "verificado" and reg["fuentes"] == [{"titulo": "212 Men NYC Eau de Parfum", "url": "https://tienda.example/edp"}]


@pytest.fixture
def entorno_tmp(tmp_path):
    return tmp_path


# ------------------------------------------------------------------ validación del texto de la IA
def test_validacion_conserva_respaldo_y_descarta_contradicciones_invalidas(monkeypatch):
    monkeypatch.setenv("SCENTPILOT_MODE", "AI_ENABLED")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "clave-falsa-de-prueba")
    d = datos("EDP", confirmada=True)
    d["contradicciones"] = [{"campo": "inventado", "detalle": "x"}, {"campo": "familia", "detalle": "y"}]
    f = lambda cfg, s, u, m, b: ia.Respuesta(json.dumps(d), 10, 10, 1, FUENTES, cfg.modelo)   # noqa: E731
    r = ia.investigar(K, "212 Men NYC", "Carolina Herrera", "EDP", usar_busqueda=True, llamar=f)
    assert r.datos["campos"]["notas_corazon"]["respaldo"] == ["https://tienda.example/edp"]
    assert r.datos["contradicciones"] == [{"campo": "familia", "detalle": "y"}]
    assert r.datos["campos"]["descripcion"]["notas_mencionadas"] == ["gardenia", "pachulí"]


def test_reutiliza_cache_sin_llamar_a_la_api(monkeypatch):
    monkeypatch.setenv("SCENTPILOT_MODE", "AI_ENABLED")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "clave-falsa-de-prueba")
    n = []

    def f(cfg, s, u, m, b):
        n.append(1)
        return ia.Respuesta(json.dumps(datos("EDP", confirmada=True)), 10, 10, 1, FUENTES, cfg.modelo)

    ia.investigar(K, "212 Men NYC", "Carolina Herrera", "EDP", usar_busqueda=True, llamar=f)
    # misma variante, con y sin búsqueda web: sale de la caché
    assert ia.investigar(K, "212 Men NYC", "Carolina Herrera", "EDP", usar_busqueda=False, llamar=f).origen == "cache"
    assert ia.investigar(K, "212 Men NYC", "Carolina Herrera", "EDP", usar_busqueda=True, llamar=f).origen == "cache"
    assert len(n) == 1
    ia.investigar(K, "212 Men NYC", "Carolina Herrera", "EDP", usar_busqueda=True, forzar=True, llamar=f)   # solo si se pide
    assert len(n) == 2


# ------------------------------------------------------------------ corrección de identidad
@pytest.fixture
def mundo(tmp_path):
    base = tmp_path / "usr"
    cat = pd.DataFrame([{"clave": K, "perfume": "212 Men NYC", "marca": "Carolina Herrera", "concentracion": "EDP",
                         "presentaciones": "100 ml", "ofertas": 3},
                        {"clave": "Carolina Herrera | 212 Men NYC | Parfum", "perfume": "212 Men NYC", "marca": "Carolina Herrera",
                         "concentracion": "Parfum", "presentaciones": "50 ml", "ofertas": 1}])
    d = personal.cargar(base)
    d["coleccion"].append({"id": "b1", "clave": K, "tipo": "Compra", "ml": 100, "fecha": None, "notas": "", "compra_id": "c1"})
    d["deseos"].append({"clave": K, "prioridad": "Alta", "precio_objetivo": 900, "notas": "", "agregado": "2026-12-01"})
    d["compras"].append({"id": "c1", "clave": K, "fecha": "2026-12-02", "tienda": "T", "ml": 100, "cantidad": 1, "total": 1000.0,
                         "notas": "", "creada": "x"})
    d["favoritos"].append(K)
    d["valoraciones"][K] = {"estrellas": 4, "comentario": "ok"}
    personal.guardar(d, base)
    return base, cat


def test_importada_crea_variante_nueva_y_conserva_relaciones(mundo):
    base, cat = mundo
    with pytest.raises(identidad.ErrorIdentidad):
        identidad.aplicar_correccion(K, "212 Men NYC", "Carolina Herrera", "EDT", cat, confirmar=False, base=base)
    r = identidad.aplicar_correccion(K, "212 Men NYC", "Carolina Herrera", "EDT", cat, confirmar=True, base=base)
    nueva = "Carolina Herrera | 212 Men NYC | EDT"
    assert r["clave"] == nueva and r["modo"] == "crear" and r["ofertas_sin_mover"] == 3
    d = personal.cargar(base)
    assert [x["clave"] for x in d["coleccion"] + d["deseos"] + d["compras"]] == [nueva] * 3
    assert d["favoritos"] == [nueva] and d["valoraciones"][nueva]["estrellas"] == 4
    assert d["compras"][0]["total"] == 1000.0 and d["deseos"][0]["precio_objetivo"] == 900
    assert usuario._read(base / "perfumes_usuario.json", [])[0]["clave"] == nueva
    assert (base / "respaldos").exists() and list((base / "respaldos").glob("*/personal.json"))


def test_propia_se_renombra_en_su_lugar_con_metadatos(mundo, tmp_path):
    base, cat = mundo
    usuario.agregar_perfume("212 Men NYC", "Propia", "EDP", [100], cat, base)
    k2 = "Propia | 212 Men NYC | EDP"
    cat2 = pd.concat([cat, pd.DataFrame([{"clave": k2, "perfume": "212 Men NYC", "marca": "Propia", "concentracion": "EDP",
                                          "presentaciones": "100 ml", "ofertas": 0}])], ignore_index=True)
    usuario.guardar_meta(k2, {"familia": "Aromática"}, base)
    d = personal.cargar(base)
    d["deseos"].append({"clave": k2, "prioridad": "Baja", "precio_objetivo": None, "notas": "", "agregado": "2026-12-01"})
    personal.guardar(d, base)
    r = identidad.aplicar_correccion(k2, "212 Men NYC", "Propia", "EDT", cat2, True, base=base)
    assert r["modo"] == "renombrar"
    assert any(x["clave"] == r["clave"] for x in personal.cargar(base)["deseos"])
    assert usuario._read(base / "metadatos.json", {})[r["clave"]]["familia"] == "Aromática"
    assert k2 not in usuario._read(base / "metadatos.json", {})


def test_destino_existente_no_se_fusiona_en_silencio(mundo):
    base, cat = mundo
    plan = identidad.plan_correccion(K, "212 Men NYC", "Carolina Herrera", "Parfum", cat, base)
    assert plan["modo"] == "mover"
    antes = (base / "metadatos.json").exists()
    r = identidad.aplicar_correccion(K, "212 Men NYC", "Carolina Herrera", "Parfum", cat, True, base=base)
    assert r["ofertas_sin_mover"] == 3 and (base / "metadatos.json").exists() == antes
    assert not (base / "perfumes_usuario.json").exists()                  # no se crea ni se fusiona nada más
    d = personal.cargar(base)
    assert all(x["clave"].endswith("| Parfum") for x in d["deseos"])


def test_valoracion_en_conflicto_aborta_sin_escribir(mundo):
    base, cat = mundo
    d = personal.cargar(base)
    d["valoraciones"]["Carolina Herrera | 212 Men NYC | Parfum"] = {"estrellas": 2, "comentario": ""}
    personal.guardar(d, base)
    antes = (base / "personal.json").read_text(encoding="utf-8")
    with pytest.raises(identidad.ErrorIdentidad):
        identidad.aplicar_correccion(K, "212 Men NYC", "Carolina Herrera", "Parfum", cat, True, base=base)
    assert (base / "personal.json").read_text(encoding="utf-8") == antes and not (base / "respaldos").exists()


def test_plan_rechaza_identidad_igual_o_incompleta(mundo):
    base, cat = mundo
    assert identidad.plan_correccion(K, "212 Men NYC", "Carolina Herrera", "EDP", cat, base)["error"]
    assert identidad.plan_correccion(K, "212 Men NYC", "Carolina Herrera", None, cat, base)["error"]
    assert identidad.plan_correccion(K, "", "Carolina Herrera", "EDT", cat, base)["error"]


# ------------------------------------------------------------------ corrección manual, regreso a variante existente y reversión
EDT = "Carolina Herrera | 212 Men NYC | EDT"


def _con_edt(cat):
    return pd.concat([cat, pd.DataFrame([{"clave": EDT, "perfume": "212 Men NYC", "marca": "Carolina Herrera", "concentracion": "EDT",
                                          "presentaciones": "100 ml", "ofertas": 0}])], ignore_index=True)


def test_escenario_real_volver_al_edp_original_sin_perder_oferta_ni_duplicar(mundo):
    base, cat = mundo
    identidad.aplicar_correccion(K, "212 Men NYC", "Carolina Herrera", "EDT", cat, True, base=base)   # EDP -> EDT
    cat2 = _con_edt(cat)
    antes_meta = (base / "metadatos.json").exists()
    plan = identidad.plan_correccion(EDT, "212 Men NYC", "Carolina Herrera", "EDP", cat2, base)
    assert plan["modo"] == "mover" and plan["relaciones"]["deseos"] == 1
    r = identidad.aplicar_correccion(EDT, "212 Men NYC", "Carolina Herrera", "EDP", cat2, True, quitar_origen_vacio=True, base=base)
    assert r["clave"] == K and r["origen_eliminado"] and list((base / "respaldos").glob("*/personal.json"))
    d = personal.cargar(base)
    assert [x["clave"] for x in d["deseos"] + d["coleccion"] + d["compras"]] == [K] * 3 and d["favoritos"] == [K]
    assert d["valoraciones"][K]["estrellas"] == 4 and d["deseos"][0]["precio_objetivo"] == 900
    assert usuario._read(base / "perfumes_usuario.json", []) == []            # sin variante duplicada
    assert int(cat.loc[cat["clave"] == K, "ofertas"].iloc[0]) == 3 and (base / "metadatos.json").exists() == antes_meta


def test_revertir_devuelve_solo_lo_que_movio_la_correccion(mundo):
    base, cat = mundo
    r1 = identidad.aplicar_correccion(K, "212 Men NYC", "Carolina Herrera", "EDT", cat, True, base=base)
    cat2 = _con_edt(cat)
    d = personal.cargar(base)                                                   # el usuario agrega un deseo propio del EDP original
    d["deseos"].append({"clave": "Otra | X | EDP", "prioridad": "Baja", "precio_objetivo": None, "notas": "", "agregado": "2026-12-02"})
    personal.guardar(d, base)
    with pytest.raises(identidad.ErrorIdentidad):
        identidad.revertir_correccion(r1["id"], cat2, confirmar=False, base=base)
    identidad.revertir_correccion(r1["id"], cat2, True, base=base)
    d = personal.cargar(base)
    assert sorted(x["clave"] for x in d["deseos"]) == sorted([K, "Otra | X | EDP"]) and d["compras"][0]["clave"] == K
    assert d["favoritos"] == [K] and K in d["valoraciones"]
    assert usuario._read(base / "perfumes_usuario.json", []) == []              # la variante creada se quitó
    assert identidad.plan_reversion(r1["id"], cat2, base)["error"]              # no se revierte dos veces


def test_revertir_un_renombre_y_un_movimiento_con_origen_eliminado(mundo):
    base, cat = mundo
    usuario.agregar_perfume("212 Men NYC", "Propia", "EDP", [100], cat, base)
    k2 = "Propia | 212 Men NYC | EDP"
    d = personal.cargar(base)
    d["deseos"], d["valoraciones"] = [], {}                                    # el destino no tiene deseo propio (si lo tuviera, aborta)
    d["deseos"].append({"clave": k2, "prioridad": "Baja", "precio_objetivo": None, "notas": "", "agregado": "2026-12-01"})
    personal.guardar(d, base)
    cat2 = pd.concat([cat, pd.DataFrame([{"clave": k2, "perfume": "212 Men NYC", "marca": "Propia", "concentracion": "EDP",
                                          "presentaciones": "100 ml", "ofertas": 0}])], ignore_index=True)
    r = identidad.aplicar_correccion(k2, "212 Men NYC", "Propia", "EDT", cat2, True, base=base)   # renombrar
    identidad.revertir_correccion(r["id"], cat, True, base=base)           # el catálogo ya no tiene k2 tras renombrar
    assert usuario._read(base / "perfumes_usuario.json", [])[0]["clave"] == k2
    assert any(x["clave"] == k2 for x in personal.cargar(base)["deseos"])
    m = identidad.aplicar_correccion(k2, "212 Men NYC", "Carolina Herrera", "EDP", cat2, True, quitar_origen_vacio=True, base=base)
    assert m["modo"] == "mover" and usuario._read(base / "perfumes_usuario.json", []) == []
    identidad.revertir_correccion(m["id"], cat2, True, base=base)             # restaura variante y deseo
    assert usuario._read(base / "perfumes_usuario.json", [])[0]["clave"] == k2
    assert [x["clave"] for x in personal.cargar(base)["deseos"] if x["clave"] == k2] == [k2]


# ------------------------------------------------------------------ gestión del catálogo (eliminar / archivar / restaurar)
from scentpilot import gestion   # noqa: E402


def _propia(base, cat):
    usuario.agregar_perfume("212 Men NYC", "Carolina Herrera", "EDT", [100], cat, base)
    return EDT


def test_eliminar_propia_solo_si_esta_vacia_y_con_respaldo(mundo):
    base, cat = mundo
    k = _propia(base, cat)
    cat2 = _con_edt(cat)
    d = personal.cargar(base)
    d["deseos"].append({"clave": k, "prioridad": "Alta", "precio_objetivo": None, "notas": "", "agregado": "2026-12-01"})
    personal.guardar(d, base)
    assert gestion.plan_eliminar(k, cat2, base)["error"]                       # con deseo: bloqueado
    with pytest.raises(gestion.ErrorGestion):
        gestion.eliminar(k, cat2, True, base)
    d["deseos"].pop()
    personal.guardar(d, base)
    with pytest.raises(gestion.ErrorGestion):
        gestion.eliminar(k, cat2, False, base)                                 # sin confirmación
    antes = (base / "personal.json").read_text(encoding="utf-8")
    r = gestion.eliminar(k, cat2, True, base)
    assert usuario._read(base / "perfumes_usuario.json", []) == [] and (base / "personal.json").read_text(encoding="utf-8") == antes
    assert list((base / "respaldos").glob("catalogo-*/perfumes_usuario.json")) and r["respaldo"]
    assert gestion.plan_eliminar(K, cat, base)["error"]                        # importada: no se elimina


def test_eliminar_bloqueada_por_metadatos_y_compras(mundo):
    base, cat = mundo
    k = _propia(base, cat)
    usuario.guardar_meta(k, {"familia": "Aromática"}, base)
    assert "información" in gestion.plan_eliminar(k, _con_edt(cat), base)["error"]
    d = personal.cargar(base)
    d["compras"].append({"id": "c9", "clave": k, "fecha": "2026-12-02", "tienda": "T", "ml": 100, "cantidad": 1, "total": 5.0,
                         "notas": "", "creada": "y"})
    personal.guardar(d, base)
    assert "compra" in gestion.plan_eliminar(k, _con_edt(cat), base)["error"]


def test_archivar_y_restaurar_importada_sin_tocar_datos(mundo):
    base, cat = mundo
    antes = (base / "personal.json").read_text(encoding="utf-8")
    assert gestion.plan_archivar(K, cat, base)["personal"]                     # avisa que sus registros se conservan
    with pytest.raises(gestion.ErrorGestion):
        gestion.archivar(K, cat, False, base)
    gestion.archivar(K, cat, True, base)
    assert K in gestion.archivados(base) and (base / "personal.json").read_text(encoding="utf-8") == antes
    assert list((base / "respaldos").glob("catalogo-*/personal.json"))
    ap = usuario.aplicar(cat.drop(columns=[], errors="ignore").assign(categoria="x", categoria_editada=False, origen="Importado",
                         **{c: None for c in usuario.TEXTOS if c != "categoria"}, **{c: [[]] * len(cat) for c in usuario.LISTAS}), base)
    assert bool(ap.loc[ap["clave"] == K, "archivado"].iloc[0]) and len(usuario.filtrar(ap)) == len(ap) - 1
    assert len(usuario.filtrar(ap, archivados=True)) == len(ap)
    assert gestion.plan_archivar(K, cat, base)["error"]                        # ya archivada
    gestion.restaurar(K, True, base)
    assert gestion.archivados(base) == {} and len(cat) == 2


def test_traslado_de_deseo_conserva_estado_y_total(mundo):
    base, cat = mundo
    d = personal.cargar(base)
    d["deseos"] += [{"clave": f"M | P{i} | EDP", "prioridad": "Baja", "precio_objetivo": None, "notas": "", "agregado": "2026-12-01"}
                    for i in range(100)]
    personal.guardar(d, base)
    identidad.aplicar_correccion(K, "212 Men NYC", "Carolina Herrera", "EDT", cat, True, base=base)
    n = len(personal.cargar(base)["deseos"])
    identidad.aplicar_correccion(EDT, "212 Men NYC", "Carolina Herrera", "EDP", _con_edt(cat), True, quitar_origen_vacio=True, base=base)
    d = personal.cargar(base)
    mov = next(x for x in d["deseos"] if x["clave"] == K)
    assert len(d["deseos"]) == n == 101 and mov["prioridad"] == "Alta" and mov["agregado"] == "2026-12-01" and mov["precio_objetivo"] == 900
