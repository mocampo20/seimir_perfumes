import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from scentpilot import data, theme
from scentpilot.data import mxn2
from scentpilot.state import get_all

offers, catalog, _ = get_all()
theme.header("Comparador de precios", "Compara los precios de referencia registrados para cada presentación.")
st.markdown(theme.badge("imp"), unsafe_allow_html=True)
st.caption("Precios importados del Excel como referencia: no son precios en vivo ni garantizan disponibilidad actual.")

multi = catalog[catalog["ofertas"] > 0].sort_values("ofertas", ascending=False)
n_of = dict(zip(multi["clave"], multi["ofertas"]))
sel = st.selectbox("Perfume (variante por concentración)", multi["clave"],
                   format_func=lambda k: f"{data.etiqueta(k)} · {n_of[k]} ofertas")
r = catalog[catalog["clave"] == sel].iloc[0]
o = offers[offers["clave"] == sel].sort_values("precio")
sin_precio = r.fichas_sin_precio
grupos, n_sin_pres = data.grupos_comparables(o)

a, b = st.columns([1, 3], gap="large")
a.markdown(f"<div class='sp-perf'><img src=\"{theme.placeholder(r.perfume, r.marca)}\" alt=''></div>", unsafe_allow_html=True)
with b:
    st.subheader(r.perfume)
    st.caption(f"{r.marca} · {r.concentracion} · {r.categoria}")
    mejor = o.iloc[0]
    st.metric("Menor precio registrado", mxn2(mejor.precio))
    st.markdown(f"**{mejor.plataforma}** · {mejor.vendedor} · "
                f"{f'{int(mejor.ml)} ml' if not pd.isna(mejor.ml) else 'Tamaño no disponible'}")

st.write("")
st.markdown("##### Ahorro entre ofertas comparables")
for g in grupos:
    if g["ahorro"] is None:
        st.info(f"{g['concentracion']} · {g['ml']} ml: solo hay 1 oferta registrada; no hay con qué comparar.")
    else:
        st.success(f"{g['concentracion']} · {g['ml']} ml: diferencia de {mxn2(g['ahorro'])} entre {g['ofertas']} ofertas "
                   f"({mxn2(g['menor'])} a {mxn2(g['mayor'])}).")
if len(grupos) > 1:
    st.warning("Hay presentaciones de distinto tamaño. No se calcula ahorro entre ellas; "
               "usa el precio por ml solo como referencia.")
if n_sin_pres:
    st.warning(f"{n_sin_pres} oferta(s) no tienen tamaño o concentración disponible; "
               "no se comparan ni se confirma ahorro con ellas.")

st.write("")
tabla = o.assign(
    ml_txt=o["ml"].map(lambda x: "No disponible" if pd.isna(x) else f"{int(x)} ml"),
    conc=o["concentracion"].fillna("No disponible"))[
    ["plataforma", "vendedor", "tipo_vendedor", "conc", "ml_txt", "precio", "precio_ml", "url"]]
st.dataframe(tabla, hide_index=True, width="stretch", column_config={
    "plataforma": st.column_config.TextColumn("Tienda", width="medium"),
    "vendedor": st.column_config.TextColumn("Vendedor", width="medium"),
    "tipo_vendedor": st.column_config.TextColumn(
        "Información del vendedor", width="medium",
        help="Según la hoja «Vendedores autorizados» del Excel de origen. No está verificada de forma "
             "independiente ni reciente. «Venta directa» = la tienda opera la oferta."),
    "conc": st.column_config.TextColumn("Concentración"),
    "ml_txt": st.column_config.TextColumn("Tamaño"),
    "precio": st.column_config.NumberColumn("Precio de referencia", format="$%.2f"),
    "precio_ml": st.column_config.NumberColumn("Precio por ml", format="$%.2f",
                                               help="Solo se calcula cuando el tamaño es conocido."),
    "url": st.column_config.LinkColumn("Enlace", display_text="Ver oferta")})

if len(sin_precio):
    with st.expander(f"Fichas sin precio registrado ({len(sin_precio)})"):
        st.caption("Existen en el Excel pero sin precio; no se tratan como ofertas.")
        for x in sin_precio:
            st.markdown(f"- {x['plataforma']}: [ver ficha]({x['url']})")

if len(o) > 1:
    fig = go.Figure(go.Bar(x=o["precio"], y=o["plataforma"] + " · " + o["vendedor"], orientation="h",
                           marker=dict(color=["#2DD4BF"] + ["#8B5CF6"] * (len(o) - 1), cornerradius=6)))
    fig.update_layout(paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", font=dict(color="#B7B5C9"),
                      height=60 + 40 * len(o), margin=dict(l=0, r=10, t=10, b=10),
                      yaxis=dict(autorange="reversed"), xaxis=dict(gridcolor="#34394F", tickprefix="$"))
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})
