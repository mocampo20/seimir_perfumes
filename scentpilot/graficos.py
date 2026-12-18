"""Gráficos Plotly con la identidad visual (azul marino, violeta, lavanda y dorado champán)."""
from __future__ import annotations

import plotly.graph_objects as go
import streamlit as st

from . import finanzas, theme

BASE = dict(paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", font=dict(color="#B7B5C9"),
            margin=dict(l=10, r=10, t=10, b=10), height=300)
PALETA = ["#8B5CF6", "#D4B483", "#C4A7FF", "#2DD4BF", "#6B7090", "#A78BFA", "#E6CFA3", "#5EEAD4"]


def mostrar(fig) -> None:
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})


def barras_mensuales(g, presupuestos: dict | None = None) -> go.Figure:
    """Barras de gasto por mes; con `presupuestos` dibuja además el tope mensual (línea dorada)."""
    x = [finanzas.mes_txt(m) for m in g["mes"]]
    fig = go.Figure(go.Bar(x=x, y=g["total"], name="Gasto", marker=dict(color="#8B5CF6", cornerradius=6),
                           hovertemplate="%{x}: $%{y:,.2f} MXN<extra></extra>"))
    if presupuestos:
        pres = [presupuestos.get(m) for m in g["mes"]]
        fig.add_trace(go.Scatter(x=x, y=pres, name="Presupuesto", mode="markers+lines", connectgaps=False,
                                 line=dict(color="#D4B483", dash="dot"), marker=dict(color="#D4B483", size=8),
                                 hovertemplate="%{x}: $%{y:,.2f} MXN<extra></extra>"))
    fig.update_layout(**BASE, yaxis=dict(gridcolor="#34394F", tickprefix="$"), bargap=.45,
                      legend=dict(orientation="h", y=1.12), showlegend=bool(presupuestos))
    return fig


def dona(serie, centro: str, colores: dict | None = None) -> go.Figure:
    cols = [(colores or {}).get(n, PALETA[i % len(PALETA)]) for i, n in enumerate(serie.index)]
    fig = go.Figure(go.Pie(labels=list(serie.index), values=list(serie.values), hole=.64, sort=False,
                           marker=dict(colors=cols, line=dict(color="#111322", width=2)),
                           hovertemplate="%{label}: $%{value:,.2f} MXN<extra></extra>"))
    fig.update_layout(**BASE, legend=dict(font=dict(size=11)),
                      annotations=[dict(text=centro, showarrow=False, font=dict(size=14))])
    return fig


def barras_h(serie, n: int = 8) -> go.Figure:
    s = serie.head(n)
    fig = go.Figure(go.Bar(x=list(s.values), y=list(s.index), orientation="h",
                           marker=dict(color="#8B5CF6", cornerradius=6),
                           hovertemplate="%{y}: $%{x:,.2f} MXN<extra></extra>"))
    fig.update_layout(**{**BASE, "height": 300}, yaxis=dict(autorange="reversed"),
                      xaxis=dict(gridcolor="#34394F", tickprefix="$"))
    return fig


def barras_conteo(pares: list[tuple[str, int]], n: int = 8, unidad: str = "perfume(s)") -> go.Figure:
    """Barras horizontales de conteos (sin dinero)."""
    p = pares[:n]
    fig = go.Figure(go.Bar(x=[v for _, v in p], y=[k for k, _ in p], orientation="h",
                           marker=dict(color="#8B5CF6", cornerradius=6),
                           hovertemplate=f"%{{y}}: %{{x}} {unidad}<extra></extra>"))
    fig.update_layout(**{**BASE, "height": max(120, 40 * len(p) + 40)}, yaxis=dict(autorange="reversed"),
                      xaxis=dict(gridcolor="#34394F", dtick=1))
    return fig


def seccion(titulo: str, **kw):
    """Tarjeta (contenedor con borde) con título; úsala como `with seccion("Título"):`."""
    c = st.container(border=True, **kw)
    with c:
        st.markdown(theme.card_title(titulo), unsafe_allow_html=True)
    return c


def vacio_grafico(texto: str) -> None:
    theme.vacio("Sin datos todavía", texto)
