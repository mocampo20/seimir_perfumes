"""Campos de metadatos compartidos por 'Agregar perfume' y 'Editar información'."""
import streamlit as st

from .data import CATEGORIAS
from .usuario import lista

NA = "No disponible"
PUBLICO = [NA, "Masculino", "Femenino", "Unisex"]
TENDENCIA = ["No determinada", "Masculina", "Femenina", "Equilibrada"]
DURACION = [NA, "Corta", "Moderada", "Larga", "Muy larga"]
PROYECCION = [NA, "Suave", "Moderada", "Fuerte", "Muy fuerte"]
TEMPORADAS = ["Primavera", "Verano", "Otoño", "Invierno"]
OCASIONES = ["Diario", "Oficina", "Noche", "Citas", "Eventos formales", "Deporte"]
CONCENTRACIONES = [NA, "EDT", "EDP", "EDP Intense", "Parfum", "Extrait", "Eau Forte", "Colonia"]


def _idx(opciones, v):
    return opciones.index(v) if v in opciones else 0


def campos_meta(d: dict, key: str) -> dict:
    """Dibuja los campos dentro de un st.form y devuelve el diccionario de metadatos."""
    a, b = st.columns(2)
    cat = a.selectbox("Categoría", CATEGORIAS, index=_idx(CATEGORIAS, d.get("categoria") or "Sin clasificar"), key=f"{key}_cat")
    fam = b.text_input("Familia olfativa", d.get("familia") or "", placeholder="Ej. Amaderada oriental", key=f"{key}_fam")
    acordes = st.text_input("Acordes principales (separados por comas)", ", ".join(d.get("acordes") or []), key=f"{key}_ac")
    n1, n2, n3 = st.columns(3)
    ns = n1.text_input("Notas de salida", ", ".join(d.get("notas_salida") or []), key=f"{key}_ns")
    nc = n2.text_input("Notas de corazón", ", ".join(d.get("notas_corazon") or []), key=f"{key}_nc")
    nf = n3.text_input("Notas de fondo", ", ".join(d.get("notas_fondo") or []), key=f"{key}_nf")
    c1, c1b, c2, c3 = st.columns(4)
    pub = c1.selectbox("Público", PUBLICO, index=_idx(PUBLICO, d.get("publico")), key=f"{key}_pub",
                       help="Clasificación comercial de la marca. No restringe quién puede usarlo.")
    ten = c1b.selectbox("Tendencia olfativa", TENDENCIA, index=_idx(TENDENCIA, d.get("tendencia_olfativa")), key=f"{key}_ten",
                        help="Orientación olfativa PERCIBIDA, independiente del público: un Unisex puede tender a lo masculino o femenino. "
                             "No la deduzcas de una sola nota; «No determinada» si no lo sabes.")
    dur = c2.selectbox("Duración", DURACION, index=_idx(DURACION, d.get("duracion")), key=f"{key}_dur")
    pro = c3.selectbox("Proyección", PROYECCION, index=_idx(PROYECCION, d.get("proyeccion")), key=f"{key}_pro")
    t1, t2 = st.columns(2)
    tem = t1.multiselect("Temporadas", TEMPORADAS, default=[x for x in d.get("temporadas") or [] if x in TEMPORADAS], key=f"{key}_tem")
    oca = t2.multiselect("Ocasiones", OCASIONES, default=[x for x in d.get("ocasiones") or [] if x in OCASIONES], key=f"{key}_oca")
    k1, k2 = st.columns(2)
    clase = k1.selectbox("Clasificación", ["Principal", "Inspiración"], index=1 if d.get("clasificacion") == "Inspiración" else 0, key=f"{key}_clase",
                         help="«Inspiración» = aroma inspirado en otro perfume; es una identidad independiente del original (no hereda sus datos ni precios).")
    insp = k2.text_input("Inspirado en (opcional)", d.get("inspirado_en") or "", key=f"{key}_insp",
                         help="Solo aplica a la clasificación «Inspiración». Es una referencia; no copia datos ni precios del original.")
    desc = st.text_area("Descripción", d.get("descripcion") or "", key=f"{key}_desc")
    na = lambda v: None if v == NA else v  # noqa: E731
    return {"categoria": cat, "familia": fam.strip() or None, "acordes": lista(acordes), "notas_salida": lista(ns),
            "notas_corazon": lista(nc), "notas_fondo": lista(nf), "publico": na(pub), "tendencia_olfativa": None if ten == "No determinada" else ten, "duracion": na(dur),
            "proyeccion": na(pro), "temporadas": tem, "ocasiones": oca, "descripcion": desc.strip() or None,
            "clasificacion": "Inspiración" if clase == "Inspiración" else None,
            "inspirado_en": (insp.strip() or None) if clase == "Inspiración" else None}
