"""Directorio personal de distribuidores (local, sin red, sin IA).

- Base importada (solo lectura): tiendas, vendedores y ofertas de data/mock (derivadas del Excel). Un vendedor importado es un registro
  «plataforma + vendedor»; conserva su clasificación de origen TAL CUAL viene del libro, sin asumir que sea confiable ni autorizado.
- Lo personal vive en data/user/distribuidores.json: distribuidores propios y, para cualquier distribuidor, la confianza, calificación,
  favorito, notas, experiencias, contacto y archivado que fija el usuario. La app nunca verifica ni certifica a nadie.
- Las compras se asocian por `distribuidor_id` (si existe) o, en el historial anterior, por nombre exacto normalizado. Editar o archivar
  un distribuidor jamás altera compras ni precios: renombrar guarda el nombre anterior para no perder la asociación.
- Los enlaces solo se guardan: la app nunca los abre ni los consulta; el usuario los abre con un clic explícito.
"""
from __future__ import annotations

import hashlib
import json
import uuid
from datetime import date, datetime
from pathlib import Path

import pandas as pd

from . import data, usuario
from .usuario import norm

ARCHIVO = "distribuidores.json"
CONFIANZAS = ["Por evaluar", "De confianza", "No recomendado"]
TIPOS = ["Tienda en línea", "Tienda física", "Vendedor en marketplace", "Redes sociales", "Otro"]
ROTULO_IMPORTADO = ("Registro importado del libro de Excel: no está verificado por ScentPilot ni implica que sea de confianza o distribuidor "
                    "autorizado. La confianza y la calificación las defines tú.")


class ErrorDistribuidor(Exception):
    pass


def _dir(base: Path | None) -> Path:
    return base or usuario.USER


def cargar(base: Path | None = None) -> dict:
    d = usuario._read(_dir(base) / ARCHIVO, {})
    if not isinstance(d, dict):
        d = {}
    d.setdefault("version", 1)
    d.setdefault("manuales", [])
    d.setdefault("personal", {})
    return d


def _guardar(d: dict, base: Path | None) -> None:
    usuario._write(_dir(base) / ARCHIVO, d)


def id_importado(plataforma: str, vendedor: str) -> str:
    return "imp-" + hashlib.sha1(f"{norm(plataforma)}|{norm(vendedor)}".encode()).hexdigest()[:10]


