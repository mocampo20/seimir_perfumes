from datetime import date

import pandas as pd
import streamlit as st

from scentpilot import distribuidores as dd, personal, theme, ui_personal as ui
from scentpilot.state import get_all
from scentpilot.usuario import norm

offers, catalog, _ = get_all()
d = personal.cargar()
ss = st.session_state
dirs = dd.directorio(offers)
est = dd.estadisticas(dirs, d, offers)
CLS = {"De confianza": "ok", "No recomendado": "no", "Por evaluar": "ev"}
nombre_perfume = dict(zip(catalog["clave"], catalog["perfume"] + " — " + catalog["marca"]))

theme.header("Mis distribuidores", "Tu directorio personal de tiendas y vendedores: tú decides en quién confías.")
ui.mostrar_aviso()
st.caption("Todo es local. Los registros importados del Excel no están verificados ni implican que sean de confianza o distribuidores autorizados; "
           "la confianza y la calificación las defines tú. Los enlaces solo se guardan y se abren cuando tú los pulsas.")


def _ok(msg):
    ui.aviso(msg)
    st.rerun()


@st.dialog("Nuevo distribuidor")
def dlg_nuevo():
    with st.form("dd_nuevo", border=False):
        n = st.text_input("Nombre *", max_chars=80)
        a, b = st.columns(2)
        plat = a.text_input("Plataforma o ubicación (opcional)", max_chars=80, placeholder="Ej. Mercado Libre, Centro CDMX")
        tipo = b.selectbox("Tipo", dd.TIPOS, index=len(dd.TIPOS) - 1)
        if st.form_submit_button("Agregar distribuidor", type="primary"):
            try:
                dd.crear(n, plat, tipo, offers)
            except dd.ErrorDistribuidor as e:
                st.error(str(e))
            else:
                _ok("Distribuidor agregado como «Por evaluar».")


