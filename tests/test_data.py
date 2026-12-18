import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scentpilot import data, demo


# El Excel original (data/source) es un dato personal y no se versiona: en una instalación limpia estas pruebas se omiten.
requiere_excel = pytest.mark.skipif(not data.XLSX.exists(), reason="Falta data/source/Catalogo_perfumes_Mexico.xlsx (no se versiona)")


def _catalog():
    return data.build_catalog(data.load_offers(), data.load_unpriced(), data.load_unavailable(), {})


@requiere_excel
def test_offers_are_valid_commercial_offers():
    o = data.load_offers()
    assert len(o) > 100
    assert o["precio"].gt(0).all() and o["url"].str.startswith("http").all()
    assert o.loc[o["ml"].isna(), "precio_ml"].isna().all()


@requiere_excel
def test_unpriced_records_preserved_not_offers():
    u, o, c = data.load_unpriced(), data.load_offers(), _catalog()
    assert len(u) == 4 and u["precio"].isna().all()
    assert set(u["clave"]) <= set(c["clave"])
    assert len(data.load_unavailable()) == 6   # la hoja dice 5 en su título pero lista 6
    assert (c["marca"] + c["perfume"]).str.contains("Hawas Highness").any()   # sin oferta localizada
    assert len(o) + len(u) == 136


@requiere_excel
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


@requiere_excel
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


@requiere_excel
def test_json_generation_and_runtime_loading(tmp_path):
    n = data.export_json(tmp_path)
    assert n["offers"] == 132 and n["perfumes"] == 103 and n["stores"] == 3
    assert "NaN" not in (tmp_path / "perfumes.json").read_text(encoding="utf-8")   # null JSON válido
    o, c = data.load_mock(tmp_path)
    assert len(o) == 132 and len(c) == 103 and (c["ofertas"] == 0).sum() == 8
    assert o["ml"].isna().sum() == 4 and o.loc[o["ml"].isna(), "precio_ml"].isna().all()
    assert len(data.load_mock()[1]) == 103   # los JSON versionados en data/mock están al día


# ---------------------------------------------------------------- Incremento 2 (capa de usuario, en carpetas temporales)
from PIL import Image  # noqa: E402  (Pillow viene con Streamlit)
import io  # noqa: E402

from scentpilot import usuario  # noqa: E402


def _cat(tmp):
    o, c = data.load_mock()
    return usuario.aplicar(c, tmp)


@requiere_excel
def test_add_duplicate_and_edit_fragrance(tmp_path):
    c = _cat(tmp_path)
    ok, k = usuario.agregar_perfume("  Mi Perfume ", "Casa Demo", "EDP", [100, 50], c, tmp_path)
    assert ok
    assert not usuario.agregar_perfume("mi perfume", "CASA demo", "edp", [], _cat(tmp_path), tmp_path)[0]   # duplicado
    assert not usuario.agregar_perfume("", "X", None, [], c, tmp_path)[0]                                   # obligatorios
    usuario.guardar_meta(k, {"familia": "Ámbar", "acordes": ["vainilla"], "categoria": "Nicho"}, tmp_path)
    imp = data.load_offers()["clave"][0]
    usuario.guardar_meta(imp, {"publico": "Unisex"}, tmp_path)
    c2 = _cat(tmp_path).set_index("clave")                      # "reinicio": se vuelve a leer desde disco
    assert len(c2) == 104 and c2.loc[k, "familia"] == "Ámbar" and c2.loc[k, "categoria"] == "Nicho"
    assert c2.loc[k, "presentaciones"] == "50 ml, 100 ml" and c2.loc[imp, "publico"] == "Unisex"
    assert c2.loc[k, "notas_salida"] == []                      # nada inventado


@requiere_excel
def test_user_data_survives_regeneration_and_images_validated(tmp_path):
    user, mock = tmp_path / "user", tmp_path / "mock"
    data.export_json(mock)
    c = usuario.aplicar(data.load_mock(mock)[1], user)
    ok, k = usuario.agregar_perfume("Propio", "Casa", None, [], c, user)
    buf = io.BytesIO(); Image.new("RGB", (4, 4)).save(buf, "PNG")
    assert usuario.guardar_imagen(k, "foto.png", buf.getvalue(), user)[0]
    assert not usuario.guardar_imagen(k, "foto.gif", b"GIF89a", user)[0]
    assert not usuario.guardar_imagen(k, "malo.png", b"no soy imagen", user)[0]
    data.export_json(mock)                                       # regenerar no toca data/user
    c2 = usuario.aplicar(data.load_mock(mock)[1], user).set_index("clave")
    assert k in c2.index and usuario.imagen_uri(c2.loc[k, "imagen"], user).startswith("data:image/png")


def test_catalog_filters_keep_unpriced_discoverable():
    c = usuario.aplicar(data.load_mock()[1], Path("no-existe"))
    assert len(usuario.filtrar(c, "armaf")) > 0 and len(usuario.filtrar(c, "ARMAF")) == len(usuario.filtrar(c, "armaf"))
    assert (usuario.filtrar(c, marcas=["Rasasi"])["marca"] == "Rasasi").all()
    con = usuario.filtrar(c, rango=(0, 2000), incluir_sin_precio=True)
    sin = usuario.filtrar(c, rango=(0, 2000), incluir_sin_precio=False)
    assert len(con) - len(sin) == 8 and sin["precio_min"].le(2000).all()
