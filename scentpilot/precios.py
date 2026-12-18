"""Precios de referencia locales: ofertas importadas del Excel + precios registrados o corregidos a mano.

- Solo datos locales: nada se busca en la web, no hay tiendas/APIs/scraping ni verificación externa. Son referencias
  históricas o registradas manualmente, nunca ofertas verificadas en vivo. Todo se calcula en Python, sin IA.
- El Excel y data/mock NUNCA se modifican: lo manual vive en data/user/precios_manuales.json.
- Un precio manual es una oferta nueva (`tipo: nuevo`). Una corrección (`tipo: correccion`) reemplaza, al mostrar, el
  precio de UNA oferta importada concreta, que se conserva intacta (el original reaparece al quitar la corrección).
- Cada precio manual lleva su fecha. Solo se comparan variantes, concentraciones y presentaciones (ml) equivalentes
  (`data.grupos_comparables`); la variante (clave) ya incluye casa, perfume y concentración.
"""
from __future__ import annotations

import math
import uuid
from datetime import date, datetime
from pathlib import Path

import pandas as pd

from . import identidad, usuario

ARCHIVO = "precios_manuales.json"
ROTULO = "Referencias históricas o registradas manualmente: no son ofertas verificadas en vivo ni garantizan disponibilidad."


class ErrorPrecio(Exception):
    pass


def _dir(base: Path | None) -> Path:
    return base or usuario.USER


def cargar(base: Path | None = None) -> list[dict]:
    return usuario._read(_dir(base) / ARCHIVO, [])


def _guardar(items: list[dict], base: Path | None) -> None:
    usuario._write(_dir(base) / ARCHIVO, items)


def clave_oferta(o) -> dict:
    """Identifica una oferta importada concreta (para poder corregirla sin tocar el original)."""
    ml = o["ml"]
    return {"plataforma": o["plataforma"], "vendedor": o["vendedor"], "ml": None if pd.isna(ml) else int(ml), "url": o.get("url")}


def _coincide(o, t: dict) -> bool:
    return (o["plataforma"] == t["plataforma"] and o["vendedor"] == t["vendedor"] and o.get("url") == t.get("url")
            and (None if pd.isna(o["ml"]) else int(o["ml"])) == t["ml"])


def _validar(precio, ml, plataforma: str, fecha, url: str | None, correccion: bool = False) -> tuple[float, int | None, str, str, str | None]:
    try:
        precio = float(precio)
    except (TypeError, ValueError):
        raise ErrorPrecio("El precio debe ser un número.") from None
    if not math.isfinite(precio) or precio <= 0 or precio > 1_000_000:
        raise ErrorPrecio("El precio debe ser mayor que 0 (en MXN).")
    if ml in (None, ""):
        if not correccion:
            raise ErrorPrecio("Indica el tamaño en ml: sin él no se puede comparar.")
        ml = None
    else:
        try:
            ml = int(ml)
        except (TypeError, ValueError):
            raise ErrorPrecio("El tamaño debe ser un número entero de ml.") from None
        if ml <= 0 or ml > 5000:
            raise ErrorPrecio("El tamaño debe estar entre 1 y 5000 ml.")
    plataforma = (plataforma or "").strip()
    if not plataforma and not correccion:
        raise ErrorPrecio("Indica la tienda o la fuente del precio.")
    f = fecha.isoformat() if isinstance(fecha, date) else str(fecha or "")
    try:
        d = date.fromisoformat(f)
    except ValueError:
        raise ErrorPrecio("La fecha no es válida.") from None
    if d > date.today():
        raise ErrorPrecio("La fecha del precio no puede ser futura.")
    url = (url or "").strip() or None
    if url and not url.lower().startswith(("http://", "https://")):
        raise ErrorPrecio("El enlace debe empezar con http:// o https:// (solo se guarda; la app nunca lo consulta).")
    return round(precio, 2), ml, plataforma[:80], f, (url[:400] if url else None)


def registrar(clave: str, plataforma: str, vendedor: str, ml, precio, fecha, url: str | None, notas: str,
              catalog: pd.DataFrame, base: Path | None = None) -> str:
    """Nuevo precio manual para una variante del catálogo. Devuelve su id."""
    if clave not in set(catalog["clave"]):
        raise ErrorPrecio("El perfume no existe en el catálogo.")
    precio, ml, plataforma, f, url = _validar(precio, ml, plataforma, fecha, url)
    items = cargar(base)
    pid = uuid.uuid4().hex[:10]
    items.append({"id": pid, "tipo": "nuevo", "clave": clave, "plataforma": plataforma, "vendedor": (vendedor or "").strip()[:80] or plataforma,
                  "ml": ml, "precio": precio, "fecha": f, "url": url, "notas": (notas or "").strip()[:300],
                  "creado": datetime.now().isoformat(timespec="seconds")})
    _guardar(items, base)
    return pid


