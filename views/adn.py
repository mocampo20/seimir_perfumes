import streamlit as st

from scentpilot import adn, graficos, ia, personal, theme, ui_ia, ui_personal as ui
from scentpilot.state import get_all

_, catalog, _ = get_all()
d = personal.cargar()
ss = st.session_state
theme.header("Mi ADN olfativo", "La huella de tu colección y tus gustos, calculada con tus datos.")
r = adn.construir(d, catalog)

if not r["perfumes_en_coleccion"]:
    theme.vacio("Tu colección está vacía", "Marca perfumes como «Lo tengo» para construir tu ADN olfativo.")
    st.page_link("views/catalogo.py", label="Explorar el catálogo", icon=":material/menu_book:")
    st.stop()

cob = r["cobertura"]
k = st.columns(4)
k[0].markdown(theme.kpi("frasco", "Perfumes en colección", str(r["perfumes_en_coleccion"])), unsafe_allow_html=True)
k[1].markdown(theme.kpi("estrella", "Con datos olfativos", f"{cob['con_algun_dato']} de {r['perfumes_en_coleccion']}"), unsafe_allow_html=True)
k[2].markdown(theme.kpi("tendencia", "Familias distintas", str(r["diversidad"]["familias_distintas"])), unsafe_allow_html=True)
k[3].markdown(theme.kpi("corazon", "Acordes distintos", str(r["diversidad"]["acordes_distintos"])), unsafe_allow_html=True)
st.caption("Todas las cifras se calculan en Python con lo que registraste; la IA solo las interpreta. "
           "Tener un perfume no significa que te guste: las preferencias vienen de favoritos y valoraciones.")

if not r["suficiente"]:
    st.info(r["limitacion"] + " Agrega familia, acordes o notas en el detalle de cada perfume (puedes usar «Investigar con IA»).")

a, b = st.columns(2)
with a, graficos.seccion("Familias olfativas (composición)"):
    if r["familias"]:
        st.plotly_chart(graficos.barras_conteo(r["familias"]), width="stretch", config={"displayModeBar": False})
    else:
        theme.vacio("Sin familias registradas", "Registra la familia olfativa de tus perfumes.")
with b, graficos.seccion("Acordes más comunes (composición)"):
    if r["acordes"]:
        st.plotly_chart(graficos.barras_conteo(r["acordes"]), width="stretch", config={"displayModeBar": False})
    else:
        theme.vacio("Sin acordes registrados", "Registra los acordes de tus perfumes.")
c, e = st.columns(2)
with c, graficos.seccion("Categorías"):
    st.plotly_chart(graficos.barras_conteo(r["categorias"]), width="stretch", config={"displayModeBar": False})
with e, graficos.seccion("Preferencias declaradas"):
    p = r["preferencias"]
    if r["hay_preferencias"]:
        if p["favoritos"]:
            st.markdown("**Favoritos:** " + ", ".join(ui_ia.esc(x) for x in p["favoritos"]), unsafe_allow_html=True)
        if p["valorados_alto"]:
            st.markdown(f"**Valorados con {adn.GUSTA}★ o más:** " + ", ".join(ui_ia.esc(x) for x in p["valorados_alto"]), unsafe_allow_html=True)
        if p["valorados_bajo"]:
            st.markdown(f"**Valorados con {adn.NO_GUSTA}★ o menos:** " + ", ".join(ui_ia.esc(x) for x in p["valorados_bajo"]), unsafe_allow_html=True)
    else:
        theme.vacio("Sin preferencias registradas", "Marca favoritos o valora tus perfumes para distinguir lo que te gusta de lo que solo tienes.")

if r["redundancias"] or r["familias_ausentes"]:
    with graficos.seccion("Redundancias y perfiles poco representados"):
        for x in r["redundancias"]:
            st.markdown(f"• **{ui_ia.esc(x['a'])}** y **{ui_ia.esc(x['b'])}** comparten acordes: {ui_ia.esc(', '.join(x['acordes_compartidos']))}",
                        unsafe_allow_html=True)
        if r["familias_ausentes"]:
            st.markdown("Familias de referencia sin representación en tus datos: " + ui_ia.esc(", ".join(r["familias_ausentes"])))
            st.caption("Es una referencia general, no una recomendación: no implica que debas tener esas familias.")

# ------------------------------------------------------------------ interpretación con IA
st.write("")
with graficos.seccion("Interpretación con IA"):
    payload = adn.payload_ia(r)
    h = ia.huella(payload)
    ui_ia.aviso_modo()
    if not r["suficiente"]:
        st.caption("Sin datos olfativos suficientes no se consulta a la IA: no se inventan perfiles.")
    else:
        if st.button("Interpretar mi ADN con IA", type="primary", icon=":material/auto_awesome:", key="adn_go"):
            ui_ia.ejecutar("adn_res", lambda: ia.interpretar_adn(payload))
        res = ui_ia.guardado("adn_res", "adn", h)
        if res:
            ui_ia.render_adn(res)
            if res.origen != "simulado" and st.button("Actualizar análisis", key="adn_re", icon=":material/refresh:"):
                ui_ia.ejecutar("adn_res", lambda: ia.interpretar_adn(payload, forzar=True))
                st.rerun()
        else:
            st.caption("Aún no hay un análisis guardado.")
