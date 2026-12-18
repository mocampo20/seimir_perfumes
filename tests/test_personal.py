import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scentpilot import personal as p

K = "Afnan | 9PM Night Out | Extrait"
K2 = "Dior | Sauvage | EDP"
HOY = date(2026, 12, 1)


def test_persistence_and_atomic_files(tmp_path):
    p.agregar_deseo(K, "Alta", 1200, "regalo", base=tmp_path)
    p.agregar_botella(K2, base=tmp_path)
    p.toggle_favorito(K, base=tmp_path)           # favorito independiente de la posesión
    p.valorar(K, 4, "Muy bueno", base=tmp_path)
    d = p.cargar(tmp_path)                        # "reinicio": se relee desde disco
    assert d["deseos"][0]["precio_objetivo"] == 1200 and len(d["coleccion"]) == 1
    assert p.estado(d, K) == {"botellas": 0, "deseo": True, "favorito": True, "estrellas": 4, "comentario": "Muy bueno"}
    assert not list(tmp_path.glob(".personal-*"))  # sin temporales


def test_purchase_moves_wishlist_to_collection_with_one_expense(tmp_path):
    p.agregar_deseo(K, base=tmp_path)
    ok, _ = p.registrar_compra(K, HOY, "Liverpool", 100, 2, 3000, base=tmp_path)
    d = p.cargar(tmp_path)
    assert ok and not d["deseos"] and len(p.botellas(d, K)) == 2
    assert len(d["compras"]) == 1 and p.total_compras(d) == 3000      # un solo gasto, no por botella
    assert not p.registrar_compra(K, HOY, "", 100, 1, 10, base=tmp_path)[0]   # tienda obligatoria


def test_gifts_and_previously_owned_create_no_expense(tmp_path):
    p.agregar_botella(K, "Regalo", 100, HOY, base=tmp_path)
    p.agregar_botella(K, "Ya lo tenía", None, None, base=tmp_path)
    p.agregar_botella(K, "Compra", 50, base=tmp_path)                  # «Compra» no se acepta aquí
    d = p.cargar(tmp_path)
    assert len(p.botellas(d, K)) == 3 and d["compras"] == [] and p.total_compras(d) == 0
    assert {b["tipo"] for b in d["coleccion"]} == {"Regalo", "Ya lo tenía"}


def test_multiple_bottles_and_removal_keeps_expense(tmp_path):
    p.registrar_compra(K, HOY, "Amazon", 100, 1, 1500, base=tmp_path)
    p.agregar_botella(K, "Regalo", 50, base=tmp_path)
    d = p.cargar(tmp_path)
    assert sorted(b["ml"] for b in p.botellas(d, K)) == [50, 100] and p.resumen(d)["unicos"] == 1
    p.quitar_botella(p.botellas(d, K)[0]["id"], tmp_path)
    assert p.total_compras(p.cargar(tmp_path)) == 1500                 # el gasto histórico permanece


def test_purchase_correction_cancellation_and_duplicate_prevention(tmp_path):
    ok, cid = p.registrar_compra(K, HOY, "Amazon", 100, 1, 1500, token="t1", base=tmp_path)
    assert not p.registrar_compra(K, HOY, "Amazon", 100, 1, 1500, token="t1", base=tmp_path)[0]   # rerun duplicado
    assert len(p.cargar(tmp_path)["compras"]) == 1 and len(p.cargar(tmp_path)["coleccion"]) == 1
    assert p.editar_compra(cid, HOY, "Liverpool", 50, 2, 1800, base=tmp_path)[0]
    d = p.cargar(tmp_path)
    assert d["compras"][0]["tienda"] == "Liverpool" and p.total_compras(d) == 1800
    assert [b["ml"] for b in d["coleccion"]] == [50, 50]               # botellas sincronizadas
    assert p.eliminar_compra(cid, tmp_path)
    d = p.cargar(tmp_path)
    assert d["compras"] == [] and d["coleccion"] == []                 # compra y botellas vinculadas


