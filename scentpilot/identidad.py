"""Corrección de identidad de una variante (casa + perfume + concentración) sin perder relaciones del usuario.

Reglas:
- Siempre con vista previa (`plan_correccion`) y confirmación explícita; antes de escribir se respalda data/user.
- Nunca se fusionan variantes en silencio: si la identidad nueva ya existe en el catálogo, solo se mueven
  (con confirmación) los registros PERSONALES (colección, deseos, favoritos, valoraciones, compras).
- Las ofertas/precios importados del Excel NO se reasignan jamás: siguen en la variante original, que puede
  tener una concentración mal rotulada por las tiendas. Los metadatos de la variante original tampoco se copian.
- Un perfume «Agregado por ti» se corrige en su lugar: su clave cambia y todo lo asociado lo sigue.
"""
from __future__ import annotations

import shutil
import uuid
from datetime import datetime
from pathlib import Path

import pandas as pd

from . import personal, usuario
from .data import clave as _clave

LISTAS_PERSONALES = ("coleccion", "deseos", "compras")
RESPALDOS = "respaldos"
LOG = "identidad_log.json"


class ErrorIdentidad(Exception):
    pass


def _existe(catalog: pd.DataFrame, k: str) -> bool:
    return k in set(catalog["clave"])


def _perfumes(base: Path) -> list[dict]:
    return usuario._read(base / "perfumes_usuario.json", [])


def es_propio(k: str, base: Path | None = None) -> bool:
    """¿Es un perfume agregado por el usuario (y por tanto editable en su lugar)?"""
    return any(x["clave"] == k for x in _perfumes(base or usuario.USER))


def _relaciones(k: str, base: Path) -> dict:
    d = personal.cargar(base)
    meta = usuario._read(base / "metadatos.json", {})
    inv = usuario._read(base / "investigaciones.json", {})
    return {"coleccion": sum(1 for x in d["coleccion"] if x["clave"] == k),
            "deseos": sum(1 for x in d["deseos"] if x["clave"] == k),
            "compras": sum(1 for x in d["compras"] if x["clave"] == k),
            "favorito": k in d["favoritos"], "valoracion": k in d["valoraciones"],
            "metadatos": k in meta, "investigacion": k in inv}


def plan_correccion(k: str, nombre: str, marca: str, concentracion: str | None, catalog: pd.DataFrame,
                    base: Path | None = None) -> dict:
    """Vista previa (sin escribir nada). `modo`: 'renombrar' (perfume propio), 'crear' (variante nueva desde una
    importada) o 'mover' (la identidad nueva ya existe: solo se mueven registros personales). `error` si no procede."""
    base = base or usuario.USER
    nombre, marca = (nombre or "").strip(), (marca or "").strip()
    nueva = _clave(nombre, marca, concentracion or None)
    plan = {"origen": k, "destino": nueva, "relaciones": _relaciones(k, base), "error": None, "modo": None,
            "ofertas_origen": 0}
    fila = catalog[catalog["clave"] == k]
    if not fila.empty:
        plan["ofertas_origen"] = int(fila.iloc[0].get("ofertas") or 0)
    if not nombre or not marca:
        plan["error"] = "El nombre y la marca son obligatorios."
    elif not concentracion:
        plan["error"] = "Indica la concentración: sin ella la variante no queda identificada."
    elif nueva == k:
        plan["error"] = "La identidad indicada es la misma que la actual."
    elif _existe(catalog, nueva):
        plan["modo"] = "mover"
    elif es_propio(k, base):
        plan["modo"] = "renombrar"
    else:
        plan["modo"] = "crear"
    return plan


def respaldar(base: Path | None = None, prefijo: str = "identidad") -> Path:
    """Copia los JSON de data/user a respaldos/<prefijo>-<fecha>. Nunca sobrescribe respaldos previos."""
    base = base or usuario.USER
    destino = base / RESPALDOS / f"{prefijo}-{datetime.now().strftime('%Y%m%d-%H%M%S-%f')}"
    destino.mkdir(parents=True, exist_ok=True)
    for f in base.glob("*.json"):
        shutil.copy2(f, destino / f.name)
    return destino


def _remapear_personal(d: dict, k: str, nueva: str) -> None:
    for lista in LISTAS_PERSONALES:
        for x in d[lista]:
            if x["clave"] == k:
                x["clave"] = nueva
    if k in d["favoritos"]:
        d["favoritos"] = list(dict.fromkeys(nueva if f == k else f for f in d["favoritos"]))
    if k in d["valoraciones"]:
        if nueva in d["valoraciones"]:
            raise ErrorIdentidad("La variante de destino ya tiene una valoración propia: no se sobrescribe. "
                                 "Quita una de las dos valoraciones y reintenta.")
        d["valoraciones"][nueva] = d["valoraciones"].pop(k)
    # un deseo duplicado en el destino no se fusiona en silencio
    claves = [x["clave"] for x in d["deseos"]]
    if claves.count(nueva) > 1:
        raise ErrorIdentidad("La variante de destino ya está en tu lista de deseos: elimina uno de los dos deseos y reintenta.")


