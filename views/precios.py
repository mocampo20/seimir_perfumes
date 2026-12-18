from datetime import date

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from scentpilot import data, distribuidores as dd, precios, theme, ui_personal
from scentpilot.data import mxn2
from scentpilot.state import get_all

offers, catalog, _ = get_all()
ss = st.session_state
ui_personal.mostrar_aviso()
theme.header("Precios de referencia", "Compara los precios importados o registrados por ti para cada presentación.")
st.markdown(f"{theme.badge('imp')} &nbsp;<span style='color:#B7B5C9;font-size:.82rem'>{precios.ROTULO}</span>", unsafe_allow_html=True)
st.caption("Todo se calcula en tu equipo: la app no busca precios en la web ni en tiendas. El Excel original no se modifica; "
           "lo que registras o corriges se guarda aparte en data/user.")

if "prec_sel" in ss:                                           # viene del detalle del perfume o de la lista de deseos
    ss["prec_widget"] = ss.pop("prec_sel")
vis = catalog[~catalog["archivado"]].sort_values(["marca", "perfume", "concentracion"])
n_of = dict(zip(vis["clave"], vis["ofertas"]))
sel = st.selectbox("Perfume (variante por concentración)", vis["clave"], key="prec_widget",
                   format_func=lambda k: f"{data.etiqueta(k)} · {n_of[k]} precio(s)")
r = catalog[catalog["clave"] == sel].iloc[0]
o = offers[offers["clave"] == sel].sort_values("precio").reset_index(drop=True)
grupos, n_sin_pres = data.grupos_comparables(o)

a, b = st.columns([1, 3], gap="large")
a.markdown(f"<div class='sp-perf'><img src=\"{theme.placeholder(r.perfume, r.marca)}\" alt=''></div>", unsafe_allow_html=True)
with b:
    st.subheader(r.perfume)
    st.caption(f"{r.marca} · {r.concentracion if isinstance(r.concentracion, str) else 'Concentración no disponible'} · {r.categoria}")
    if len(o):
        mejor = o.iloc[0]
        st.metric("Menor precio de referencia", mxn2(mejor.precio))
        fecha = f" · registrado el {mejor.fecha_precio}" if mejor.fecha_precio else ""
        st.markdown(f"**{mejor.plataforma}** · {mejor.vendedor} · "
                    f"{f'{int(mejor.ml)} ml' if not pd.isna(mejor.ml) else 'Tamaño no disponible'} · {mejor.origen_precio}{fecha}")
    else:
        st.info("Esta variante aún no tiene precios de referencia. Puedes registrar uno abajo.")