def test_app_smoke():
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_file(str(Path(__file__).resolve().parent.parent / "app.py"), default_timeout=60).run()
    assert not at.exception
    for pagina in ["views/coleccion.py", "views/deseos.py", "views/catalogo.py"]:
        at.switch_page(pagina).run()
        assert not at.exception, pagina


def test_initial_wishlist_import_is_one_time_and_safe(tmp_path):
    p.agregar_botella(K2, base=tmp_path)                 # ya lo tengo: se omite
    p.agregar_deseo(K, "Alta", 900, base=tmp_path)       # ya deseado: se conserva intacto
    claves = [K, K2, "Rasasi | Hawas | EDP", "Rasasi | Hawas | EDP"]
    assert p.pendientes_importacion(p.cargar(tmp_path), claves) == ["Rasasi | Hawas | EDP"]
    assert p.importar_deseos_iniciales(claves, tmp_path) == (True, 1)
    d = p.cargar(tmp_path)
    nuevo = p.deseo(d, "Rasasi | Hawas | EDP")
    assert nuevo["prioridad"] == "Media" and nuevo["precio_objetivo"] is None
    assert p.deseo(d, K)["prioridad"] == "Alta" and len(d["deseos"]) == 2
    assert d["compras"] == [] and d["favoritos"] == [] and len(d["coleccion"]) == 1
    p.quitar_deseo("Rasasi | Hawas | EDP", tmp_path)      # lo quita el usuario...
    assert p.importar_deseos_iniciales(claves, tmp_path) == (False, 0)   # ...y no vuelve a entrar
    assert p.deseo(p.cargar(tmp_path), "Rasasi | Hawas | EDP") is None


def test_cost_of_existing_bottle_no_new_bottle_no_double_expense(tmp_path):
    p.agregar_botella(K, "Ya lo tenía", 100, base=tmp_path)
    bid = p.cargar(tmp_path)["coleccion"][0]["id"]
    assert p.registrar_costo(bid, HOY, "Liverpool", 100, 1200, token="c1", base=tmp_path)[0]
    assert not p.registrar_costo(bid, HOY, "Liverpool", 100, 1200, token="c2", base=tmp_path)[0]   # ya tiene compra
    d = p.cargar(tmp_path)
    assert len(d["coleccion"]) == 1 and len(d["compras"]) == 1 and p.total_compras(d) == 1200
    p.eliminar_compra("c1", tmp_path)                                  # cancelar el costo conserva la botella
    d = p.cargar(tmp_path)
    assert len(d["coleccion"]) == 1 and d["coleccion"][0]["compra_id"] is None and d["coleccion"][0]["tipo"] == "Ya lo tenía"


def test_monetary_amounts_decimals_and_invalid_values(tmp_path):
    from scentpilot import finanzas as fz
    assert p.registrar_compra(K, HOY, "Amazon", 100, 1, 2500, base=tmp_path)[0]
    assert p.registrar_compra(K, HOY, "Amazon", 100, 1, 2500.50, base=tmp_path)[0]
    assert p.total_compras(p.cargar(tmp_path)) == 5000.50              # 2500 y 2500.50 se guardan exactos
    assert p.registrar_compra(K2, HOY, "Regalo pagado", 100, 1, 0, base=tmp_path)[0]   # $0 real permitido
    for malo in (-1, float("nan"), float("inf"), None):                 # negativos, NaN/inf y vacío se rechazan
        assert not p.registrar_compra(K, HOY, "X", 100, 1, malo, base=tmp_path)[0]
    p.agregar_deseo(K2, precio_objetivo=-5, base=tmp_path)
    assert p.deseo(p.cargar(tmp_path), K2)["precio_objetivo"] is None  # objetivo inválido = sin definir
    for malo in (0, -100, float("nan")):
        try:
            fz.guardar_presupuesto("2026-12", malo, tmp_path)
            assert False
        except ValueError:
            pass