def _ids_personales(d: dict, k: str) -> dict:
    return {"coleccion": [x["id"] for x in d["coleccion"] if x["clave"] == k],
            "compras": [x["id"] for x in d["compras"] if x["clave"] == k],
            "deseo": any(x["clave"] == k for x in d["deseos"]),
            "favorito": k in d["favoritos"], "valoracion": k in d["valoraciones"]}


def _renombrar(base: Path, k: str, nueva: str, nombre: str, marca: str, conc: str | None) -> None:
    items = _perfumes(base)
    for x in items:
        if x["clave"] == k:
            x.update({"clave": nueva, "perfume": nombre, "marca": marca, "concentracion": conc})
    usuario._write(base / "perfumes_usuario.json", items)
    meta = usuario._read(base / "metadatos.json", {})
    if k in meta:
        meta[nueva] = {**meta.pop(k), **meta.get(nueva, {})}
        usuario._write(base / "metadatos.json", meta)
    inv = usuario._read(base / "investigaciones.json", {})
    if k in inv:
        inv.setdefault(nueva, inv.pop(k))
        personal.escribir_json(base / "investigaciones.json", inv)


def _mover_ids(d: dict, ids: dict, de: str, a: str) -> None:
    """Mueve SOLO los registros indicados (por id) de la variante `de` a `a`; el resto no se toca."""
    for lista in ("coleccion", "compras"):
        for x in d[lista]:
            if x["id"] in ids[lista] and x["clave"] == de:
                x["clave"] = a
    if ids["deseo"] and any(x["clave"] == de for x in d["deseos"]):
        if any(x["clave"] == a for x in d["deseos"]):
            raise ErrorIdentidad("La variante de destino ya está en tu lista de deseos: no se fusionan dos deseos en silencio.")
        for x in d["deseos"]:
            if x["clave"] == de:
                x["clave"] = a
    if ids["favorito"] and de in d["favoritos"]:
        d["favoritos"] = list(dict.fromkeys(a if f == de else f for f in d["favoritos"]))
    if ids["valoracion"] and de in d["valoraciones"]:
        if a in d["valoraciones"]:
            raise ErrorIdentidad("La variante de destino ya tiene una valoración propia: no se sobrescribe.")
        d["valoraciones"][a] = d["valoraciones"].pop(de)


def historial(base: Path | None = None, k: str | None = None) -> list[dict]:
    """Correcciones registradas (más recientes primero); con `k`, solo las que involucran esa variante."""
    h = usuario._read((base or usuario.USER) / LOG, [])
    return [x for x in reversed(h) if k is None or k in (x["origen"], x["destino"])]


def _registrar(base: Path, e: dict) -> None:
    h = usuario._read(base / LOG, [])
    h.append(e)
    personal.escribir_json(base / LOG, h)


