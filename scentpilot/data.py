"""Carga del catálogo importado desde el Excel y utilidades de datos.

Todo lo que sale de este módulo es dato IMPORTADO (origen: el libro de Excel).
Las categorías son provisionales (heurística por marca) y editables por el usuario.
"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
XLSX = ROOT / "data" / "source" / "Catalogo_perfumes_Mexico.xlsx"
OVERRIDES = ROOT / "data" / "user" / "categorias.json"

CATEGORIAS = ["Árabe", "Diseñador", "Nicho", "Lujo exclusivo", "Comercial y accesible", "Independiente y artesanal", "Sin clasificar"]

# Heurística provisional por casa. Lo que no esté aquí queda "Sin clasificar".
_MARCAS = {
    "Árabe": ["Lattafa", "Lattafa Pride", "Armaf", "Rasasi", "Al Haramain", "Afnan", "Maison Alhambra",
              "Rayhaan", "Arabiyat Prestige", "Ahuja", "French Avenue", "Fragrance World", "Emper"],
    "Diseñador": ["Dior", "Prada", "Dolce & Gabbana", "Montblanc", "Hugo Boss", "Versace", "Givenchy",
                  "Carolina Herrera", "Paco Rabanne", "Ralph Lauren", "Emporio Armani", "Armani",
                  "Jean Paul Gaultier", "Maison Margiela"],
    "Nicho": ["Lorenzo Pazzaglia", "Jo Milano"],
    "Lujo exclusivo": ["Guerlain"],
}
MARCA_CATEGORIA = {m: c for c, ms in _MARCAS.items() for m in ms}

_STORE_SHEETS = {"Amazon México": "Tienda", "Mercado Libre México": "Tienda",
                 "Liverpool": "Tienda", "Vendedores alternativos": "Vendedor alternativo"}
COLS = {"Nombre del perfume": "perfume", "Marca o casa": "marca", "Concentración": "concentracion",
        "Mililitros": "ml", "Precio en MXN": "precio", "Plataforma": "plataforma",
        "Vendedor": "vendedor", "Enlace directo de compra": "url"}


def _sheet(name: str) -> pd.DataFrame:
    df = pd.read_excel(XLSX, sheet_name=name, header=4)
    return df.dropna(how="all", axis=1).dropna(how="all")


def load_overrides() -> dict[str, str]:
    try:
        return json.loads(OVERRIDES.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def save_override(clave: str, categoria: str) -> None:
    data = load_overrides()
    data[clave] = categoria
    OVERRIDES.parent.mkdir(parents=True, exist_ok=True)
    OVERRIDES.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")


def clave(perfume: str, marca: str, concentracion=None) -> str:
    """Identifica una VARIANTE: casa | perfume | concentración (vacía si se desconoce)."""
    c = "" if pd.isna(concentracion) else str(concentracion)
    return f"{marca} | {perfume} | {c}"


def etiqueta(k: str) -> str:
    marca, perfume, conc = k.split(" | ")
    return f"{perfume} — {marca} ({conc or 'concentración no disponible'})"


def _read_store_rows() -> pd.DataFrame:
    frames = []
    for sheet, origen in _STORE_SHEETS.items():
        d = _sheet(sheet).rename(columns=COLS)
        d["origen"] = origen
        frames.append(d)
    r = pd.concat(frames, ignore_index=True)
    r["ml"] = pd.to_numeric(r["ml"], errors="coerce")
    r.loc[~(r["ml"] > 0), "ml"] = pd.NA          # tamaño inválido = desconocido
    r["ml"] = r["ml"].astype("Int64")
    r["clave"] = [clave(p, m, c) for p, m, c in zip(r["perfume"], r["marca"], r["concentracion"])]
    return r


def load_offers() -> pd.DataFrame:
    """Ofertas comerciales válidas (con precio y enlace). Precios de REFERENCIA importados."""
    r = _read_store_rows()
    o = r[r["precio"].notna() & r["url"].notna()].copy()
    o["vendedor"] = o["vendedor"].fillna(o["plataforma"])
    o["precio_ml"] = (o["precio"] / o["ml"].astype(float)).round(2)   # NaN si no hay ml válido

    aut = _sheet("Vendedores autorizados")
    autorizados = {(p.lower(), v.lower()) for p, v in zip(aut["Plataforma"], aut["Vendedor o tienda oficial"])}
    o["tipo_vendedor"] = [
        "Venta directa de la tienda" if v.lower() == p.lower()
        else "Listado en el libro de origen" if (p.lower(), v.lower()) in autorizados
        else "Sin información de autorización"
        for p, v in zip(o["plataforma"], o["vendedor"])]
    return o.reset_index(drop=True)


def load_unpriced() -> pd.DataFrame:
    """Fichas identificables (con enlace) que NO traen precio: no son ofertas válidas."""
    r = _read_store_rows()
    return r[r["precio"].isna()].reset_index(drop=True)


def load_unavailable() -> pd.DataFrame:
    d = _sheet("Sin disponibilidad localizada")
    return d.rename(columns={"Nombre del perfume": "perfume", "Marca o casa": "marca",
                             "Plataformas consultadas": "plataformas", "Estado": "estado"})


def grupos_comparables(o: pd.DataFrame):
    """Agrupa ofertas de una variante por presentación (concentración + ml conocidos).

    Solo hay ahorro confirmado dentro de un grupo con >=2 ofertas. Devuelve (grupos, n_sin_presentacion).
    """
    ok = o["concentracion"].notna() & o["ml"].notna()
    grupos = []
    for (conc, ml), g in o[ok].groupby(["concentracion", "ml"]):
        menor, mayor = g["precio"].min(), g["precio"].max()
        grupos.append({"concentracion": conc, "ml": int(ml), "ofertas": len(g), "menor": menor,
                       "mayor": mayor, "ahorro": (mayor - menor) if len(g) >= 2 else None})
    return grupos, int((~ok).sum())


def build_catalog(offers: pd.DataFrame, unpriced: pd.DataFrame | None = None,
                  unavailable: pd.DataFrame | None = None, overrides: dict[str, str] | None = None) -> pd.DataFrame:
    """Una fila por variante de perfume. Incluye fichas sin precio y perfumes sin oferta localizada."""
    overrides = overrides or {}
    cols = ["clave", "perfume", "marca", "concentracion", "ml", "precio"]
    partes = [offers[cols].assign(con_precio=True)]
    fichas: dict[str, list] = {}
    if unpriced is not None and len(unpriced):
        partes.append(unpriced[cols].assign(con_precio=False))
        for x in unpriced.itertuples():
            fichas.setdefault(x.clave, []).append({"plataforma": x.plataforma, "url": x.url})
    sin_oferta: dict[str, str] = {}
    if unavailable is not None and len(unavailable):
        n = len(unavailable)
        u = unavailable.assign(  # mismos dtypes que las demás partes para concatenar sin ambigüedad
            concentracion=pd.Series([None] * n, dtype=object, index=unavailable.index),
            ml=pd.array([pd.NA] * n, dtype="Int64"),
            precio=pd.Series([float("nan")] * n, dtype="float64", index=unavailable.index), con_precio=False)
        u["clave"] = [clave(p, m) for p, m in zip(u["perfume"], u["marca"])]
        sin_oferta = dict(zip(u["clave"], u["estado"]))
        partes.append(u[cols + ["con_precio"]])
    base = pd.concat(partes, ignore_index=True)
    g = base.groupby("clave", sort=False)
    cat = g.agg(perfume=("perfume", "first"), marca=("marca", "first"), concentracion=("concentracion", "first"),
                precio_min=("precio", "min"), precio_max=("precio", "max"), ofertas=("con_precio", "sum"),
                presentaciones=("ml", lambda s: [int(v) for v in sorted(set(s.dropna()))])).reset_index()
    cat["ofertas"] = cat["ofertas"].astype(int)
    cat["estado"] = ["Con ofertas" if n else "Sin oferta localizada" if k in sin_oferta else "Ficha sin precio"
                     for k, n in zip(cat["clave"], cat["ofertas"])]
    cat["nota_fuente"] = [sin_oferta.get(k) for k in cat["clave"]]
    cat["fichas_sin_precio"] = [fichas.get(k, []) for k in cat["clave"]]
    cat["categoria"] = [overrides.get(k, MARCA_CATEGORIA.get(m, "Sin clasificar"))
                        for k, m in zip(cat["clave"], cat["marca"])]
    cat["notas"] = [[] for _ in range(len(cat))]  # el Excel no trae notas olfativas: lista vacía
    return cat.sort_values(["marca", "perfume", "concentracion"], ignore_index=True)


# ---------------------------------------------------------------- JSON local (mock data)
MOCK = ROOT / "data" / "mock"


def _records(df: pd.DataFrame) -> list[dict]:
    """DataFrame -> lista de dicts con tipos JSON nativos y null para lo faltante."""
    out = []
    for row in df.to_dict("records"):
        out.append({k: (None if (not isinstance(v, (list, dict)) and pd.isna(v)) else
                        v.item() if hasattr(v, "item") else v) for k, v in row.items()})
    return out


def export_json(out_dir: Path = MOCK) -> dict[str, int]:
    """Excel -> JSON. Las categorías generadas son la heurística; las ediciones del usuario NO se escriben aquí."""
    offers, unpriced, unavailable = load_offers(), load_unpriced(), load_unavailable()
    perfumes = build_catalog(offers, unpriced, unavailable, {})
    aut = _sheet("Vendedores autorizados").rename(columns={
        "Plataforma": "plataforma", "Vendedor o tienda oficial": "vendedor", "Fuente": "fuente"})
    stores = (offers.groupby("plataforma").agg(ofertas=("precio", "size"), vendedores=("vendedor", "nunique"))
              .reset_index().assign(fuente="Catalogo_perfumes_Mexico.xlsx"))
    offers_out = offers.rename(columns={"clave": "perfume_id"}).assign(moneda="MXN").drop(columns=["precio_ml"])
    out_dir.mkdir(parents=True, exist_ok=True)
    datasets = {"perfumes": _records(perfumes), "offers": _records(offers_out),
                "stores": _records(stores), "sellers": _records(aut)}
    for name, rows in datasets.items():
        (out_dir / f"{name}.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    return {k: len(v) for k, v in datasets.items()}


def _read(name: str, base: Path) -> list[dict]:
    return json.loads((base / f"{name}.json").read_text(encoding="utf-8"))


def load_mock(base: Path = MOCK):
    """Carga los JSON locales (runtime) y aplica las categorías editadas por el usuario."""
    overrides = load_overrides()
    o = pd.DataFrame(_read("offers", base)).rename(columns={"perfume_id": "clave"})
    o["ml"] = o["ml"].astype("Int64")
    o["precio_ml"] = (o["precio"] / o["ml"].astype(float)).round(2)
    c = pd.DataFrame(_read("perfumes", base))
    c["precio_min"] = c["precio_min"].astype(float)
    c["precio_max"] = c["precio_max"].astype(float)
    c["presentaciones"] = c["presentaciones"].map(lambda l: ", ".join(f"{v} ml" for v in l))
    c["categoria_editada"] = c["clave"].isin(overrides)
    c["categoria"] = [overrides.get(k, cat) for k, cat in zip(c["clave"], c["categoria"])]
    return o, c


def mxn(x: float) -> str:
    return f"${x:,.0f}"


def mxn2(x: float) -> str:
    return "No disponible" if pd.isna(x) else f"${x:,.2f} MXN"
