"""Utilidades deterministas de «Descubrir perfumes» (sin IA, sin red).

- Muestra equilibrada de candidatos: no favorece a un perfume por tener más metadatos ni por orden alfabético.
- Filtrado de sugerencias externas: quita lo ya registrado en el catálogo, duplicados y lo que no tenga una fuente
  realmente consultada; elimina cualquier mención comercial (precios, ofertas, descuentos).
"""
from __future__ import annotations

import hashlib
import re

import pandas as pd

from . import usuario
from .usuario import norm
from .verificacion import _nombre_base, conc_canonica

_COMERCIAL = re.compile(r"(\$\s?\d|\b\d+([.,]\d+)?\s?(mxn|usd|pesos|dolares|euros)\b|\bmxn\b|\busd\b|descuent|ofert|promoci|rebaja|barato|"
                        r"cupon|envio gratis|en venta|\bcomprar en\b|disponible en)")


def _h(semilla: str, k: str) -> str:
    return hashlib.sha1(f"{semilla}|{k}".encode()).hexdigest()


def muestra_equilibrada(c: pd.DataFrame, n: int, semilla: str) -> pd.DataFrame:
    """Hasta `n` filas repartidas por marca (round-robin) y ordenadas por un hash estable: reproducible, sin sesgo por datos."""
    if len(c) <= n:
        return c.assign(_o=[_h(semilla, k) for k in c["clave"]]).sort_values("_o").drop(columns="_o")
    grupos = {m: g.assign(_o=[_h(semilla, k) for k in g["clave"]]).sort_values("_o") for m, g in c.groupby("marca")}
    orden = sorted(grupos, key=lambda m: _h(semilla, m))
    claves, i = [], 0
    while len(claves) < n:
        hubo = False
        for m in orden:
            g = grupos[m]
            if i < len(g) and len(claves) < n:
                claves.append(g.iloc[i]["clave"])
                hubo = True
        if not hubo:
            break
        i += 1
    return c.set_index("clave").loc[claves].reset_index()


def identidades_registradas(catalog: pd.DataFrame) -> set[tuple[str, str]]:
    """(marca, nombre base sin concentración) de TODO el catálogo (también archivados)."""
    return {(norm(m), _nombre_base(p)) for m, p in zip(catalog["marca"], catalog["perfume"])}


def lista_excluidos(catalog: pd.DataFrame, maximo: int = 2000, prioritarias: set | None = None) -> list[str]:
    """«Casa – Perfume» de todo el catálogo (también archivados). Con `prioritarias` (claves) esas van primero: si la consulta debe recortarse,
    lo recortado es lo menos relevante; el rechazo completo de lo registrado lo hace siempre `filtrar_externas` en Python."""
    pri = set(prioritarias or ())
    claves = list(catalog["clave"]) if "clave" in catalog else [None] * len(catalog)
    todos = {f"{m} – {p}" for m, p in zip(catalog["marca"], catalog["perfume"])}
    primeros = sorted({f"{m} – {p}" for k, m, p in zip(claves, catalog["marca"], catalog["perfume"]) if k in pri})
    return (primeros + sorted(todos - set(primeros)))[:maximo]


def exclusiones_compactas(excluidos: list[str], presupuesto: int) -> tuple[dict, int, bool]:
    """Agrupa por casa (sin repetirla) respetando un presupuesto de caracteres, en el orden recibido. -> (por_casa, enviadas, recortada)."""
    por, usados, n = {}, 2, 0
    for e in excluidos:
        marca, _, perf = e.partition(" – ")
        costo = len(perf) + 4 + (0 if marca in por else len(marca) + 8)
        if usados + costo > presupuesto:
            break
        por.setdefault(marca, []).append(perf)
        usados += costo
        n += 1
    return por, n, n < len(excluidos)


def sin_comercial(texto: str | None) -> str | None:
    """Quita las frases con precios, ofertas o descuentos (el descubrimiento no trata nada comercial)."""
    if not texto:
        return None
    frases = re.split(r"(?<=[.!?])\s+", texto)
    ok = [f for f in frases if not _COMERCIAL.search(norm(f))]
    return " ".join(ok).strip() or None


def filtrar_externas(items: list[dict], fuentes: list[dict], registradas: set[tuple[str, str]],
                     publico: str = "Cualquiera", categoria: str = "Cualquiera") -> tuple[list[dict], dict]:
    """Devuelve (sugerencias válidas, descartadas por motivo). Cada sugerencia queda con las fuentes consultadas que la respaldan."""
    por_url = {f["url"]: f for f in fuentes if f.get("url")}
    vistos, out = set(), []
    desc = {"ya_registrados": 0, "sin_fuente": 0, "duplicados": 0, "otro_publico": 0, "sin_publico": 0,
            "otra_categoria": 0, "sin_categoria": 0}
    for x in items:
        ident = (norm(x["marca"]), _nombre_base(x["nombre"]))
        if ident in registradas:
            desc["ya_registrados"] += 1
            continue
        if ident in vistos:
            desc["duplicados"] += 1
            continue
        tend = x.get("tendencia_olfativa") if x.get("origen_tendencia") else None     # sin origen declarado (oficial/comunidad) no se acepta
        pub_ = x.get("publico")
        if publico != "Cualquiera" and not usuario.coincide_publico(pub_, tend, publico):      # solo se acepta la clasificación confirmada; nunca se asume
            falta = not pub_ or (usuario._REQUISITO[publico][1] is not None and not tend)       # sin dato = no confirmado; con dato distinto = otro
            desc["sin_publico" if falta else "otro_publico"] += 1
            continue
        if categoria != "Cualquiera":                      # categoría concreta: solo lo confirmado con evidencia; lo dudoso se excluye
            insp, cat_ = bool(x.get("es_inspiracion")), x.get("categoria")
            if not (insp if categoria == "Inspiración" else (cat_ == categoria and not insp)):
                desc["sin_categoria" if not insp and not cat_ else "otra_categoria"] += 1
                continue
        resp = [por_url[u] for u in x.get("respaldo", []) if u in por_url]
        if not resp:
            desc["sin_fuente"] += 1
            continue
        vistos.add(ident)
        out.append({"nombre": x["nombre"], "marca": x["marca"], "concentracion": conc_canonica(x.get("concentracion")), "publico": pub_, "origen_publico": x.get("origen_publico") if pub_ else None,
                    "tendencia_olfativa": tend, "origen_tendencia": x.get("origen_tendencia") if tend else None,
                    "categoria": x.get("categoria"), "evidencia_categoria": x.get("evidencia_categoria") if x.get("categoria") else None,
                    "es_inspiracion": bool(x.get("es_inspiracion")), "inspirado_en": x.get("inspirado_en") if x.get("es_inspiracion") else None,
                    "motivo": sin_comercial(x.get("motivo")), "fuentes": resp})
    return out, desc
