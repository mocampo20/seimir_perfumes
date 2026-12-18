from datetime import date

import pandas as pd
import streamlit as st

from scentpilot import data, personal, theme, ui_importar, ui_personal as ui, usuario
from scentpilot.data import CATEGORIAS
from scentpilot.state import get_all

_, catalog, _ = get_all()
d = personal.cargar()
res = personal.resumen(d)
ss = st.session_state

theme.header("Mi colección", "Tus perfumes, botellas y compras registradas.")
ui.mostrar_aviso()
k = st.columns(4)
k[0].markdown(theme.kpi("frasco", "Perfumes únicos", str(res["unicos"])), unsafe_allow_html=True)
k[1].markdown(theme.kpi("frasco", "Botellas en total", str(res["botellas"])), unsafe_allow_html=True)
k[2].markdown(theme.kpi("estrella", "Perfumes favoritos", str(res["favoritos"])), unsafe_allow_html=True)
k[3].markdown(theme.kpi("cartera", "Compras registradas", ui.mxn(res["total"]).replace(" MXN", ""), "MXN"), unsafe_allow_html=True)
st.write("")
ui.acciones_coleccion(catalog)
if res["unicos"]:
    if st.button("Analizar mi colección", icon=":material/fingerprint:", key="col_adn",
                 help="Abre Mi ADN olfativo. La IA solo se consulta si ahí pulsas «Interpretar mi ADN con IA»."):
        st.switch_page("views/adn.py")
st.write("")
tab_col, tab_hist, tab_imp = st.tabs(["Mi colección", "Historial de compras", "Importar mi colección"])

# ------------------------------------------------------------------ colección
with tab_col:
    por_clave: dict[str, list] = {}
    for b in d["coleccion"]:
        por_clave.setdefault(b["clave"], []).append(b)
    filas = pd.DataFrame([ui.fila_catalogo(catalog, c) for c in por_clave]) if por_clave else pd.DataFrame()
    for _c in ("clasificacion", "inspirado_en"):
        if not filas.empty and _c not in filas:
            filas[_c] = None
    if filas.empty:
        theme.vacio("Tu colección está vacía", "Marca perfumes como «Lo tengo» o registra una compra desde el catálogo.")
        st.page_link("views/catalogo.py", label="Explorar el catálogo", icon=":material/menu_book:")
    else:
        f1, f2, f3, f4, f5, f6 = st.columns([3, 3, 2, 2, 3, 2], vertical_alignment="bottom")
        q = f1.text_input("Buscar", placeholder="Buscar perfume o marca…", label_visibility="collapsed", key="col_q")
        marcas = f2.multiselect("Marca", sorted(filas["marca"].unique()), placeholder="Marca", label_visibility="collapsed", key="col_m")
        cat = f3.selectbox("Categoría", ["Todas"] + CATEGORIAS, label_visibility="collapsed", key="col_c")
        clase = f4.selectbox("Clasificación", ["Todas", "Principal", "Inspiración"], label_visibility="collapsed", key="col_cl",
                             help="«Inspiración» = aromas inspirados en otro perfume; son independientes de los originales.")
        pub_f = f5.selectbox("Público y tendencia", usuario.PUBLICOS, label_visibility="collapsed", key="col_pub", help=usuario.AYUDA_PUBLICO)
        solo_fav = f6.checkbox("Solo favoritos", key="col_f")
        v = usuario.filtrar(filas, q, marcas, cat, publico=pub_f)
        if clase != "Todas":
            es_i = v["clasificacion"].fillna("Principal") == "Inspiración"
            v = v[es_i if clase == "Inspiración" else ~es_i]
        if solo_fav:
            v = v[v["clave"].isin(d["favoritos"])]
        v = v.sort_values("perfume", key=lambda s: s.str.lower())
        st.markdown(f"**{len(v)}** perfumes")
        if pub_f != "Cualquiera":
            st.caption(f"Filtro «{pub_f}»: lo que no tiene público o tendencia registrados no se incluye (no se infiere).")
        if v.empty:
            theme.vacio("Sin resultados", "Prueba con otros filtros.")
        for i in range(0, len(v), 4):
            cols = st.columns(4)
            for col, (_, r) in zip(cols, v.iloc[i:i + 4].iterrows()):
                kk, bs = r["clave"], por_clave[r["clave"]]
                est = personal.estado(d, kk)
                lineas = "".join(f"<div class='sp-line'><b>{ui.ml_txt(b['ml'])}</b> · {b['tipo']} · {ui.fecha_txt(b['fecha'])}</div>"
                                 for b in bs)
                notas = next((b["notas"] for b in bs if b["notas"]), "")
                insp = ("<div class='sp-line'><b>Inspiración</b>" + (f" de {theme.dato(r['inspirado_en'])}" if isinstance(r.get("inspirado_en"), str) and r["inspirado_en"] else "") + "</div>"
                        if r.get("clasificacion") == "Inspiración" else "")
                cuerpo = (f"{insp}<div class='est'>{theme.estado_chips(est)}</div><div class='bt' style='min-height:84px;margin-top:6px'>"
                          f"{lineas}" + (f"<div class='sp-line'><i>{theme.dato(notas[:70])}</i></div>" if notas else "") + "</div>")
                with col:
                    st.markdown(theme.tarjeta(r, usuario.imagen_uri(r["imagen"]), cuerpo), unsafe_allow_html=True)
                    st.button("Ver perfume", key=f"cv_{kk}", type="primary", width="stretch", on_click=ui.ir_detalle, args=(kk,))
                    sin_costo = [b for b in bs if not b["compra_id"]]
                    if st.button("Registrar nueva compra", key=f"rn_{kk}", icon=":material/shopping_bag:", width="stretch"):
                        ui.dlg_compra(r, f"rn_{kk}", nota="Agrega botella(s) NUEVAS y su gasto. "
                                      "Para el costo de una botella que ya tienes, usa «Registrar costo de adquisición».")
                    if sin_costo and st.button("Registrar costo de adquisición", key=f"rc_{kk}", icon=":material/receipt_long:", width="stretch"):
                        ui.dlg_costo(r, sin_costo, f"rc_{kk}")
                    if st.button("Editar botellas", key=f"eb_{kk}", icon=":material/edit:", width="stretch"):
                        ui.dlg_botellas(r, bs, f"eb_{kk}")
                    st.write("")

# ------------------------------------------------------------------ historial de compras
with tab_hist:
    compras = personal.compras_ordenadas(d)
    m = st.columns(2)
    m[0].metric("Total de compras registradas", f"{ui.mxn(res['total'])}")
    m[1].metric("Número de compras", res["compras"])
    st.caption("Solo cuentan las compras que registraste. Las botellas «Ya lo tenía» o «Regalo» no generan gasto.")
    if not compras:
        theme.vacio("Aún no hay compras registradas", "Usa «Registrar compra» en un perfume del catálogo o de tu lista de deseos.")
    else:
        ui.gestion_compras(catalog, compras, "hc")

# ------------------------------------------------------------------ importar colección
with tab_imp:
    ui_importar.panel(catalog, d)
