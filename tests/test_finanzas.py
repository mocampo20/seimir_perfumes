import sys
from datetime import date
from pathlib import Path

import pandas as pd
from streamlit.testing.v1 import AppTest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scentpilot import finanzas as fz, personal as p

APP = str(Path(__file__).resolve().parent.parent / "app.py")
K1, K2 = "Afnan | 9PM Night Out | Extrait", "Dior | Sauvage | EDT"
HOY = date(2026, 12, 11)
CAT = pd.DataFrame({"clave": [K1, K2], "perfume": ["9PM Night Out", "Sauvage"], "marca": ["Afnan", "Dior"],
                    "categoria": ["Árabe", "Diseñador"], "precio_min": [1500.0, float("nan")]})


def _compras(d):
    return fz.compras_df(d, CAT)


def test_expenses_come_only_from_purchases_without_double_counting(tmp_path):
    p.registrar_compra(K1, date(2026, 11, 3), "Amazon", 100, 2, 3000, base=tmp_path)      # 2 botellas, UN gasto
    p.agregar_botella(K2, "Regalo", 100, base=tmp_path)                                    # sin gasto
    p.agregar_botella(K2, "Ya lo tenía", 50, base=tmp_path)
    bid = [b for b in p.cargar(tmp_path)["coleccion"] if b["clave"] == K2][0]["id"]
    p.registrar_costo(bid, date(2026, 12, 1), "Liverpool", 100, 0, token="z", base=tmp_path)   # costo real de $0
    d = p.cargar(tmp_path)
    r = fz.resumen_gasto(_compras(d), HOY)
    assert r["total"] == 3000 and r["compras"] == 2 and len(d["coleccion"]) == 4           # el costo no creó botella
    assert fz.botellas_sin_costo(d) == 1                                                   # desconocido ≠ $0
    p.quitar_botella(bid, tmp_path)                                                        # quitar botella conserva el gasto
    assert fz.resumen_gasto(_compras(p.cargar(tmp_path)), HOY)["total"] == 3000


def test_edits_and_cancellations_update_financials_and_monthly_average(tmp_path):
    ok, c1 = p.registrar_compra(K1, date(2026, 10, 5), "Amazon", 100, 1, 1000, base=tmp_path)
    ok, c2 = p.registrar_compra(K2, date(2026, 12, 2), "Liverpool", 100, 1, 2000, base=tmp_path)
    r = fz.resumen_gasto(_compras(p.cargar(tmp_path)), HOY)
    assert r["total"] == 3000 and r["mes"] == 2000 and r["anio"] == 3000
    assert r["promedio_mensual"] == 1000 and "3 meses" in r["periodo"]                     # oct-dic
    g = fz.gasto_mensual(_compras(p.cargar(tmp_path)), HOY)
    assert list(g["total"]) == [1000, 0, 2000]                                             # noviembre sin compras
    p.editar_compra(c2, date(2026, 12, 2), "Liverpool", 100, 1, 1500, base=tmp_path)
    assert fz.resumen_gasto(_compras(p.cargar(tmp_path)), HOY)["total"] == 2500
    p.eliminar_compra(c1, tmp_path)
    assert fz.resumen_gasto(_compras(p.cargar(tmp_path)), HOY)["total"] == 1500


def test_budgets_persist_and_compute_remaining(tmp_path):
    fz.guardar_presupuesto("2026-12", 2000, tmp_path)
    fz.guardar_presupuesto("2026-11", 500, tmp_path)
    assert fz.cargar_presupuestos(tmp_path) == {"2026-11": 500.0, "2026-12": 2000.0}
    e = fz.estado_presupuesto(2000, 1500)
    assert e["restante"] == 500 and not e["excedido"] and e["pct"] == 0.75
    assert fz.estado_presupuesto(500, 800)["excedido"] and fz.estado_presupuesto(500, 800)["restante"] == -300
    fz.guardar_presupuesto("2026-11", None, tmp_path)
    assert list(fz.cargar_presupuestos(tmp_path)) == ["2026-12"]
    assert fz.cargar_presupuestos(tmp_path / "nada") == {}                                 # sin presupuestos todo funciona


def test_wishlist_estimates_and_replacement_value():
    offers = pd.DataFrame({"clave": [K1, K1, K2], "concentracion": ["Extrait", "Extrait", "EDT"], "ml": pd.array([100, 100, 100], dtype="Int64"),
                           "precio": [1500.0, 1800.0, 2000.0]})
    d = {"deseos": [{"clave": K1, "precio_objetivo": 1400.0}, {"clave": K2, "precio_objetivo": None},
                    {"clave": "Casa | Propio | ", "precio_objetivo": None}],
         "coleccion": [{"clave": K1, "ml": 100, "tipo": "Regalo", "compra_id": None},      # regalo con referencia: se valora
                       {"clave": K1, "ml": 50, "tipo": "Compra", "compra_id": "x"},        # tamaño sin referencia
                       {"clave": K2, "ml": None, "tipo": "Ya lo tenía", "compra_id": None}]}   # sin tamaño
    w = fz.resumen_deseos(d, CAT, offers)
    assert w["con_referencia"] == 1 and w["sin_referencia"] == 2 and w["estimado"] == 1500   # lo faltante NO es $0
    assert w["objetivos"] == 1400 and w["sin_objetivo"] == 2 and w["ahorro"] == 300 and w["ahorro_n"] == 1
    v = fz.valor_reposicion(d, offers)
    assert v["valor"] == 1500 and v["valoradas"] == 1 and v["botellas"] == 3 and round(v["cobertura"], 2) == 0.33
    assert {m for _, m in v["faltantes"]} == {"sin precio de referencia comparable", "sin tamaño registrado"}


def _app(pagina):
    at = AppTest.from_file(APP, default_timeout=60).run()
    at.switch_page(pagina).run()
    assert not at.exception, pagina
    return at


def test_finance_pages_empty_and_interactions():
    for pagina in ["views/gastos.py", "views/presupuestos.py", "views/estadisticas.py"]:
        _app(pagina)                                                                       # estados vacíos sin errores

    ok, cid = p.registrar_compra(K1, date.today(), "Amazon", 100, 1, 1000)
    at = _app("views/presupuestos.py")                                                     # guardar presupuesto
    next(n for n in at.number_input if "Presupuesto de" in n.label).set_value(800.0)
    next(b for b in at.button if b.label == "Guardar presupuesto").click().run()
    assert fz.cargar_presupuestos() == {fz.mes_de(date.today()): 800.0}
    assert "Te pasaste" in " ".join(w.value for w in _app("views/presupuestos.py").warning)   # 1000 gastado > 800

    at = _app("views/gastos.py")                                                           # corregir compra desde Mis gastos
    next(n for n in at.number_input if n.label == "Total pagado (MXN)").set_value(600.0)
    next(b for b in at.button if b.label == "Guardar corrección").click().run()
    assert p.total_compras(p.cargar()) == 600
    at = _app("views/gastos.py")                                                           # cancelar compra
    at.checkbox(key=f"gx_cf_{cid}").check().run()
    next(b for b in at.button if b.label == "Cancelar compra").click().run()
    assert p.cargar()["compras"] == [] and p.cargar()["coleccion"] == []
    _app("views/estadisticas.py"); _app("views/gastos.py")