@st.dialog("Distribuidor", width="large")
def dlg_detalle(did: str):
    x = dd.por_id(dirs, did)
    s = est[did]
    st.markdown(f"### {x['nombre']}")
    st.caption(f"{x['origen']} · {x['plataforma'] or 'Sin plataforma'} · {x['tipo']}")
    if x["origen"] == "Importado":
        st.info(dd.ROTULO_IMPORTADO)
        if x["clasif_origen"]:
            st.caption("Clasificación de origen (tal como viene del libro, no es una certificación): " + "; ".join(x["clasif_origen"]))
        if x["fuentes"]:
            st.caption("Fuente: " + "; ".join(x["fuentes"]))
    t1, t2, t3, t4 = st.tabs(["Mi evaluación", "Experiencias", "Compras y gasto", "Perfumes y precios"])
    with t1:
        with st.form(f"dd_ev_{did}", border=False):
            a, b = st.columns(2)
            conf = a.selectbox("Confianza (tuya)", dd.CONFIANZAS, index=dd.CONFIANZAS.index(x["confianza"]))
            cal = b.select_slider("Calificación (opcional)", ["Sin calificar", 1, 2, 3, 4, 5], value=x["calificacion"] or "Sin calificar")
            fav = st.checkbox("Favorito", value=x["favorito"])
            notas = st.text_area("Notas personales", value=x["notas"], max_chars=1000, height=90)
            c1, c2 = st.columns(2)
            web = c1.text_input("Sitio web", value=x["sitio_web"], placeholder="https://…", help="Solo se guarda; la app nunca lo abre ni lo consulta.")
            redes = c2.text_input("Redes sociales", value=x["redes"], max_chars=200, placeholder="@usuario, perfil…")
            contacto = st.text_input("Contacto (teléfono, correo…)", value=x["contacto"], max_chars=200)
            if st.form_submit_button("Guardar evaluación", type="primary"):
                try:
                    dd.actualizar(did, confianza=conf, calificacion=None if cal == "Sin calificar" else cal, favorito=fav, notas=notas,
                                  sitio_web=web, redes=redes, contacto=contacto)
                except dd.ErrorDistribuidor as e:
                    st.error(str(e))
                else:
                    _ok("Evaluación guardada.")
        if x["sitio_web"].lower().startswith(("http://", "https://")):
            st.link_button("Abrir sitio web (se abrirá en una pestaña nueva)", x["sitio_web"], icon=":material/open_in_new:")
        if x["origen"] == "Propio":
            with st.expander("Cambiar nombre, plataforma o tipo"):
                with st.form(f"dd_id_{did}", border=False):
                    n = st.text_input("Nombre", value=x["nombre"], max_chars=80)
                    p = st.text_input("Plataforma o ubicación", value=x["plataforma"], max_chars=80)
                    tp = st.selectbox("Tipo", dd.TIPOS, index=dd.TIPOS.index(x["tipo"]) if x["tipo"] in dd.TIPOS else len(dd.TIPOS) - 1)
                    st.caption("Tus compras y precios anteriores siguen asociados: el nombre anterior se conserva.")
                    if st.form_submit_button("Guardar cambios"):
                        try:
                            dd.renombrar(did, n, p, tp, offers)
                        except dd.ErrorDistribuidor as e:
                            st.error(str(e))
                        else:
                            _ok("Distribuidor actualizado.")
        st.divider()
        if x["archivado"]:
            st.button("Restaurar distribuidor", icon=":material/unarchive:", key=f"dd_rs_{did}", on_click=ui.tras, args=(dd.actualizar, "Distribuidor restaurado.", did),
                      kwargs={"archivado": False})
        else:
            st.caption("Archivar lo oculta del directorio y de los selectores, pero conserva todo tu historial de compras y precios.")
            st.button("Archivar distribuidor", icon=":material/archive:", key=f"dd_ar_{did}", on_click=ui.tras, args=(dd.actualizar, "Distribuidor archivado.", did),
                      kwargs={"archivado": True})
    with t2:
        for e in sorted(x["experiencias"], key=lambda e: e["fecha"], reverse=True):
            c1, c2 = st.columns([8, 1], vertical_alignment="center")
            c1.markdown(f"**{ui.fecha_txt(e['fecha'])}** — {e['texto']}")
            c2.button("", icon=":material/delete:", key=f"dd_xe_{did}_{e['id']}", help="Quitar esta experiencia", on_click=dd.quitar_experiencia, args=(did, e["id"]))
        if not x["experiencias"]:
            st.caption("Aún no registras experiencias con este distribuidor.")
        with st.form(f"dd_ex_{did}", clear_on_submit=True, border=False):
            f = st.date_input("Fecha", value=date.today(), max_value=date.today(), format="DD/MM/YYYY")
            t = st.text_area("Experiencia de compra", max_chars=600, height=80, placeholder="Ej. Llegó rápido y el empaque estaba sellado.")
            if st.form_submit_button("Agregar experiencia"):
                try:
                    dd.agregar_experiencia(did, f, t)
                except dd.ErrorDistribuidor as e:
                    st.error(str(e))
                else:
                    _ok("Experiencia registrada.")
    with t3:
        m = st.columns(3)
        m[0].metric("Compras registradas", s["compras"])
        m[1].metric("Gasto real registrado", ui.mxn(s["gasto"]))
        m[2].metric("Última compra", ui.fecha_txt(s["ultima_compra"]) if s["ultima_compra"] else "—")
        filas = [c for c in d["compras"] if c["id"] in s["compras_ids"]]
        if filas:
            st.dataframe(pd.DataFrame([{"Fecha": ui.fecha_txt(c["fecha"]), "Perfume": nombre_perfume.get(c["clave"], c["clave"]), "ml": c["ml"],
                                        "Cantidad": c["cantidad"], "Total pagado": c["total"]} for c in sorted(filas, key=lambda c: c["fecha"], reverse=True)]),
                         hide_index=True, width="stretch", column_config={"Total pagado": st.column_config.NumberColumn(format="$%.2f MXN")})
        else:
            st.caption("No hay compras registradas con este distribuidor.")
        st.caption("El gasto suma solo las compras que registraste (asociadas por distribuidor o por nombre de tienda).")
    with t4:
        ofs = [(p, v, c, o) for p, v, c, o in zip(offers["plataforma"], offers["vendedor"], offers["clave"], range(len(offers)))
               if dd.asociar_precio(dirs, p, v) == did]
        if not ofs:
            st.caption("No hay precios de referencia asociados a este distribuidor.")
        else:
            o = offers.iloc[[i for *_, i in ofs]]
            st.dataframe(pd.DataFrame({"Perfume": [nombre_perfume.get(k, k) for k in o["clave"]], "ml": o["ml"], "Precio": o["precio"],
                                       "Origen": o["origen_precio"], "Fecha": o["fecha_precio"]}), hide_index=True, width="stretch",
                         column_config={"Precio": st.column_config.NumberColumn(format="$%.2f MXN")})
            st.caption("Precios de referencia históricos o registrados manualmente: no son ofertas verificadas en vivo. "
                       f"{s['ofertas']} precio(s), {len(s['claves'])} perfume(s).")


