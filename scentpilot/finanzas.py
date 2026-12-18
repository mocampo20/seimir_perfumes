"""Finanzas personales: gastos, presupuestos, estimaciones de deseos y valor de reposición.

Reglas:
- El gasto real sale SOLO de las compras registradas (personal.json -> compras). Nunca de precios de catálogo.
- Las botellas sin compra (regalos, «ya lo tenía») tienen costo DESCONOCIDO: no suman nada. Una compra de $0 es un costo real de cero.
- Los precios del Excel son de REFERENCIA; las estimaciones se rotulan como tales y nunca tratan un precio faltante como cero.
- Funciones puras (sin Streamlit); los presupuestos viven en data/user/presupuestos.json.
"""
from __future__ import annotations

import math
from datetime import date
from pathlib import Path

import pandas as pd

from . import data, personal

MESES = ["Ene", "Feb", "Mar", "Abr", "May", "Jun", "Jul", "Ago", "Sep", "Oct", "Nov", "Dic"]
PRESUPUESTOS = "presupuestos.json"


def dinero(x) -> float:
    return round(float(x), 2)


def mes_de(f: date) -> str:
    return f"{f.year:04d}-{f.month:02d}"


def mes_txt(m: str) -> str:
    return f"{MESES[int(m[5:7]) - 1]} {m[:4]}"


# ------------------------------------------------------------------ gastos
def compras_df(d: dict, catalog: pd.DataFrame) -> pd.DataFrame:
    """Una fila por compra registrada, con perfume, marca y categoría del catálogo."""
    info = {k: (p, m, c) for k, p, m, c in zip(catalog["clave"], catalog["perfume"], catalog["marca"], catalog["categoria"])}
    filas = []
    for c in d["compras"]:
        marca, perfume, _ = (c["clave"].split(" | ") + ["", ""])[:3]
        p, m, cat = info.get(c["clave"], (perfume or c["clave"], marca, "Sin clasificar"))
        f = date.fromisoformat(c["fecha"])
        filas.append({"id": c["id"], "clave": c["clave"], "fecha": pd.Timestamp(f), "mes": mes_de(f), "anio": f.year,
                      "tienda": c["tienda"], "ml": c["ml"], "cantidad": c["cantidad"], "total": dinero(c["total"]),
                      "notas": c["notas"], "perfume": p, "marca": m, "categoria": cat})
    cols = ["id", "clave", "fecha", "mes", "anio", "tienda", "ml", "cantidad", "total", "notas", "perfume", "marca", "categoria"]
    df = pd.DataFrame(filas, columns=cols).astype({"total": float, "cantidad": int, "anio": int})   # también si está vacío
    df["fecha"] = pd.to_datetime(df["fecha"])
    return df.sort_values("fecha", ascending=False, kind="stable").reset_index(drop=True)


def filtrar(df: pd.DataFrame, desde=None, hasta=None, claves=(), marcas=(), categorias=(), tiendas=()) -> pd.DataFrame:
    v = df
    if desde:
        v = v[v["fecha"] >= pd.Timestamp(desde)]
    if hasta:
        v = v[v["fecha"] <= pd.Timestamp(hasta)]
    for col, vals in (("clave", claves), ("marca", marcas), ("categoria", categorias), ("tienda", tiendas)):
        if vals:
            v = v[v[col].isin(vals)]
    return v


def resumen_gasto(df: pd.DataFrame, hoy: date | None = None) -> dict:
    """Totales históricos. Promedio mensual = total / meses naturales desde la primera compra hasta el mes actual (inclusive)."""
    hoy = hoy or date.today()
    total = dinero(df["total"].sum())
    out = {"total": total, "compras": len(df), "mes": dinero(df.loc[df["mes"] == mes_de(hoy), "total"].sum()),
           "anio": dinero(df.loc[df["anio"] == hoy.year, "total"].sum()), "promedio_mensual": None, "periodo": "Sin compras registradas"}
    if len(df):
        primero = df["mes"].min()
        meses = max((hoy.year - int(primero[:4])) * 12 + hoy.month - int(primero[5:7]) + 1, 1)
        out["promedio_mensual"] = dinero(total / meses)
        out["periodo"] = f"{mes_txt(primero)} a {mes_txt(mes_de(hoy))} ({meses} {'mes' if meses == 1 else 'meses'})"
    return out


def gasto_mensual(df: pd.DataFrame, hoy: date | None = None) -> pd.DataFrame:
    """Gasto por mes natural, incluyendo meses sin compras (gasto 0 real: no hubo compras ese mes)."""
    if df.empty:
        return pd.DataFrame({"mes": [], "total": []})
    hoy = hoy or date.today()
    meses = pd.period_range(df["mes"].min(), max(df["mes"].max(), mes_de(hoy)), freq="M").strftime("%Y-%m")
    g = df.groupby("mes")["total"].sum().reindex(meses, fill_value=0.0)
    return pd.DataFrame({"mes": g.index, "total": g.values.round(2)})