if len(o):
    st.write("")
    st.markdown("##### Ahorro entre precios comparables")
    for g in grupos:
        if g["ahorro"] is None:
            st.info(f"{g['concentracion']} · {g['ml']} ml: solo hay 1 precio registrado; no hay con qué comparar.")
        else:
            st.success(f"{g['concentracion']} · {g['ml']} ml: diferencia de {mxn2(g['ahorro'])} entre {g['ofertas']} precios "
                       f"({mxn2(g['menor'])} a {mxn2(g['mayor'])}).")
    if len(grupos) > 1:
        st.warning("Hay presentaciones de distinto tamaño. No se calcula ahorro entre ellas; el precio por ml es solo referencia.")
    if n_sin_pres:
        st.warning(f"{n_sin_pres} precio(s) no tienen tamaño o concentración disponible; no se comparan ni se confirma ahorro con ellos.")

    st.write("")
    tabla = o.assign(
        ml_txt=o["ml"].map(lambda x: "No disponible" if pd.isna(x) else f"{int(x)} ml"),
        conc=o["concentracion"].fillna("No disponible"),
        fecha=o["fecha_precio"].fillna("Excel (sin fecha)"),
        orig=[x if x == "Importado" else f"{x} (original ${p:,.2f})" if x == "Corregido" else x
              for x, p in zip(o["origen_precio"], o["precio_importado"].fillna(0))])[
        ["plataforma", "vendedor", "tipo_vendedor", "conc", "ml_txt", "precio", "precio_ml", "orig", "fecha", "url"]]
    st.dataframe(tabla, hide_index=True, width="stretch", column_config={
        "plataforma": st.column_config.TextColumn("Tienda", width="medium"),
        "vendedor": st.column_config.TextColumn("Vendedor", width="medium"),
        "tipo_vendedor": st.column_config.TextColumn(
            "Información del vendedor", width="medium",
            help="Según la hoja «Vendedores autorizados» del Excel de origen, o «Registrado por ti». No está verificada de forma "
                 "independiente ni reciente."),
        "conc": st.column_config.TextColumn("Concentración", width="small"),
        "ml_txt": st.column_config.TextColumn("Tamaño", width="small"),
        "precio": st.column_config.NumberColumn("Precio de referencia (MXN)", format="$%.2f", width="medium"),
        "precio_ml": st.column_config.NumberColumn("Por ml", format="$%.2f", width="small", help="Solo si el tamaño es conocido."),
        "orig": st.column_config.TextColumn("Origen del precio", width="medium"),
        "fecha": st.column_config.TextColumn("Fecha", width="small", help="Fecha en que lo registraste o corregiste; los del Excel no traen fecha."),
        "url": st.column_config.LinkColumn("Enlace", display_text="Ver oferta")})

    if len(r.fichas_sin_precio):
        with st.expander(f"Fichas sin precio registrado ({len(r.fichas_sin_precio)})"):
            st.caption("Existen en el Excel pero sin precio; no se tratan como precios.")
            for x in r.fichas_sin_precio:
                st.markdown(f"- {x['plataforma']}: [ver ficha]({x['url']})")

    if len(o) > 1:
        fig = go.Figure(go.Bar(x=o["precio"], y=o["plataforma"] + " · " + o["vendedor"], orientation="h",
                               marker=dict(color=["#2DD4BF"] + ["#8B5CF6"] * (len(o) - 1), cornerradius=6)))
        fig.update_layout(paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", font=dict(color="#B7B5C9"),
                          height=60 + 40 * len(o), margin=dict(l=0, r=10, t=10, b=10),
                          yaxis=dict(autorange="reversed"), xaxis=dict(gridcolor="#34394F", tickprefix="$"))
        st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})

# ------------------------------------------------------------------ registrar / corregir (sin tocar Excel ni data/mock)
st.write("")
st.markdown(theme.card_title("Registrar o corregir precios"), unsafe_allow_html=True)
st.caption("Tus precios se guardan en data/user con su fecha. Los precios importados nunca se sobrescriben: una corrección solo cambia "
           "lo que se muestra y puedes quitarla para volver al original.")


def _aviso(msg):
    st.cache_data.clear()
    ui_personal.aviso(msg)
    st.rerun()


with st.expander("Registrar un precio nuevo", icon=":material/add_circle:"):
    with st.form(f"pn_{sel}", clear_on_submit=True):
        _dirs = [x for x in dd.directorio(offers) if not x["archivado"]]
        _pick = st.selectbox("Distribuidor de tu directorio (opcional)", [""] + [x["id"] for x in _dirs], key="pn_dist",
                             format_func=lambda i: "— Ninguno: escribo la tienda abajo —" if not i else dd.etiqueta(dd.por_id(_dirs, i)),
                             help="Asocia este precio a un distribuidor de «Mis distribuidores». Si dejas vacíos tienda y vendedor, se usan los suyos.")
        c1, c2, c3 = st.columns(3)
        tienda = c1.text_input("Tienda o fuente *")
        vend = c2.text_input("Vendedor (opcional)")
        ml = c3.number_input("Tamaño (ml) *", min_value=0, max_value=5000, value=0, step=10)
        d1, d2 = st.columns(2)
        precio = d1.number_input("Precio (MXN) *", min_value=0.0, step=10.0, format="%.2f")
        fecha = d2.date_input("Fecha del precio", value=date.today(), max_value=date.today())
        url = st.text_input("Enlace (opcional; solo se guarda, nunca se consulta)")
        notas = st.text_input("Notas (opcional)")
        if st.form_submit_button("Guardar precio", type="primary"):
            if _pick and not tienda.strip():                       # el distribuidor elegido aporta la tienda y el vendedor
                _x = dd.por_id(_dirs, _pick)
                tienda, vend = (_x["plataforma"] or _x["nombre"]), (vend.strip() or _x["nombre"])
            try:
                precios.registrar(sel, tienda, vend, ml or None, precio, fecha, url, notas, catalog)
            except precios.ErrorPrecio as e:
                st.error(str(e))
            else:
                _aviso("Precio guardado.")

