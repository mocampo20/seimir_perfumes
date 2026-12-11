import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scentpilot import data, demo


def _catalog():
    return data.build_catalog(data.load_offers(), data.load_unpriced(), data.load_unavailable(), {})


def test_offers_are_valid_commercial_offers():
    o = data.load_offers()
    assert len(o) > 100
    assert o["precio"].gt(0).all() and o["url"].str.startswith("http").all()
    assert o.loc[o["ml"].isna(), "precio_ml"].isna().all()


def test_unpriced_records_preserved_not_offers():
    u, o, c = data.load_unpriced(), data.load_offers(), _catalog()
    assert len(u) == 4 and u["precio"].isna().all()
    assert set(u["clave"]) <= set(c["clave"])
    assert len(data.load_unavailable()) == 6   # la hoja dice 5 en su título pero lista 6
    assert (c["marca"] + c["perfume"]).str.contains("Hawas Highness").any()   # sin oferta localizada
    assert len(o) + len(u) == 136


def test_variants_not_merged_and_categories_editable():
    c = _catalog()
    assert c["clave"].is_unique and c["notas"].map(len).eq(0).all()
    sauvage = c[(c["perfume"] == "Sauvage") & (c["marca"] == "Dior")]
    assert sauvage["concentracion"].nunique() >= 2
    k = data.load_offers()["clave"][0]
    c2 = data.build_catalog(data.load_offers(), None, None, {k: "Nicho"})
    assert c2.set_index("clave").loc[k, "categoria"] == "Nicho"


def test_comparable_vs_non_comparable_offers():
    o = pd.DataFrame({"concentracion": ["EDP"] * 5, "ml": pd.array([100, 100, 50, None, None], dtype="Int64"),
                      "precio": [1000.0, 1300.0, 600.0, 900.0, 950.0]})
    grupos, sin = data.grupos_comparables(o)
    g100 = next(g for g in grupos if g["ml"] == 100)
    g50 = next(g for g in grupos if g["ml"] == 50)
    assert g100["ahorro"] == 300 and g50["ahorro"] is None   # 50 ml: una sola oferta, sin ahorro
    assert sin == 2                                         # sin tamaño: no se comparan


def test_demo_totals_consistent_and_dates_not_future():
    d = demo.build_demo(_catalog())
    col = d["coleccion"]
    assert len(col) == 12 and len(d["wishlist"]) == 8
    assert abs(demo.gasto_por_mes(col)["gasto"].sum() - col["precio_min"].sum()) < 0.01
    assert abs(col.groupby("categoria")["precio_min"].sum().sum() - col["precio_min"].sum()) < 0.01
    fechas = pd.to_datetime(col["fecha"], format="%d/%m/%Y")
    assert (fechas <= pd.Timestamp("2026-12-11")).all()
    d2 = demo.build_demo(_catalog())
    assert col["clave"].tolist() == d2["coleccion"]["clave"].tolist()


def test_json_generation_and_runtime_loading(tmp_path):
    n = data.export_json(tmp_path)
    assert n["offers"] == 132 and n["perfumes"] == 103 and n["stores"] == 3
    assert "NaN" not in (tmp_path / "perfumes.json").read_text(encoding="utf-8")   # null JSON válido
    o, c = data.load_mock(tmp_path)
    assert len(o) == 132 and len(c) == 103 and (c["ofertas"] == 0).sum() == 8
    assert o["ml"].isna().sum() == 4 and o.loc[o["ml"].isna(), "precio_ml"].isna().all()
    assert len(data.load_mock()[1]) == 103   # los JSON versionados en data/mock están al día