# ------------------------------------------------------------------ base importada (solo lectura)
def _mock_json(nombre: str) -> list[dict]:
    try:
        return json.loads((data.MOCK / nombre).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []


def importados(offers: pd.DataFrame | None = None) -> list[dict]:
    """Un registro por (plataforma, vendedor) presente en sellers.json u offers.json, con su clasificación de origen y su fuente."""
    reg: dict[tuple, dict] = {}

    def alta(plat, vend):
        k = (norm(plat), norm(vend))
        return reg.setdefault(k, {"id": id_importado(plat, vend), "origen": "Importado", "nombre": vend, "plataforma": plat, "tipo": "Vendedor en marketplace"
                                  if norm(plat) != norm(vend) else "Tienda en línea", "clasif_origen": [], "fuentes": []})
    for s in _mock_json("sellers.json"):
        x = alta(s["plataforma"], s["vendedor"])
        if s.get("fuente") and s["fuente"] not in x["fuentes"]:
            x["fuentes"].append(s["fuente"])
    if offers is None:
        offers = pd.DataFrame(_mock_json("offers.json"))
    if len(offers):
        imp = offers[offers["origen"] != "Manual"] if "origen" in offers else offers
        for plat, vend, tv, org in zip(imp["plataforma"], imp["vendedor"], imp["tipo_vendedor"], imp["origen"]):
            x = alta(plat, vend)
            for t in (tv, org):
                if isinstance(t, str) and t and t not in x["clasif_origen"]:
                    x["clasif_origen"].append(t)
    return sorted(reg.values(), key=lambda x: (norm(x["plataforma"]), norm(x["nombre"])))


def _defecto() -> dict:
    return {"favorito": False, "confianza": "Por evaluar", "calificacion": None, "notas": "", "sitio_web": "", "redes": "", "contacto": "",
            "experiencias": [], "archivado": False}


def directorio(offers: pd.DataFrame | None = None, base: Path | None = None) -> list[dict]:
    """Importados + propios, cada uno con su capa personal (valores por defecto: «Por evaluar», sin calificación)."""
    d = cargar(base)
    out = []
    for x in [*importados(offers), *({**m, "origen": "Propio", "clasif_origen": [], "fuentes": []} for m in d["manuales"])]:
        out.append({**x, **_defecto(), **d["personal"].get(x["id"], {})})
    return out


def por_id(dirs: list[dict], did: str | None) -> dict | None:
    return next((x for x in dirs if x["id"] == did), None)


def etiqueta(x: dict) -> str:
    return f"{x['nombre']} · {x['plataforma']}" if x.get("plataforma") and norm(x["plataforma"]) != norm(x["nombre"]) else x["nombre"]


# ------------------------------------------------------------------ validaciones
def _texto(v, n: int) -> str:
    return " ".join(str(v or "").split())[:n]


def _url(v: str) -> str:
    v = (v or "").strip()
    if not v:
        return ""
    if len(v) > 300 or not v.lower().startswith(("http://", "https://")) or " " in v:
        raise ErrorDistribuidor("El enlace debe empezar con http:// o https:// y no tener espacios. Solo se guarda: nunca se abre solo.")
    return v


def _nombres(x: dict) -> set[str]:
    return {norm(x["nombre"]), *(norm(n) for n in x.get("nombres_anteriores", []))}


def _duplicado(dirs: list[dict], nombre: str, excepto: str | None = None) -> dict | None:
    n = norm(nombre)
    return next((x for x in dirs if x["id"] != excepto and n in _nombres(x)), None)


# ------------------------------------------------------------------ altas y ediciones
def crear(nombre: str, plataforma: str = "", tipo: str = "Otro", offers: pd.DataFrame | None = None, base: Path | None = None) -> str:
    nombre = _texto(nombre, 80)
    if not nombre:
        raise ErrorDistribuidor("El nombre del distribuidor es obligatorio.")
    if tipo not in TIPOS:
        tipo = "Otro"
    ya = _duplicado(directorio(offers, base), nombre)
    if ya:
        raise ErrorDistribuidor(f"Ya existe «{etiqueta(ya)}»{' (archivado: restáuralo)' if ya['archivado'] else ''}. No se crean duplicados.")
    d = cargar(base)
    did = "own-" + uuid.uuid4().hex[:8]
    d["manuales"].append({"id": did, "nombre": nombre, "plataforma": _texto(plataforma, 80), "tipo": tipo, "nombres_anteriores": [],
                          "creado": datetime.now().isoformat(timespec="seconds")})
    _guardar(d, base)
    return did


def renombrar(did: str, nombre: str, plataforma: str, tipo: str, offers: pd.DataFrame | None = None, base: Path | None = None) -> None:
    """Solo distribuidores propios. El nombre anterior se conserva para no perder la asociación con compras anteriores."""
    d = cargar(base)
    m = next((x for x in d["manuales"] if x["id"] == did), None)
    if not m:
        raise ErrorDistribuidor("Solo se puede cambiar el nombre de distribuidores creados por ti; los importados conservan su identidad de origen.")
    nombre = _texto(nombre, 80)
    if not nombre:
        raise ErrorDistribuidor("El nombre del distribuidor es obligatorio.")
    if ya := _duplicado(directorio(offers, base), nombre, excepto=did):
        raise ErrorDistribuidor(f"Ya existe «{etiqueta(ya)}». No se crean duplicados.")
    if norm(nombre) != norm(m["nombre"]) and m["nombre"] not in m["nombres_anteriores"]:
        m["nombres_anteriores"].append(m["nombre"])
    m.update(nombre=nombre, plataforma=_texto(plataforma, 80), tipo=tipo if tipo in TIPOS else m["tipo"])
    _guardar(d, base)


def actualizar(did: str, base: Path | None = None, **campos) -> None:
    """Capa personal: favorito, confianza, calificacion (1-5 o None), notas, sitio_web, redes, contacto, archivado."""
    permitidos = {"favorito", "confianza", "calificacion", "notas", "sitio_web", "redes", "contacto", "archivado"}
    if set(campos) - permitidos:
        raise ErrorDistribuidor("Campo no permitido.")
    nuevo = {}
    for k, v in campos.items():
        if k == "confianza":
            if v not in CONFIANZAS:
                raise ErrorDistribuidor("Estado de confianza no válido.")
        elif k == "calificacion":
            if v is not None:
                try:
                    v = int(v)
                except (TypeError, ValueError):
                    raise ErrorDistribuidor("La calificación debe ser un número del 1 al 5.") from None
                if not 1 <= v <= 5:
                    raise ErrorDistribuidor("La calificación debe ser de 1 a 5.")
        elif k == "sitio_web":
            v = _url(v)
        elif k in ("favorito", "archivado"):
            v = bool(v)
        else:
            v = _texto(v, 1000 if k == "notas" else 200)
        nuevo[k] = v
    d = cargar(base)
    d["personal"].setdefault(did, {}).update(nuevo)
    d["personal"][did]["actualizado"] = datetime.now().isoformat(timespec="seconds")
    _guardar(d, base)


def agregar_experiencia(did: str, fecha: date | None, texto: str, base: Path | None = None) -> None:
    texto = _texto(texto, 600)
    if not texto:
        raise ErrorDistribuidor("Escribe tu experiencia.")
    d = cargar(base)
    p = d["personal"].setdefault(did, {})
    p.setdefault("experiencias", []).append({"id": uuid.uuid4().hex[:8], "fecha": (fecha or date.today()).isoformat(), "texto": texto})
    _guardar(d, base)


def quitar_experiencia(did: str, eid: str, base: Path | None = None) -> None:
    d = cargar(base)
    p = d["personal"].get(did)
    if p:
        p["experiencias"] = [e for e in p.get("experiencias", []) if e["id"] != eid]
        _guardar(d, base)


# ------------------------------------------------------------------ asociaciones (determinista)
def asociar_texto(dirs: list[dict], texto: str) -> str | None:
    """Distribuidor cuyo nombre (o nombre anterior) coincide exactamente con `texto`; si hay más de uno, no se adivina."""
    n = norm(texto)
    if not n:
        return None
    c = [x["id"] for x in dirs if n in _nombres(x)]
    return c[0] if len(c) == 1 else None


def asociar_precio(dirs: list[dict], plataforma: str, vendedor: str) -> str | None:
    """Oferta/precio -> distribuidor: importado por (plataforma, vendedor) exactos; propio por nombre del vendedor o de la tienda."""
    ex = id_importado(plataforma, vendedor)
    if any(x["id"] == ex for x in dirs):
        return ex
    for n in (norm(vendedor), norm(plataforma)):
        c = [x["id"] for x in dirs if x["origen"] == "Propio" and n in _nombres(x)]
        if len(c) == 1:
            return c[0]
    return None


def resolver_tienda(texto: str, offers: pd.DataFrame | None = None, base: Path | None = None) -> tuple[str | None, bool]:
    """Para registrar una compra: reutiliza el distribuidor que coincide o crea uno propio («Por evaluar»). -> (id, creado)."""
    texto = _texto(texto, 80)
    if not texto:
        return None, False
    dirs = directorio(offers, base)
    if did := asociar_texto(dirs, texto):
        return did, False
    if _duplicado(dirs, texto):               # ambiguo (varios con el mismo nombre): no se adivina ni se duplica
        return None, False
    return crear(texto, "", "Otro", offers, base), True


def estadisticas(dirs: list[dict], d: dict, offers: pd.DataFrame) -> dict[str, dict]:
    """Por distribuidor: precios de referencia, perfumes asociados, compras y gasto real. Todo calculado aquí, sin IA."""
    st = {x["id"]: {"ofertas": 0, "ofertas_manuales": 0, "claves": set(), "compras": 0, "gasto": 0.0, "botellas": 0, "ultima_compra": None,
                    "compras_ids": [], "claves_compradas": set()} for x in dirs}
    if offers is not None and len(offers):
        for plat, vend, clave, origen in zip(offers["plataforma"], offers["vendedor"], offers["clave"], offers["origen"]):
            did = asociar_precio(dirs, plat, vend)
            if did:
                s = st[did]
                s["ofertas"] += 1
                s["ofertas_manuales"] += origen == "Manual"
                s["claves"].add(clave)
    for c in d["compras"]:
        did = c.get("distribuidor_id") if c.get("distribuidor_id") in st else asociar_texto(dirs, c["tienda"])
        if did:
            s = st[did]
            s["compras"] += 1
            s["gasto"] = round(s["gasto"] + float(c["total"]), 2)
            s["botellas"] += int(c["cantidad"])
            s["compras_ids"].append(c["id"])
            s["claves_compradas"].add(c["clave"])
            if s["ultima_compra"] is None or c["fecha"] > s["ultima_compra"]:
                s["ultima_compra"] = c["fecha"]
    return st