def aplicar_correccion(k: str, nombre: str, marca: str, concentracion: str | None, catalog: pd.DataFrame,
                       confirmar: bool, mover_personal: bool = True, base: Path | None = None,
                       quitar_origen_vacio: bool = False) -> dict:
    """Aplica la corrección. Requiere `confirmar=True`. Devuelve {'clave': nueva, 'respaldo': ruta, 'modo', 'movidos': {...}}.
    `quitar_origen_vacio`: tras mover, elimina la variante propia de origen si ya no tiene registros personales
    (evita duplicados; queda en el historial para poder revertir)."""
    base = base or usuario.USER
    if not confirmar:
        raise ErrorIdentidad("Falta la confirmación explícita.")
    plan = plan_correccion(k, nombre, marca, concentracion, catalog, base)
    if plan["error"]:
        raise ErrorIdentidad(plan["error"])
    nueva, modo = plan["destino"], plan["modo"]
    nombre, marca = nombre.strip(), marca.strip()
    if modo == "mover" and not mover_personal:
        raise ErrorIdentidad("La identidad ya existe en el catálogo: solo se pueden mover tus registros personales.")
    # se valida todo ANTES de escribir, sobre copias en memoria
    d = personal.cargar(base)
    ids = _ids_personales(d, k)
    if modo == "renombrar" or mover_personal:
        _remapear_personal(d, k, nueva)
    ruta = respaldar(base)
    origen_propio = next((x for x in _perfumes(base) if x["clave"] == k), None)
    eliminado = None
    if modo == "renombrar":
        _renombrar(base, k, nueva, nombre, marca, concentracion)
    elif modo == "crear":
        original = catalog[catalog["clave"] == k]
        pres = []
        if not original.empty:
            pres = [int(x.split()[0]) for x in str(original.iloc[0]["presentaciones"]).split(",") if x.strip()[:1].isdigit()]
        items = _perfumes(base)
        items.append({"clave": nueva, "perfume": nombre, "marca": marca, "concentracion": concentracion,
                      "presentaciones": sorted(set(pres))})
        usuario._write(base / "perfumes_usuario.json", items)
    if modo == "renombrar" or mover_personal:
        personal.guardar(d, base)
    if (quitar_origen_vacio and modo == "mover" and origen_propio
            and not any(_ids_personales(d, k)[x] for x in ("coleccion", "compras", "deseo", "favorito", "valoracion"))):
        usuario._write(base / "perfumes_usuario.json", [x for x in _perfumes(base) if x["clave"] != k])
        eliminado = origen_propio
    movidos = {x: v for x, v in plan["relaciones"].items() if x in ("coleccion", "deseos", "compras", "favorito", "valoracion")}
    if not (modo == "renombrar" or mover_personal):
        movidos, ids = {}, {"coleccion": [], "compras": [], "deseo": False, "favorito": False, "valoracion": False}
    eid = uuid.uuid4().hex[:10]
    _registrar(base, {"id": eid, "fecha": datetime.now().isoformat(timespec="seconds"), "origen": k, "destino": nueva,
                      "modo": modo, "ids": ids, "origen_eliminado": eliminado, "revertida": False,
                      "origen_identidad": origen_propio and {x: origen_propio.get(x) for x in ("perfume", "marca", "concentracion")}})
    return {"id": eid, "clave": nueva, "respaldo": str(ruta), "modo": modo, "movidos": movidos,
            "ofertas_sin_mover": plan["ofertas_origen"] if modo != "renombrar" else 0, "origen_eliminado": bool(eliminado)}


def plan_reversion(eid: str, catalog: pd.DataFrame, base: Path | None = None) -> dict:
    """Vista previa de revertir una corrección. `error` si ya no procede."""
    base = base or usuario.USER
    e = next((x for x in usuario._read(base / LOG, []) if x["id"] == eid), None)
    if not e:
        return {"error": "No se encontró esa corrección."}
    if e["revertida"]:
        return {"error": "Esa corrección ya fue revertida."}
    plan = {"error": None, "entrada": e, "origen": e["origen"], "destino": e["destino"],
            "relaciones": _relaciones(e["destino"], base)}
    if e["modo"] == "renombrar" and _existe(catalog, e["origen"]):
        plan["error"] = "La identidad original ya existe en el catálogo: no se puede revertir sin fusionar variantes."
    return plan


def revertir_correccion(eid: str, catalog: pd.DataFrame, confirmar: bool, base: Path | None = None) -> dict:
    """Revierte una corrección: devuelve los registros que ella movió (los demás no se tocan). Con respaldo previo."""
    base = base or usuario.USER
    if not confirmar:
        raise ErrorIdentidad("Falta la confirmación explícita.")
    plan = plan_reversion(eid, catalog, base)
    if plan["error"]:
        raise ErrorIdentidad(plan["error"])
    e = plan["entrada"]
    d = personal.cargar(base)
    if e["modo"] == "renombrar":
        _remapear_personal(d, e["destino"], e["origen"])
    else:
        _mover_ids(d, e["ids"], e["destino"], e["origen"])
    ruta = respaldar(base)
    if e["modo"] == "renombrar":
        o = e["origen_identidad"] or {}
        _renombrar(base, e["destino"], e["origen"], o.get("perfume"), o.get("marca"), o.get("concentracion"))
    if e.get("origen_eliminado") and not any(x["clave"] == e["origen"] for x in _perfumes(base)):
        usuario._write(base / "perfumes_usuario.json", _perfumes(base) + [e["origen_eliminado"]])
    personal.guardar(d, base)
    if e["modo"] == "crear":                         # la variante creada se quita solo si quedó sin nada asociado
        r = _relaciones(e["destino"], base)
        if not any(r[x] for x in ("coleccion", "deseos", "compras", "favorito", "valoracion", "metadatos")):
            usuario._write(base / "perfumes_usuario.json", [x for x in _perfumes(base) if x["clave"] != e["destino"]])
    h = usuario._read(base / LOG, [])
    for x in h:
        if x["id"] == eid:
            x["revertida"] = datetime.now().isoformat(timespec="seconds")
    personal.escribir_json(base / LOG, h)
    return {"clave": e["origen"], "respaldo": str(ruta)}
