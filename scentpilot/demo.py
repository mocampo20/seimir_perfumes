"""Datos SIMULADOS de demostración (colección, wishlist, compras).

No provienen del Excel ni reflejan posesión o gasto reales del usuario.
Se generan de forma determinista a partir del catálogo importado.
"""
from __future__ import annotations

import pandas as pd

MESES = ["Jul", "Ago", "Sep", "Oct", "Nov", "Dic"]


def build_demo(catalog: pd.DataFrame) -> dict:
    pool = catalog[catalog["ofertas"] > 0].sample(n=20, random_state=7).reset_index(drop=True)
    coleccion = pool.iloc[:12].copy()
    wishlist = pool.iloc[12:20].copy()
    # Fechas simuladas: 2 por mes (días 3 y 9), de julio a diciembre de 2026; ninguna es futura (hoy: 11/12/2026)
    coleccion["mes"] = [MESES[i // 2] for i in range(len(coleccion))]
    coleccion["fecha"] = [f"{3 + 6 * (i % 2):02d}/{7 + i // 2:02d}/2026" for i in range(len(coleccion))]
    wishlist["precio_antes"] = (wishlist["precio_min"] * [1.0, 1.0, 1.28, 1.0, 1.0, 1.12, 1.0, 1.0]).round(0)
    # Perfil olfativo simulado
    perfil = {"Amaderado": 90, "Ámbar": 75, "Especiado": 70, "Cítrico": 55, "Aromático": 50}
    return {"coleccion": coleccion, "wishlist": wishlist, "perfil": perfil}


def gasto_por_mes(coleccion: pd.DataFrame) -> pd.DataFrame:
    g = coleccion.groupby("mes")["precio_min"].sum().reindex(MESES).fillna(0)
    return g.rename("gasto").reset_index()