def corregir_importada(clave: str, objetivo: dict, precio, fecha, notas: str, base: Path | None = None) -> str:
    """Corrige el precio MOSTRADO de una oferta importada (el original no se toca). Una corrección por oferta."""
    precio, _, _, f, _ = _validar(precio, objetivo.get("ml"), "x", fecha, None, correccion=True)
    items = [x for x in cargar(base) if not (x["tipo"] == "correccion" and x["clave"] == clave and x["objetivo"] == objetivo)]
    pid = uuid.uuid4().hex[:10]
    items.append({"id": pid, "tipo": "correccion", "clave": clave, "objetivo": objetivo, "precio": precio, "fecha": f,
                  "notas": (notas or "").strip()[:300], "creado": datetime.now().isoformat(timespec="seconds")})
    _guardar(items, base)
    return pid


def editar(pid: str, precio, fecha, notas: str, base: Path | None = None, plataforma: str | None = None,
           ml=None, url: str | None = None) -> None:
    """Corrige un precio manual (nuevo o corrección). La fecha queda como la fecha de actualización indicada."""
    items = cargar(base)
    x = next((i for i in items if i["id"] == pid), None)
    if not x:
        raise ErrorPrecio("No se encontró ese precio.")
    if x["tipo"] == "nuevo":
        x["precio"], x["ml"], x["plataforma"], x["fecha"], x["url"] = _validar(
            precio, x["ml"] if ml is None else ml, plataforma or x["plataforma"], fecha, x["url"] if url is None else url)
    else:
        x["precio"], _, _, x["fecha"], _ = _validar(precio, x["objetivo"].get("ml"), "x", fecha, None, correccion=True)
    x["notas"] = (notas or "").strip()[:300]
    x["actualizado"] = datetime.now().isoformat(timespec="seconds")
    _guardar(items, base)


def eliminar(pid: str, confirmar: bool, base: Path | None = None) -> str:
    """Quita un precio manual o una corrección (con confirmación y respaldo). Devuelve la ruta del respaldo."""
    if not confirmar:
        raise ErrorPrecio("Falta la confirmación explícita.")
    items = cargar(base)
    if not any(i["id"] == pid for i in items):
        raise ErrorPrecio("No se encontró ese precio.")
    ruta = identidad.respaldar(_dir(base), "precios")
    _guardar([i for i in items if i["id"] != pid], base)
    return str(ruta)


def aplicar(offers: pd.DataFrame, catalog: pd.DataFrame, base: Path | None = None) -> pd.DataFrame:
    """Ofertas importadas + precios manuales. Añade origen_precio (Importado|Manual|Corregido), fecha_precio, id_precio y
    precio_importado (solo en correcciones). Devuelve un DataFrame nuevo; el original no se modifica."""
    o = offers.copy()
    o["origen_precio"] = "Importado"
    o["fecha_precio"] = None
    o["id_precio"] = None
    o["precio_importado"] = float("nan")
    items = cargar(base)
    for x in items:
        if x["tipo"] != "correccion":
            continue
        m = o[(o["clave"] == x["clave"])]
        m = m[[_coincide(r, x["objetivo"]) for _, r in m.iterrows()]]
        if m.empty:
            continue                                         # la oferta importada ya no existe: la corrección queda inactiva
        i = m.index[0]
        o.loc[i, "precio_importado"] = o.loc[i, "precio"]
        o.loc[i, ["precio", "origen_precio", "fecha_precio", "id_precio"]] = [x["precio"], "Corregido", x["fecha"], x["id"]]
        o.loc[i, "precio_ml"] = round(x["precio"] / o.loc[i, "ml"], 2) if pd.notna(o.loc[i, "ml"]) else float("nan")
    nuevos = [x for x in items if x["tipo"] == "nuevo"]
    if nuevos:
        info = catalog.set_index("clave")
        filas = []
        for x in nuevos:
            if x["clave"] not in info.index:
                continue
            c = info.loc[x["clave"]]
            filas.append({"perfume": c["perfume"], "marca": c["marca"], "concentracion": c["concentracion"] if isinstance(c["concentracion"], str) else None,
                          "ml": x["ml"], "precio": x["precio"], "plataforma": x["plataforma"], "vendedor": x["vendedor"], "url": x["url"],
                          "origen": "Manual", "clave": x["clave"], "tipo_vendedor": "Registrado por ti", "moneda": "MXN",
                          "precio_ml": round(x["precio"] / x["ml"], 2), "origen_precio": "Manual", "fecha_precio": x["fecha"],
                          "id_precio": x["id"], "precio_importado": float("nan")})
        n = pd.DataFrame(filas)
        n["ml"] = n["ml"].astype("Int64")
        o = pd.concat([o, n.reindex(columns=o.columns)], ignore_index=True)
    return o


def actualizar_catalogo(catalog: pd.DataFrame, offers: pd.DataFrame) -> pd.DataFrame:
    """Recalcula precio_min/precio_max/ofertas del catálogo con las ofertas ya combinadas (solo si hay manuales)."""
    if not (offers["origen_precio"] != "Importado").any():
        return catalog
    c = catalog.copy()
    g = offers.groupby("clave")["precio"].agg(["min", "max", "size"])
    for col, src in (("precio_min", "min"), ("precio_max", "max"), ("ofertas", "size")):
        c[col] = [g[src].get(k, v) for k, v in zip(c["clave"], c[col])]
    c["ofertas"] = c["ofertas"].astype(int)
    c["estado"] = [("Con ofertas" if n else e) for n, e in zip(c["ofertas"], c["estado"])]
    return c