imp = o[o["origen_precio"].isin(["Importado", "Corregido"])] if len(o) else o
if len(imp):
    with st.expander("Corregir un precio importado", icon=":material/edit:"):
        opc = list(imp.index)
        i = st.selectbox("Precio a corregir", opc, key=f"pc_i_{sel}", format_func=lambda j: (
            f"{imp.loc[j, 'plataforma']} · {imp.loc[j, 'vendedor']} · "
            f"{'sin tamaño' if pd.isna(imp.loc[j, 'ml']) else str(int(imp.loc[j, 'ml'])) + ' ml'} · {mxn2(imp.loc[j, 'precio'])}"))
        fila = imp.loc[i]
        base_p = float(fila["precio_importado"]) if pd.notna(fila["precio_importado"]) else float(fila["precio"])
        st.caption(f"Precio original importado: {mxn2(base_p)}. No se modifica.")
        with st.form(f"pc_{sel}"):
            e1, e2 = st.columns(2)
            nuevo_p = e1.number_input("Precio corregido (MXN)", min_value=0.0, value=float(fila["precio"]), step=10.0, format="%.2f")
            f_c = e2.date_input("Fecha de la corrección", value=date.today(), max_value=date.today())
            nt = st.text_input("Motivo o notas (opcional)")
            if st.form_submit_button("Guardar corrección", type="primary"):
                try:
                    precios.corregir_importada(sel, precios.clave_oferta(fila), nuevo_p, f_c, nt)
                except precios.ErrorPrecio as e:
                    st.error(str(e))
                else:
                    _aviso("Corrección guardada. El precio importado original se conserva.")

mios = [x for x in precios.cargar() if x["clave"] == sel]
if mios:
    with st.expander(f"Mis precios y correcciones de esta variante ({len(mios)})", icon=":material/list:"):
        for x in mios:
            titulo = (f"{x['plataforma']} · {x['ml']} ml" if x["tipo"] == "nuevo" else
                      f"Corrección de {x['objetivo']['plataforma']} · {x['objetivo']['vendedor']}")
            st.markdown(f"**{titulo}** — {mxn2(x['precio'])} · {x['fecha']}" + (f" · {x['notas']}" if x["notas"] else ""))
            f1, f2, f3 = st.columns([2, 2, 2])
            np_ = f1.number_input("Precio", min_value=0.0, value=float(x["precio"]), step=10.0, format="%.2f", key=f"ep_{x['id']}")
            nf = f2.date_input("Fecha", value=date.fromisoformat(x["fecha"]), max_value=date.today(), key=f"ef_{x['id']}")
            if f3.button("Actualizar", key=f"eg_{x['id']}"):
                try:
                    precios.editar(x["id"], np_, nf, x["notas"])
                except precios.ErrorPrecio as e:
                    st.error(str(e))
                else:
                    _aviso("Precio actualizado.")
            ok = st.checkbox("Confirmo quitarlo (se hace un respaldo antes).", key=f"ec_{x['id']}")
            if st.button("Quitar", key=f"ed_{x['id']}", disabled=not ok):
                ruta = precios.eliminar(x["id"], True)
                _aviso("Quitado. Respaldo en " + ruta + ".")
