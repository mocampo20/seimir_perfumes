"""Gestión del catálogo del usuario: eliminar perfumes propios (solo si no tienen nada asociado) y archivar/restaurar
perfumes importados. Nunca modifica el Excel ni data/mock; el archivo se guarda en data/user/archivados.json.

Reglas: vista previa de impacto, confirmación explícita y respaldo de data/user antes de escribir; jamás se borran
compras, botellas, deseos, favoritos ni valoraciones (si existen, la operación se bloquea).
"""
from __future__ import annotations

from datetime import datetime
from pathlib import Path

import pandas as pd

from . import identidad, personal, usuario

ARCHIVO = "archivados.json"


class ErrorGestion(Exception):
    pass


def archivados(base: Path | None = None) -> dict:
    return usuario._read((base or usuario.USER) / ARCHIVO, {})


def dependencias(k: str, base: Path | None = None) -> dict:
    """Todo lo que depende de la variante `k` (personal y metadatos del usuario)."""
    base = base or usuario.USER
    rel = identidad._relaciones(k, base)
    meta = usuario._read(base / "metadatos.json", {}).get(k) or {}
    rel.update({"metadatos": bool(meta), "imagen": bool(meta.get("imagen")),
                "categoria_editada": k in usuario._read(base / "categorias.json", {})})
    return rel


_ETIQ = {"coleccion": "botella(s) en tu colección", "deseos": "entrada(s) en tu lista de deseos", "compras": "compra(s) registradas",
         "favorito": "marcado como favorito", "valoracion": "valoración", "metadatos": "información editada o investigada",
         "imagen": "imagen propia", "categoria_editada": "categoría editada", "investigacion": "registro de investigación con IA"}


def _bloqueos(dep: dict) -> list[str]:
    out = []
    for c, txt in _ETIQ.items():
        v = dep.get(c)
        if v:
            out.append(txt if v is True else f"{v} {txt}")
    return out


def plan_eliminar(k: str, catalog: pd.DataFrame, base: Path | None = None) -> dict:
    base = base or usuario.USER
    if not identidad.es_propio(k, base):
        return {"error": "Solo se pueden eliminar perfumes agregados por ti. Los importados se archivan.", "bloqueos": []}
    bloqueos = _bloqueos(dependencias(k, base))
    return {"error": ("No se puede eliminar: tiene datos asociados (" + "; ".join(bloqueos) + "). Muévelos o quítalos tú antes."
                      if bloqueos else None), "bloqueos": bloqueos}


def eliminar(k: str, catalog: pd.DataFrame, confirmar: bool, base: Path | None = None) -> dict:
    base = base or usuario.USER
    if not confirmar:
        raise ErrorGestion("Falta la confirmación explícita.")
    plan = plan_eliminar(k, catalog, base)
    if plan["error"]:
        raise ErrorGestion(plan["error"])
    ruta = identidad.respaldar(base, "catalogo")
    usuario._write(base / "perfumes_usuario.json", [x for x in usuario._read(base / "perfumes_usuario.json", []) if x["clave"] != k])
    cache = usuario._read(base / "ia_cache.json", {})              # análisis de IA de esa variante: ya no aplican
    huerfanos = [s for s in cache if s.endswith(f":{k}")]
    if huerfanos:
        for s in huerfanos:
            cache.pop(s)
        personal.escribir_json(base / "ia_cache.json", cache)
    return {"respaldo": str(ruta), "cache_invalidada": len(huerfanos)}


def plan_archivar(k: str, catalog: pd.DataFrame, base: Path | None = None) -> dict:
    base = base or usuario.USER
    fila = catalog[catalog["clave"] == k]
    if fila.empty or identidad.es_propio(k, base):
        return {"error": "Solo se archivan perfumes importados; los agregados por ti se eliminan."}
    if k in archivados(base):
        return {"error": "Este perfume ya está archivado."}
    dep = dependencias(k, base)
    return {"error": None, "ofertas": int(fila.iloc[0].get("ofertas") or 0), "personal": _bloqueos(dep)}


def archivar(k: str, catalog: pd.DataFrame, confirmar: bool, base: Path | None = None) -> dict:
    base = base or usuario.USER
    if not confirmar:
        raise ErrorGestion("Falta la confirmación explícita.")
    plan = plan_archivar(k, catalog, base)
    if plan["error"]:
        raise ErrorGestion(plan["error"])
    ruta = identidad.respaldar(base, "catalogo")
    a = archivados(base)
    a[k] = {"fecha": datetime.now().isoformat(timespec="seconds")}
    usuario._write(base / ARCHIVO, a)
    return {"respaldo": str(ruta)}


def restaurar(k: str, confirmar: bool, base: Path | None = None) -> dict:
    base = base or usuario.USER
    if not confirmar:
        raise ErrorGestion("Falta la confirmación explícita.")
    a = archivados(base)
    if k not in a:
        raise ErrorGestion("Este perfume no está archivado.")
    ruta = identidad.respaldar(base, "catalogo")
    a.pop(k)
    usuario._write(base / ARCHIVO, a)
    return {"respaldo": str(ruta)}
