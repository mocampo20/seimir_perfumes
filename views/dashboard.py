import plotly.graph_objects as go
import streamlit as st

from scentpilot import theme
from scentpilot.data import mxn
from scentpilot.demo import gasto_por_mes
from scentpilot.state import get_all

offers, catalog, d = get_all()
col, wish = d["coleccion"], d["wishlist"]
total = col["precio_min"].sum()
reposicion = col["precio_max"].sum()

theme.header("Inicio", "Resumen de tu colección, gastos y próximos objetivos.")
st.markdown(f"{theme.badge('sim')} &nbsp;<span style='color:#B7B5C9;font-size:.82rem'>Las secciones marcadas con DEMO usan datos "
            "simulados a partir del catálogo; no son tus compras ni gastos reales.</span>", unsafe_allow_html=True)
st.write("")

k = st.columns(4)
k[0].markdown(theme.kpi("frasco", "Perfumes en colección", str(len(col))), unsafe_allow_html=True)
k[1].markdown(theme.kpi("corazon", "En lista de deseos", str(len(wish))), unsafe_allow_html=True)
k[2].markdown(theme.kpi("cartera", "Gasto simulado (compras demo)", mxn(total), "MXN"), unsafe_allow_html=True)
k[3].markdown(theme.kpi("tendencia", "Valor de reposición simulado", mxn(reposicion), "MXN"), unsafe_allow_html=True)
st.caption("El gasto es la suma de los precios de referencia más bajos de la colección demo. "
           "El valor de reposición usa los precios de referencia más altos; es una estimación, no un gasto.")

PLOT = dict(paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", font=dict(color="#B7B5C9"),
            margin=dict(l=10, r=10, t=10, b=10), height=260)
c1, c2 = st.columns([3, 2])
with c1:
    st.markdown(theme.card_title("Gasto por mes", "sim"), unsafe_allow_html=True)
    g = gasto_por_mes(col)
    fig = go.Figure(go.Bar(x=g["mes"], y=g["gasto"], marker=dict(color="#8B5CF6", cornerradius=6),
                           hovertemplate="%{x}: $%{y:,.0f} MXN<extra></extra>"))
    fig.update_layout(**PLOT, yaxis=dict(gridcolor="#34394F", tickprefix="$"), bargap=.45)
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})
with c2:
    st.markdown(theme.card_title("Distribución de gastos", "sim"), unsafe_allow_html=True)
    dist = col.groupby("categoria")["precio_min"].sum()
    fig = go.Figure(go.Pie(labels=dist.index, values=dist.values, hole=.64, sort=False,
                           marker=dict(colors=[theme.CAT_COLOR[c] for c in dist.index], line=dict(color="#111322", width=2)),
                           hovertemplate="%{label}: $%{value:,.0f}<extra></extra>"))
    fig.update_layout(**PLOT, legend=dict(font=dict(size=11)),
                      annotations=[dict(text=f"<b>{mxn(total)}</b><br>MXN", showarrow=False, font=dict(size=15))])
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})

c3, c4, c5 = st.columns(3)
with c3:
    ult = col.assign(_f=col["fecha"].str[3:5] + col["fecha"].str[:2]).sort_values("_f").tail(2).iloc[::-1]
    items = "".join(theme.row_item(r.perfume, r.marca, f"{mxn(r.precio_min)} MXN · {r.fecha}") for r in ult.itertuples())
    st.markdown(f"<div class='sp-card'>{theme.card_title('Últimas compras', 'sim')}{items}</div>", unsafe_allow_html=True)
with c4:
    w = wish.assign(desc=1 - wish["precio_min"] / wish["precio_antes"]).sort_values("desc").iloc[-1]
    der = f"<span class='sp-off'>-{w.desc:.0%}</span>"
    linea = f"{mxn(w.precio_antes)} → <b>{mxn(w.precio_min)} MXN</b>"
    st.markdown(f"<div class='sp-card'>{theme.card_title('Próximas oportunidades', 'sim')}"
                f"{theme.row_item(w.perfume, w.marca, linea, der)}</div>", unsafe_allow_html=True)
with c5:
    bars = "".join(f"<div class='sp-bar'><span>{n}</span><i><u style='width:{v}%'></u></i><span style='width:36px;text-align:right'>{v}%</span></div>"
                   for n, v in d["perfil"].items())
    st.markdown(f"<div class='sp-card'>{theme.card_title('Tu perfil olfativo', 'sim')}{bars}</div>", unsafe_allow_html=True)

st.write("")
st.markdown(theme.card_title("Catálogo importado", "imp"), unsafe_allow_html=True)
m = st.columns(4)
m[0].metric("Variantes de perfume", len(catalog))
m[1].metric("Ofertas registradas", len(offers))
m[2].metric("Precio mediano de referencia", f"{mxn(offers['precio'].median())} MXN")
m[3].metric("Sin precio u oferta", int((catalog["ofertas"] == 0).sum()))
st.caption("Fuente: Catalogo_perfumes_Mexico.xlsx. Son precios de referencia importados, no precios en vivo.")