def agrupar(df: pd.DataFrame, col: str) -> pd.Series:
    return df.groupby(col)["total"].sum().round(2).sort_values(ascending=False)


def mas_caras(df: pd.DataFrame, n: int = 5) -> pd.DataFrame:
    return df.sort_values("total", ascending=False).head(n)


def precios_promedio(df: pd.DataFrame) -> dict:
    """Promedio por compra y por botella (total / cantidad), solo con compras registradas."""
    if df.empty:
        return {"por_compra": None, "por_botella": None}
    return {"por_compra": dinero(df["total"].mean()), "por_botella": dinero(df["total"].sum() / df["cantidad"].sum())}


def botellas_sin_costo(d: dict) -> int:
    return sum(1 for b in d["coleccion"] if not b["compra_id"])


# ------------------------------------------------------------------ presupuestos
def cargar_presupuestos(base: Path | None = None) -> dict[str, float]:
    f = (base or personal.USER) / PRESUPUESTOS
    try:
        import json
        return {k: float(v) for k, v in json.loads(f.read_text(encoding="utf-8")).items()}
    except (OSError, ValueError, AttributeError):
        return {}


def guardar_presupuesto(mes: str, monto: float | None, base: Path | None = None) -> None:
    """Crea o corrige el presupuesto de un mes (AAAA-MM). `None` lo elimina."""
    p = cargar_presupuestos(base)
    if monto is not None and not (math.isfinite(float(monto)) and float(monto) > 0):
        raise ValueError("El presupuesto debe ser un monto mayor a $0.")
    if monto is None:
        p.pop(mes, None)
    else:
        p[mes] = dinero(monto)
    personal.escribir_json((base or personal.USER) / PRESUPUESTOS, dict(sorted(p.items())))


def estado_presupuesto(presupuesto: float, gasto: float) -> dict:
    restante = dinero(presupuesto - gasto)
    return {"presupuesto": dinero(presupuesto), "gasto": dinero(gasto), "restante": restante,
            "excedido": restante < 0, "pct": (gasto / presupuesto) if presupuesto else None}


# ------------------------------------------------------------------ lista de deseos
def resumen_deseos(d: dict, catalog: pd.DataFrame, offers: pd.DataFrame) -> dict:
    """Estimaciones con precios de REFERENCIA importados. Los perfumes sin precio no cuentan como cero."""
    ref = dict(zip(catalog["clave"], catalog["precio_min"]))
    claves = [x["clave"] for x in d["deseos"]]
    con = [k for k in claves if pd.notna(ref.get(k))]
    objetivos = [x["precio_objetivo"] for x in d["deseos"] if x["precio_objetivo"] is not None]
    ahorro, n_ahorro = 0.0, 0
    for k in claves:
        o = offers[offers["clave"] == k]
        if len(o) < 2:
            continue
        mejor = o["precio"].min()
        for g in data.grupos_comparables(o)[0]:       # mismo perfume, concentración y ml
            if g["ahorro"] is not None and g["menor"] == mejor:
                ahorro += g["ahorro"]
                n_ahorro += 1
    return {"deseos": len(claves), "con_referencia": len(con), "sin_referencia": len(claves) - len(con),
            "estimado": dinero(sum(ref[k] for k in con)), "objetivos": dinero(sum(objetivos)),
            "con_objetivo": len(objetivos), "sin_objetivo": len(claves) - len(objetivos),
            "ahorro": dinero(ahorro), "ahorro_n": n_ahorro}


# ------------------------------------------------------------------ valor de reposición
def valor_reposicion(d: dict, offers: pd.DataFrame) -> dict:
    """Valor de reposición ESTIMADO: precio de referencia más bajo del mismo perfume, concentración y ml.

    Incluye regalos. No es un costo real ni un valor de reventa.
    """
    ok = offers[offers["concentracion"].notna() & offers["ml"].notna()]
    ref = {(k, int(ml)): pr for (k, ml), pr in ok.groupby(["clave", "ml"])["precio"].min().items()}
    valor, valoradas, faltan = 0.0, 0, []
    for b in d["coleccion"]:
        if not b["ml"]:
            faltan.append((b["clave"], "sin tamaño registrado"))
        elif (b["clave"], b["ml"]) in ref:
            valor += ref[(b["clave"], b["ml"])]
            valoradas += 1
        else:
            faltan.append((b["clave"], "sin precio de referencia comparable"))
    n = len(d["coleccion"])
    return {"valor": dinero(valor), "valoradas": valoradas, "botellas": n,
            "cobertura": (valoradas / n) if n else None, "faltantes": faltan}
