"""Capa local del usuario (data/user): perfumes agregados, metadatos editados e imágenes propias.

Nunca escribe en data/mock, así que regenerar los JSON desde el Excel no pierde nada de esto.
Todas las funciones aceptan `base` para poder probarse en carpetas temporales.
"""
from __future__ import annotations

import base64
import json
import unicodedata
import uuid
from functools import lru_cache
from pathlib import Path

import pandas as pd

from .data import ROOT, CATEGORIAS, clave

USER = ROOT / "data" / "user"
LISTAS = ["acordes", "notas_salida", "notas_corazon", "notas_fondo", "temporadas", "ocasiones"]
TEXTOS = ["categoria", "familia", "publico", "tendencia_olfativa", "duracion", "proyeccion", "descripcion", "imagen", "clasificacion", "inspirado_en"]
CLASIFICACIONES = ["Principal", "Inspiración"]       # «Inspiración» = aroma inspirado en otro; clasificación independiente del original
META = LISTAS + TEXTOS
# Público objetivo = clasificación comercial de la marca (no una restricción de uso). Tendencia olfativa = orientación PERCIBIDA, independiente del público.
PUBLICOS_REGISTRO = ["Masculino", "Femenino", "Unisex"]
TENDENCIAS = ["Masculina", "Femenina", "Equilibrada"]            # sin dato = «No determinada» (se guarda vacío; nunca se infiere)
PUBLICOS = ["Cualquiera", "Masculino", "Femenino", "Unisex", "Masculino + Unisex", "Femenino + Unisex",
            "Unisex con tendencia masculina", "Unisex con tendencia femenina", "Unisex equilibrado"]
AYUDA_PUBLICO = ("**Público** = cómo comercializa la marca el perfume (no restringe quién puede usarlo). **Tendencia** = orientación olfativa percibida, "
                 "independiente del público. «Masculino + Unisex» incluye todo lo clasificado Masculino y todo lo Unisex, sea cual sea su tendencia; "
                 "«Unisex con tendencia masculina» solo incluye perfumes Unisex cuya tendencia registrada es Masculina. Lo que no está clasificado "
                 "no se incluye: nunca se infiere.")
_REQUISITO = {"Masculino": ({"Masculino"}, None), "Femenino": ({"Femenino"}, None), "Unisex": ({"Unisex"}, None),
              "Masculino + Unisex": ({"Masculino", "Unisex"}, None), "Femenino + Unisex": ({"Femenino", "Unisex"}, None),
              "Unisex con tendencia masculina": ({"Unisex"}, "Masculina"), "Unisex con tendencia femenina": ({"Unisex"}, "Femenina"),
              "Unisex equilibrado": ({"Unisex"}, "Equilibrada")}


def _vacio(v) -> bool:
    return v is None or (isinstance(v, float) and v != v) or v in ("", "No disponible", "No determinada")


def coincide_publico(publico, tendencia, filtro: str) -> bool:
    """¿Cumple el perfume el filtro? Un dato vacío NUNCA cumple un filtro concreto (no se infiere); «Cualquiera» deja pasar todo."""
    if filtro == "Cualquiera" or filtro not in _REQUISITO:
        return True
    publicos, tend = _REQUISITO[filtro]
    if _vacio(publico) or publico not in publicos:
        return False
    return tend is None or (not _vacio(tendencia) and tendencia == tend)


def clasificacion_txt(publico, tendencia, origen_publico: str | None = None, origen_tendencia: str | None = None) -> str:
    """«Público: Unisex · Tendencia: Masculina» (sin dato = «sin clasificar» / «No determinada»; nunca se infiere)."""
    o = {"oficial": " (oficial de la marca)", "comunidad": " (percepción de la comunidad)"}
    pub = f"{publico}{o.get(origen_publico, '')}" if not _vacio(publico) else "sin clasificar"
    ten = f"{tendencia}{o.get(origen_tendencia, '')}" if not _vacio(tendencia) else "No determinada"
    return f"Público: {pub} · Tendencia: {ten}"


