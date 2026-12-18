"""Mis distribuidores: base importada intacta, duplicados, confianza propia, asociaciones y estadísticas deterministas (carpetas temporales)."""
import hashlib
from datetime import date
from pathlib import Path

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from scentpilot import data, distribuidores as dd, personal, precios, usuario
from scentpilot.state import get_all

APP = str(Path(__file__).resolve().parents[1] / "app.py")


def hashes():
    return {f.name: hashlib.sha1(f.read_bytes()).hexdigest() for f in data.MOCK.glob("*.json")}


def test_importados_se_reutilizan_sin_asumir_confianza_y_sin_tocar_el_mock():
    antes = hashes()
    offers, _, _ = get_all()
    dirs = dd.directorio(offers)
    imp = [x for x in dirs if x["origen"] == "Importado"]
    assert len(imp) >= 36 and len({x["id"] for x in imp}) == len(imp)                                  # identidad estable, sin duplicados
    assert all(x["confianza"] == "Por evaluar" and not x["favorito"] and x["calificacion"] is None for x in imp)   # nada se da por confiable
    assert any("Listado en el libro de origen" in x["clasif_origen"] for x in imp)                      # clasificación de origen conservada tal cual
    assert hashes() == antes and not (usuario.USER / dd.ARCHIVO).exists()                               # leer no modifica nada ni crea archivos


def test_duplicados_validaciones_y_evaluacion_solo_del_usuario():
    offers, _, _ = get_all()
    imp = next(x for x in dd.directorio(offers) if x["origen"] == "Importado")
    with pytest.raises(dd.ErrorDistribuidor):
        dd.crear(imp["nombre"].upper(), offers=offers)                                                  # igual que uno importado
    did = dd.crear("  Perfumería  Centro ", "CDMX", "Tienda física", offers)
    for n in ("perfumería centro", "PERFUMERIA CENTRO"):
        with pytest.raises(dd.ErrorDistribuidor):
            dd.crear(n, offers=offers)
    dd.actualizar(did, confianza="De confianza", calificacion=4, favorito=True, notas="Buen trato", sitio_web="https://tienda.example", redes="@tienda")
    x = dd.por_id(dd.directorio(offers), did)
    assert (x["confianza"], x["calificacion"], x["favorito"], x["nombre"]) == ("De confianza", 4, True, "Perfumería Centro")
    for malo in ({"confianza": "Autorizado"}, {"calificacion": 6}, {"calificacion": 0}, {"sitio_web": "javascript:alert(1)"}, {"sitio_web": "ftp://x"}):
        with pytest.raises(dd.ErrorDistribuidor):
            dd.actualizar(did, **malo)
    dd.actualizar(did, calificacion=None)
    assert dd.por_id(dd.directorio(offers), did)["calificacion"] is None
    dd.actualizar(imp["id"], confianza="No recomendado")                                                # también los importados llevan la evaluación del usuario
    assert dd.por_id(dd.directorio(offers), imp["id"])["confianza"] == "No recomendado"
    with pytest.raises(dd.ErrorDistribuidor):
        dd.renombrar(imp["id"], "Otro nombre", "", "Otro", offers)                                      # la identidad importada no se edita


def test_compras_precios_y_estadisticas_se_asocian_y_sobreviven_a_editar_y_archivar():
    offers, cat, _ = get_all()
    k = cat["clave"].iloc[0]
    did = dd.crear("Mi Tienda", "Instagram", "Redes sociales", offers)
    ok, c1 = personal.registrar_compra(k, date(2026, 1, 5), "Mi Tienda", 100, 2, 1500.0, distribuidor_id=did)                # con id
    ok, c2 = personal.registrar_compra(k, date(2026, 2, 5), "mi tienda", 50, 1, 700.5)                                         # historial por nombre
    personal.registrar_compra(k, date(2026, 3, 5), "Otra", 50, 1, 999.0)
    precios.registrar(k, "Instagram", "Mi Tienda", 100, 1400, date(2026, 1, 1), None, "", cat)                                  # precio manual asociado
    offers2, _, _ = get_all()
    dirs = dd.directorio(offers2)
    s = dd.estadisticas(dirs, personal.cargar(), offers2)[did]
    assert (s["compras"], s["gasto"], s["botellas"], s["ultima_compra"]) == (2, 2200.5, 3, "2026-02-05") and s["ofertas_manuales"] == 1 and k in s["claves"]
    dd.renombrar(did, "Mi Tienda Renovada", "Instagram", "Redes sociales", offers2)                                           # renombrar no pierde nada
    dd.actualizar(did, archivado=True)
    offers3, _, _ = get_all()
    d3 = dd.directorio(offers3)
    assert dd.por_id(d3, did)["archivado"]
    s2 = dd.estadisticas(d3, personal.cargar(), offers3)[did]
    assert (s2["compras"], s2["gasto"]) == (2, 2200.5) and s2["ofertas_manuales"] == 1
    assert len(personal.cargar()["compras"]) == 3 and personal.total_compras(personal.cargar()) == 3199.5                       # historial intacto


def test_resolver_tienda_reutiliza_y_no_crea_duplicados():
    offers, _, _ = get_all()
    imp = next(x for x in dd.directorio(offers) if x["origen"] == "Importado" and x["nombre"] == x["plataforma"])
    assert dd.resolver_tienda(imp["nombre"].lower(), offers) == (imp["id"], False)
    did, creado = dd.resolver_tienda("Tienda Nueva", offers)
    assert creado and dd.resolver_tienda("TIENDA nueva", offers) == (did, False)
    assert sum(1 for x in dd.directorio(offers) if x["origen"] == "Propio") == 1


def test_compra_invalida_no_crea_distribuidores_y_la_valida_queda_enlazada(monkeypatch):
    from scentpilot import ui_distribuidores as ui_dist
    _, cat, _ = get_all()
    k = cat["clave"].iloc[0]
    assert personal.validar_compra("Tienda X", 100, 1, None, date.today())                                # sin total: error, y no se llama a asegurar()
    assert not (usuario.USER / dd.ARCHIVO).exists()
    did = ui_dist.asegurar("Tienda X", None)
    ok, _ = personal.registrar_compra(k, date.today(), "Tienda X", 100, 1, 500, distribuidor_id=did)
    assert ok and personal.cargar()["compras"][0]["distribuidor_id"] == did
    ok, cid = personal.registrar_compra(k, date.today(), "Tienda X", 100, 1, 500)
    assert personal.editar_compra(cid, date.today(), "Tienda X", 100, 1, 600, distribuidor_id=did)[0]
    assert all(c["distribuidor_id"] == did for c in personal.cargar()["compras"][-1:])
    assert personal.editar_compra(cid, date.today(), "Otra tienda", 100, 1, 600)[0] and "distribuidor_id" not in personal.cargar()["compras"][-1]


def test_pagina_carga_filtra_y_no_consulta_enlaces():
    at = AppTest.from_file(APP, default_timeout=90).run()
    at.switch_page("views/distribuidores.py").run()
    assert not at.exception and any("distribuidor(es)" in m.value for m in at.markdown)
    at.checkbox(key="dd_fv").set_value(True).run()
    assert not at.exception and any("**0** distribuidor(es)" in m.value for m in at.markdown)
    at.checkbox(key="dd_fv").set_value(False).run()
    at.text_input(key="dd_q").set_value("liverpool").run()
    assert not at.exception and any("Liverpool" in m.value for m in at.markdown)
