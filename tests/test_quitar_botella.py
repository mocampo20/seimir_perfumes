"""Quitar botellas de la colección: individual, varias botellas, estado, deseos y finanzas intactos (carpetas temporales)."""
import hashlib
from datetime import date
from pathlib import Path

from streamlit.testing.v1 import AppTest

from scentpilot import personal, usuario
from scentpilot.state import get_all

APP = str(Path(__file__).resolve().parents[1] / "app.py")


def _k():
    return get_all()[1].iloc[0]["clave"]


def test_quitar_una_de_varias_botellas_y_luego_la_ultima():
    k = _k()
    personal.agregar_botella(k, "Ya lo tenía", 50, None, "", "b1")
    personal.agregar_botella(k, "Regalo", 100, None, "", "b2")
    personal.agregar_deseo(k, "Alta", 800)
    personal.toggle_favorito(k)
    personal.valorar(k, 5, "gran aroma")
    assert personal.estado(personal.cargar(), k)["botellas"] == 2
    assert personal.quitar_botella("b1") and not personal.quitar_botella("b1")           # solo esa; repetir no hace nada
    d = personal.cargar()
    assert [b["id"] for b in personal.botellas(d, k)] == ["b2"] and personal.resumen(d)["botellas"] == 1
    assert personal.quitar_botella("b2")
    d = personal.cargar()
    e = personal.estado(d, k)
    assert e["botellas"] == 0 and personal.resumen(d)["unicos"] == 0                       # sin botellas: ya no «Lo tengo»
    assert e["deseo"] and personal.deseo(d, k)["precio_objetivo"] == 800 and e["favorito"] and e["estrellas"] == 5 and e["comentario"] == "gran aroma"
    assert k in set(get_all()[1]["clave"])                                                 # el catálogo no se toca


def test_quitar_botella_de_compra_conserva_el_gasto_sin_referencias_invalidas():
    k = _k()
    ok, cid = personal.registrar_compra(k, date(2026, 1, 5), "Tienda", 100, 2, 2000.0)
    d = personal.cargar()
    ids = [b["id"] for b in d["coleccion"]]
    assert ok and len(ids) == 2
    personal.quitar_botella(ids[0])
    d = personal.cargar()
    assert personal.total_compras(d) == 2000.0 and len(d["compras"]) == 1 and d["compras"][0]["quitadas"] == 1      # no es cancelar la compra
    assert all(b["compra_id"] in {c["id"] for c in d["compras"]} for b in d["coleccion"])                           # ninguna referencia huérfana
    personal.editar_compra(cid, date(2026, 1, 5), "Tienda", 100, 2, 2100.0)               # corregir el monto no recrea la botella quitada
    d = personal.cargar()
    assert len(d["coleccion"]) == 1 and personal.total_compras(d) == 2100.0
    personal.quitar_botella(ids[1])
    d = personal.cargar()
    assert d["coleccion"] == [] and personal.total_compras(d) == 2100.0 and personal.eliminar_compra(cid) and personal.cargar()["compras"] == []


def test_botella_con_solo_costo_historico_queda_el_gasto():
    k = _k()
    personal.agregar_botella(k, "Ya lo tenía", 100, None, "", "b1")
    assert personal.registrar_costo("b1", date(2026, 2, 1), "Tienda", 100, 900.0)[0]
    personal.quitar_botella("b1")
    d = personal.cargar()
    assert d["coleccion"] == [] and personal.total_compras(d) == 900.0
    cid = d["compras"][0]["id"]
    assert personal.editar_compra(cid, date(2026, 2, 1), "Tienda", 100, 1, 950.0)[0] and personal.cargar()["coleccion"] == []   # no revive la botella


def _etiquetas(at):
    return [b.label for b in at.button]


def test_ficha_muestra_un_boton_visible_por_botella_con_confirmacion():
    k = _k()
    personal.agregar_botella(k, "Ya lo tenía", 50, None, "", "b1")
    personal.agregar_botella(k, "Ya lo tenía", 100, None, "", "b2")
    personal.agregar_deseo(k)
    antes = hashlib.sha256(str(get_all()[1]["clave"].tolist()).encode()).hexdigest()
    at = AppTest.from_file(APP, default_timeout=90).run()
    at.session_state["perfume_sel"] = k
    at.switch_page("views/catalogo.py").run()
    assert not at.exception
    quitar = [b for b in at.button if b.label == "Quitar de mi colección"]
    assert len(quitar) == 2 and not any(b.disabled for b in quitar)                       # un botón visible y activo por botella
    assert personal.estado(personal.cargar(), k)["botellas"] == 2                         # el primer clic NO quita nada
    [b for b in at.button if b.key == f"qb_det_{k}_b2"][0].click().run()
    assert "Sí, quitar esta botella" in _etiquetas(at) and personal.estado(personal.cargar(), k)["botellas"] == 2
    [b for b in at.button if b.key == f"qn_det_{k}_b2"][0].click().run()                 # cancelar: nada cambia
    assert "Sí, quitar esta botella" not in _etiquetas(at) and personal.estado(personal.cargar(), k)["botellas"] == 2
    [b for b in at.button if b.key == f"qb_det_{k}_b2"][0].click().run()
    [b for b in at.button if b.key == f"qy_det_{k}_b2"][0].click().run()
    d = personal.cargar()
    assert [b["id"] for b in personal.botellas(d, k)] == ["b1"] and personal.estado(d, k)["deseo"]
    assert len([b for b in at.button if b.label == "Quitar de mi colección"]) == 1        # la pantalla se refresca de inmediato
    assert not at.exception and hashlib.sha256(str(get_all()[1]["clave"].tolist()).encode()).hexdigest() == antes


def _componente():
    from scentpilot import personal, ui_personal
    for b in personal.cargar()["coleccion"]:
        ui_personal.quitar_botella_ui(b, "dlg_x")


def test_mi_coleccion_usa_el_mismo_componente_con_confirmacion():
    """«Editar botellas» (Mi colección) llama a quitar_botella_ui; se prueba el componente (el diálogo no se reabre en AppTest)."""
    import inspect
    from scentpilot import ui_personal
    assert "quitar_botella_ui(b, f\"dlg_{key}\")" in inspect.getsource(ui_personal.dlg_botellas)
    k = _k()
    personal.agregar_botella(k, "Ya lo tenía", 50, None, "", "b1")
    at = AppTest.from_function(_componente, default_timeout=30).run()
    at.button[0].click().run()
    assert personal.estado(personal.cargar(), k)["botellas"] == 1                          # sin confirmar no hace nada
    [b for b in at.button if b.label == "Sí, quitar esta botella"][0].click().run()
    assert personal.estado(personal.cargar(), k)["botellas"] == 0 and not at.exception