def mascara_publico(df: pd.DataFrame, filtro: str) -> pd.Series:
    pub = df["publico"] if "publico" in df else pd.Series([None] * len(df), index=df.index)
    ten = df["tendencia_olfativa"] if "tendencia_olfativa" in df else pd.Series([None] * len(df), index=df.index)
    return pd.Series([coincide_publico(p, t, filtro) for p, t in zip(pub, ten)], index=df.index, dtype=bool)
EXT = {".jpg": b"\xff\xd8\xff", ".jpeg": b"\xff\xd8\xff", ".png": b"\x89PNG", ".webp": b"RIFF"}
MAX_BYTES = 3 * 1024 * 1024


def _read(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def _write(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")


def version(base: Path | None = None) -> tuple:
    """Cambia cuando se edita algo del usuario (sirve para invalidar la caché)."""
    base = base or USER
    return tuple((base / f).stat().st_mtime if (base / f).exists() else 0.0
                 for f in ("perfumes_usuario.json", "metadatos.json", "categorias.json", "archivados.json", "precios_manuales.json"))


def norm(s) -> str:
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower()
    return " ".join(s.split())


def lista(texto: str) -> list[str]:
    """'a, b ,c' -> ['a','b','c']"""
    return [x.strip() for x in (texto or "").split(",") if x.strip()]


def agregar_perfume(nombre: str, marca: str, concentracion: str | None, presentaciones: list[int],
                    existentes: pd.DataFrame, base: Path | None = None) -> tuple[bool, str]:
    """Crea un perfume local. Devuelve (ok, clave | mensaje de error). Detecta duplicados por nombre+casa+concentración."""
    base = base or USER
    nombre, marca = (nombre or "").strip(), (marca or "").strip()
    if not nombre or not marca:
        return False, "El nombre y la marca son obligatorios."
    k = clave(nombre, marca, concentracion)
    vistos = {(norm(m), norm(p), norm(c)) for m, p, c in zip(existentes["marca"], existentes["perfume"],
                                                             existentes["concentracion"].fillna(""))}
    if (norm(marca), norm(nombre), norm(concentracion)) in vistos:
        return False, "Ya existe un perfume con ese nombre, marca y concentración."
    f = base / "perfumes_usuario.json"
    items = _read(f, [])
    items.append({"clave": k, "perfume": nombre, "marca": marca, "concentracion": concentracion or None,
                  "presentaciones": sorted(set(int(p) for p in presentaciones if p and p > 0))})
    _write(f, items)
    return True, k


def guardar_meta(k: str, meta: dict, base: Path | None = None) -> None:
    """Guarda (fusiona) metadatos editados de un perfume, importado o agregado."""
    base = base or USER
    f = base / "metadatos.json"
    todo = _read(f, {})
    actual = todo.get(k, {})
    actual.update({c: v for c, v in meta.items() if c in META})
    todo[k] = actual
    _write(f, todo)


def guardar_imagen(k: str, nombre_archivo: str, datos: bytes, base: Path | None = None) -> tuple[bool, str]:
    base = base or USER
    ext = Path(nombre_archivo).suffix.lower()
    if ext not in EXT:
        return False, "Formato no permitido: usa JPG, PNG o WEBP."
    if len(datos) > MAX_BYTES:
        return False, "La imagen supera 3 MB."
    if not datos.startswith(EXT[ext]) or (ext == ".webp" and datos[8:12] != b"WEBP"):
        return False, "El archivo no parece una imagen válida."
    destino = base / "images" / f"{uuid.uuid4().hex}{'.jpg' if ext == '.jpeg' else ext}"
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_bytes(datos)
    guardar_meta(k, {"imagen": destino.name}, base)
    return True, destino.name


@lru_cache(maxsize=256)
def _uri(path: str, mtime: float) -> str:
    p = Path(path)
    mime = {".jpg": "jpeg", ".png": "png", ".webp": "webp"}[p.suffix]
    return f"data:image/{mime};base64," + base64.b64encode(p.read_bytes()).decode()


def imagen_uri(nombre: str | None, base: Path | None = None) -> str | None:
    base = base or USER
    if not nombre:
        return None
    p = base / "images" / Path(nombre).name
    return _uri(str(p), p.stat().st_mtime) if p.exists() else None


def aplicar(catalog: pd.DataFrame, base: Path | None = None) -> pd.DataFrame:
    """Añade perfumes locales y metadatos (vacíos = None / []) al catálogo importado."""
    base = base or USER
    c = catalog.copy()
    c["origen"] = "Importado"
    propios = [x for x in _read(base / "perfumes_usuario.json", []) if x["clave"] not in set(c["clave"])]
    if propios:
        n = pd.DataFrame(propios)
        n["presentaciones"] = n["presentaciones"].map(lambda l: ", ".join(f"{v} ml" for v in l))
        n = n.assign(precio_min=float("nan"), precio_max=float("nan"), ofertas=0, estado="Agregado por ti",
                     nota_fuente=None, categoria="Sin clasificar", categoria_editada=False, origen="Agregado por ti")
        n["fichas_sin_precio"] = [[] for _ in range(len(n))]
        n["notas"] = [[] for _ in range(len(n))]
        c = pd.concat([c, n.reindex(columns=c.columns)], ignore_index=True)
    meta = _read(base / "metadatos.json", {})
    for col in LISTAS:
        c[col] = [list(meta.get(k, {}).get(col) or []) for k in c["clave"]]
    for col in TEXTOS:
        if col == "categoria":
            continue
        c[col] = [meta.get(k, {}).get(col) for k in c["clave"]]
    c["categoria"] = [meta.get(k, {}).get("categoria") or cat for k, cat in zip(c["clave"], c["categoria"])]
    c["editado"] = c["clave"].isin(meta.keys())
    c["archivado"] = c["clave"].isin(_read(base / "archivados.json", {}).keys())
    return c


# Filtro «Categoría de perfumería» (Descubrir). Reutiliza las categorías del catálogo; «Inspiración» NO es una categoría nueva: es la
# clasificación independiente `clasificacion` (aroma inspirado en otro), así que no se duplica ni se confunde con el original.
CATEGORIAS_BUSQUEDA = ["Cualquiera", "Nicho", "Árabe", "Diseñador", "Lujo exclusivo", "Inspiración", "Comercial y accesible",
                       "Independiente y artesanal"]


def mascara_categoria(c: pd.DataFrame, cat: str) -> pd.Series:
    """Solo coincide con lo registrado: sin clasificar queda fuera cuando se elige una categoría concreta."""
    if cat == "Cualquiera":
        return pd.Series(True, index=c.index)
    if cat == "Inspiración":
        return (c["clasificacion"] == "Inspiración") if "clasificacion" in c else pd.Series(False, index=c.index)
    return c["categoria"] == cat


def filtrar(c: pd.DataFrame, q: str = "", marcas=(), categoria: str = "Todas", concentracion: str = "Todas",
            rango: tuple[float, float] | None = None, incluir_sin_precio: bool = True,
            archivados: bool = False, publico: str = "Cualquiera") -> pd.DataFrame:
    """Filtros del catálogo. `rango` solo se aplica si se pasa; los perfumes sin precio siguen visibles si se pide."""
    v = c if archivados or "archivado" not in c else c[~c["archivado"]]
    if q:
        nq = norm(q)
        v = v[[nq in norm(p) or nq in norm(m) for p, m in zip(v["perfume"], v["marca"])]]
    if marcas:
        v = v[v["marca"].isin(marcas)]
    if categoria != "Todas":
        v = v[v["categoria"] == categoria]
    if concentracion != "Todas":
        v = v[v["concentracion"].fillna("No disponible") == concentracion]
    if publico != "Cualquiera":                              # solo coincidencia con lo registrado; sin clasificar queda fuera
        v = v[mascara_publico(v, publico)]
    if rango:
        ok = v["precio_min"].between(*rango)
        v = v[ok | (v["precio_min"].isna() & incluir_sin_precio)]
    return v
