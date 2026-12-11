import streamlit as st

from scentpilot import data, theme
from scentpilot.data import CATEGORIAS, mxn
from scentpilot.state import get_all

offers, catalog, _ = get_all()
theme.header("Catálogo de perfumes", "Explora, filtra y conoce nuevos perfumes.")
st.markdown(f"{theme.badge('imp')} &nbsp;<span style='color:#9A97B8;font-size:.82rem'>Las categorías son provisionales "
            "(según la casa) y puedes corregirlas abajo. Los precios son de referencia importada, no verificados en vivo. "
            "El Excel no incluye notas olfativas.</span>", unsafe_allow_html=True)
st.write("")

f1, f2, f3 = st.columns([3, 2, 2])
q = f1.text_input("Buscar", placeholder="Buscar perfume o marca…", label_visibility="collapsed")
cat = f2.selectbox("Categoría", ["Todas"] + CATEGORIAS, label_visibility="collapsed")
orden = f3.selectbox("Orden", ["Marca (A-Z)", "Precio: menor a mayor", "Precio: mayor a menor"], label_visibility="collapsed")

v = catalog
if q:
    v = v[v["perfume"].str.contains(q, case=False) | v["marca"].str.contains(q, case=False)]
if cat != "Todas":
    v = v[v["categoria"] == cat]
if orden != "Marca (A-Z)":
    v = v.sort_values("precio_min", ascending=orden.startswith("Precio: menor"), na_position="last")

st.caption(f"{len(v)} perfumes")
if "n_cards" not in st.session_state:
    st.session_state.n_cards = 24
shown = v.head(st.session_state.n_cards)
st.markdown("<div class='sp-grid'>" + "".join(theme.perfume_card(r) for _, r in shown.iterrows()) + "</div>",
            unsafe_allow_html=True)
if len(v) > len(shown):
    st.write("")
    if st.button("Mostrar más"):
        st.session_state.n_cards += 24
        st.rerun()

st.write("")
with st.expander("✏️ Editar categoría de un perfume"):
    if len(v):
        sel = st.selectbox("Perfume", v["clave"], format_func=data.etiqueta)
        actual = v.loc[v["clave"] == sel, "categoria"].iloc[0]
        nueva = st.selectbox("Categoría", CATEGORIAS, index=CATEGORIAS.index(actual), key=f"cat_{sel}")
        if st.button("Guardar categoría"):
            data.save_override(sel, nueva)
            st.rerun()
sin = catalog[catalog["ofertas"] == 0]
with st.expander(f"Perfumes sin oferta con precio ({len(sin)})"):
    st.caption("Fichas del Excel sin precio registrado o sin oferta localizada. Se conservan en el catálogo.")
    st.dataframe(sin.assign(concentracion=sin["concentracion"].fillna("No disponible"))[["perfume", "marca", "concentracion"]],
                 hide_index=True, width="stretch",
                 column_config={"perfume": "Perfume", "marca": "Casa", "concentracion": "Concentración"})
