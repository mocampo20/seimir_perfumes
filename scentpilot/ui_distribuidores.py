"""Piezas de interfaz del directorio de distribuidores: selector para compras y precios (reutilizable en cualquier formulario)."""
from __future__ import annotations

import streamlit as st

from . import distribuidores as dd
from .state import get_all


def _dirs():
    offers, _, _ = get_all()
    return offers, dd.directorio(offers)


def selector_tienda(contenedor, key: str, valor: str = ""):
    """Selector de distribuidor guardado + campo «Tienda» para escribir uno nuevo. -> (id elegido | None, texto escrito)."""
    _, dirs = _dirs()
    activos = [x for x in dirs if not x["archivado"]]
    ids = [""] + [x["id"] for x in activos]
    previo = dd.asociar_texto(dirs, valor) if valor else None
    sel = contenedor.selectbox("Distribuidor de tu directorio (opcional)", ids, index=ids.index(previo) if previo in ids else 0, key=f"{key}_dist",
                               format_func=lambda i: "— Elige uno o escribe abajo —" if not i else dd.etiqueta(dd.por_id(dirs, i)),
                               help="Reutiliza un distribuidor existente para no duplicarlo. Si escribes una tienda nueva se agrega a tu directorio como «Por evaluar».")
    nuevo = contenedor.text_input("Tienda", value=valor if valor and not previo else "", key=f"{key}_tienda", placeholder="Ej. Liverpool (o elige arriba)")
    return sel or None, nuevo.strip()


def tienda_final(sel: str | None, nuevo: str) -> tuple[str, str | None]:
    """(texto de la tienda, id del distribuidor si ya existe). Lo escrito manda sobre lo elegido."""
    if nuevo:
        _, dirs = _dirs()
        return nuevo, dd.asociar_texto(dirs, nuevo)
    if sel:
        _, dirs = _dirs()
        x = dd.por_id(dirs, sel)
        return (x["nombre"] if x else ""), sel
    return "", None


def asegurar(texto: str, did: str | None) -> str | None:
    """Id del distribuidor para la compra: el existente, o uno nuevo («Por evaluar») si la tienda es nueva. Nunca duplica."""
    if did or not texto:
        return did
    offers, _ = _dirs()
    nuevo, _creado = dd.resolver_tienda(texto, offers)
    return nuevo
