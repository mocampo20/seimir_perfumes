"""Precios de referencia locales: importados + manuales, sin tocar Excel/mock, sin red ni IA."""
import hashlib
from datetime import date, timedelta

import pandas as pd
import pytest

from scentpilot import data, finanzas, personal, precios, ui_ia

K = "Carolina Herrera | 212 Men NYC | EDP"


def _o(plataforma, ml, precio, url, conc="EDP", clave=K):
    return {"perfume": "212 Men NYC", "marca": "Carolina Herrera", "concentracion": conc, "ml": ml, "precio": precio,
            "plataforma": plataforma, "vendedor": plataforma, "url": url, "origen": "Tienda", "clave": clave,
            "tipo_vendedor": "Venta directa de la tienda", "moneda": "MXN", "precio_ml": round(precio / ml, 2)}


@pytest.fixture
def mundo():
    offers = pd.DataFrame([_o("Liverpool", 100, 2000.0, "https://l.example/1"), _o("Amazon", 100, 1800.0, "https://a.example/1")])
    offers["ml"] = offers["ml"].astype("Int64")
    cat = pd.DataFrame([{"clave": K, "perfume": "212 Men NYC", "marca": "Carolina Herrera", "concentracion": "EDP", "ofertas": 2,
                         "precio_min": 1800.0, "precio_max": 2000.0, "estado": "Con ofertas"},
                        {"clave": "Carolina Herrera | 212 Men NYC | EDT", "perfume": "212 Men NYC", "marca": "Carolina Herrera",
                         "concentracion": "EDT", "ofertas": 0, "precio_min": float("nan"), "precio_max": float("nan"),
                         "estado": "Sin oferta localizada"}])
    return offers, cat


def test_importadas_se_conservan_y_manual_lleva_fecha(mundo):
    offers, cat = mundo
    antes = offers.copy()
    precios.registrar(K, "Sephora", "", 100, 1750, date.today(), "https://s.example/x", "oferta de tienda", cat)
    o = precios.aplicar(offers, cat)
    assert len(o) == 3 and offers.equals(antes)                                           # el original no se modifica
    m = o[o["origen_precio"] == "Manual"].iloc[0]
    assert m["plataforma"] == "Sephora" and m["fecha_precio"] == date.today().isoformat() and m["concentracion"] == "EDP"
    assert (o[o["origen_precio"] == "Importado"]["fecha_precio"].isna()).all()
    c = precios.actualizar_catalogo(cat, o)
    assert int(c.loc[0, "ofertas"]) == 3 and c.loc[0, "precio_min"] == 1750.0


def test_correccion_reemplaza_lo_mostrado_y_se_revierte(mundo):
    offers, cat = mundo
    pid = precios.corregir_importada(K, precios.clave_oferta(offers.iloc[0]), 1900, date.today(), "bajó")
    o = precios.aplicar(offers, cat)
    c = o[o["origen_precio"] == "Corregido"].iloc[0]
    assert c["precio"] == 1900 and c["precio_importado"] == 2000.0 and c["precio_ml"] == 19.0 and len(o) == 2
    precios.corregir_importada(K, precios.clave_oferta(offers.iloc[0]), 1850, date.today(), "")      # una corrección por oferta
    assert len(precios.cargar()) == 1
    with pytest.raises(precios.ErrorPrecio):
        precios.eliminar(precios.cargar()[0]["id"], False)
    ruta = precios.eliminar(precios.cargar()[0]["id"], True)
    assert (precios.cargar() == []) and ruta and (precios.aplicar(offers, cat)["precio"] == offers["precio"]).all()
    assert pid


def test_solo_se_comparan_equivalentes(mundo):
    offers, cat = mundo
    precios.registrar(K, "Sephora", "", 50, 1000, date.today(), None, "", cat)               # otro tamaño: no se compara
    precios.registrar("Carolina Herrera | 212 Men NYC | EDT", "Sephora", "", 100, 900, date.today(), None, "", cat)
    o = precios.aplicar(offers, cat)
    g, _ = data.grupos_comparables(o[o["clave"] == K])
    por = {x["ml"]: x for x in g}
    assert por[100]["ofertas"] == 2 and por[100]["ahorro"] == 200.0 and por[50]["ahorro"] is None
    assert set(o[o["clave"] != K]["concentracion"]) == {"EDT"}                                # la EDT no se mezcla con la EDP


def test_validaciones(mundo):
    _, cat = mundo
    ayer = date.today() - timedelta(days=1)
    for args in [("T", 100, 0, ayer, None), ("T", 100, "abc", ayer, None), ("T", 0, 10, ayer, None), ("T", 100, 10, date.today() + timedelta(days=1), None),
                 ("", 100, 10, ayer, None), ("T", 100, 10, ayer, "javascript:alert(1)"), ("T", 100, float("inf"), ayer, None)]:
        with pytest.raises(precios.ErrorPrecio):
            precios.registrar(K, args[0], "", args[1], args[2], args[3], args[4], "", cat)
    with pytest.raises(precios.ErrorPrecio):
        precios.registrar("no existe", "T", "", 100, 10, ayer, None, "", cat)
    assert precios.cargar() == []


def test_deseos_y_reposicion_usan_precios_combinados(mundo):
    offers, cat = mundo
    precios.registrar(K, "Sephora", "", 100, 1500, date.today(), None, "", cat)
    o = precios.aplicar(offers, cat)
    c = precios.actualizar_catalogo(cat, o)
    d = personal._nuevo()
    d["deseos"].append({"clave": K, "prioridad": "Alta", "precio_objetivo": 1400, "notas": "", "agregado": "2026-12-01"})
    d["coleccion"].append({"id": "b", "clave": K, "tipo": "Ya lo tenía", "ml": 100, "fecha": None, "notas": "", "compra_id": None})
    r = finanzas.resumen_deseos(d, c, o)
    assert r["con_referencia"] == 1 and r["ahorro_n"] == 1 and r["con_objetivo"] == 1
    assert finanzas.valor_reposicion(d, o)["valor"] == 1500.0


def test_excel_y_mock_no_se_modifican(mundo):
    _, cat = mundo
    archivos = [data.MOCK / f"{n}.json" for n in ("offers", "perfumes", "stores", "sellers")]
    h = lambda: [hashlib.sha256(p.read_bytes()).hexdigest() for p in archivos]        # noqa: E731
    antes = h()
    precios.registrar(K, "Sephora", "", 100, 1500, date.today(), None, "", cat)
    assert h() == antes


def test_markdown_seguro_no_carga_recursos_ni_html():
    t = ui_ia.markdown_seguro("**Hola** ![x](http://evil/p.png) [ok](https://a.example) [mal](javascript:alert(1)) <script>x</script>\n- a")
    assert "![" not in t and "evil" not in t and "(https://a.example)" in t and "javascript" not in t and "<script>" not in t and "**Hola**" in t