# ------------------------------------------------------------------ filtros
k = st.columns(5)
vis = [x for x in dirs if not x["archivado"]]
k[0].markdown(theme.kpi("cartera", "Distribuidores", str(len(vis))), unsafe_allow_html=True)
k[1].markdown(theme.kpi("estrella", "Favoritos", str(sum(x["favorito"] for x in vis))), unsafe_allow_html=True)
k[2].markdown(theme.kpi("frasco", "De confianza", str(sum(x["confianza"] == "De confianza" for x in vis))), unsafe_allow_html=True)
k[3].markdown(theme.kpi("tendencia", "Con compras", str(sum(1 for x in vis if est[x["id"]]["compras"]))), unsafe_allow_html=True)
k[4].markdown(theme.kpi("cartera", "Gasto registrado", ui.mxn(sum(est[x["id"]]["gasto"] for x in dirs)).replace(" MXN", ""), "MXN"), unsafe_allow_html=True)
st.write("")
f1, f2, f3, f4 = st.columns([3, 2, 2, 2], vertical_alignment="bottom")
q = f1.text_input("Buscar", placeholder="Buscar distribuidor o plataforma…", label_visibility="collapsed", key="dd_q")
plat = f2.selectbox("Plataforma", ["Todas"] + sorted({x["plataforma"] for x in dirs if x["plataforma"]}), key="dd_pl")
conf = f3.selectbox("Confianza", ["Todas"] + dd.CONFIANZAS, key="dd_cf")
orden = f4.selectbox("Ordenar por", ["Nombre (A-Z)", "Mayor calificación", "Mayor gasto", "Más compras"], key="dd_or")
g1, g2, g3, g4 = st.columns([2, 2, 2, 2], vertical_alignment="center")
solo_fav = g1.checkbox("Solo favoritos", key="dd_fv")
con_compras = g2.checkbox("Solo con compras", key="dd_cc")
arch = g3.checkbox("Mostrar archivados", key="dd_ar")
if g4.button("Nuevo distribuidor", icon=":material/add_circle:", type="primary", width="stretch"):
    dlg_nuevo()

v = [x for x in dirs if (arch or not x["archivado"])
     and (not q or norm(q) in norm(x["nombre"]) or norm(q) in norm(x["plataforma"]))
     and (plat == "Todas" or x["plataforma"] == plat) and (conf == "Todas" or x["confianza"] == conf)
     and (not solo_fav or x["favorito"]) and (not con_compras or est[x["id"]]["compras"])]
clave_orden = {"Nombre (A-Z)": lambda x: norm(x["nombre"]), "Mayor calificación": lambda x: (-(x["calificacion"] or 0), norm(x["nombre"])),
               "Mayor gasto": lambda x: (-est[x["id"]]["gasto"], norm(x["nombre"])), "Más compras": lambda x: (-est[x["id"]]["compras"], norm(x["nombre"]))}[orden]
v.sort(key=clave_orden)
st.markdown(f"**{len(v)}** distribuidor(es)")
if not v:
    theme.vacio("Sin resultados", "Prueba con otros filtros o agrega un distribuidor.")

# ------------------------------------------------------------------ tarjetas compactas
for i in range(0, len(v), 3):
    for col, x in zip(st.columns(3), v[i:i + 3]):
        s = est[x["id"]]
        with col, st.container(border=True):
            estrella = "★ " if x["favorito"] else ""
            st.markdown(f"**{estrella}{x['nombre']}**" + (" · _archivado_" if x["archivado"] else ""))
            st.markdown(f"<span class='sp-conf {CLS[x['confianza']]}'>{x['confianza']}</span>"
                        + (theme.estrellas(x["calificacion"]) if x["calificacion"] else "<span class='sp-line'>Sin calificar</span>"), unsafe_allow_html=True)
            st.caption(f"{x['origen']} · {x['plataforma'] or 'Sin plataforma'}")
            st.markdown(f"<div class='sp-line'>{s['ofertas']} precio(s) de referencia · {len(s['claves'])} perfume(s)</div>"
                        f"<div class='sp-line'>{s['compras']} compra(s) · gasto real <b>{ui.mxn(s['gasto'])}</b></div>", unsafe_allow_html=True)
            b1, b2 = st.columns(2)
            b1.button("Quitar favorito" if x["favorito"] else "Favorito", key=f"dd_fv_{x['id']}", icon=":material/star:", width="stretch",
                      on_click=ui.tras, args=(dd.actualizar, "Favorito actualizado.", x["id"]), kwargs={"favorito": not x["favorito"]})
            if b2.button("Ver / editar", key=f"dd_ver_{x['id']}", width="stretch"):
                dlg_detalle(x["id"])
