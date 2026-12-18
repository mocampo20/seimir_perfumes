import streamlit as st

from scentpilot import adn, data, finanzas, ia, personal, theme, ui_ia, ui_personal as ui, usuario
from scentpilot.state import get_all

offers, catalog, _ = get_all()
d = personal.cargar()
ss = st.session_state
ORDEN = {p: i for i, p in enumerate(personal.PRIORIDADES)}

@st.dialog("Editar deseo")
def dlg_editar(r, x):
    ui._cabecera(r)
    with st.form(f"we_{x['clave']}", border=False):
        pri = st.selectbox("Prioridad", personal.PRIORIDADES, index=personal.PRIORIDADES.index(x["prioridad"]))
        obj_n = st.number_input("Precio objetivo (MXN)", min_value=0.0, value=x["precio_objetivo"], step=50.0, format="%.2f")
        nt = st.text_input("Notas", x["notas"])
        if st.form_submit_button("Guardar", type="primary"):
            personal.editar_deseo(x["clave"], pri, obj_n, nt)
            ui.aviso("Deseo actualizado.")
            st.rerun()
    ui._cancelar(f"we_{x['clave']}")


theme.header("Lista de deseos", "Perfumes que quieres comprar, con prioridad y precio objetivo.")
ui.mostrar_aviso()
deseos = sorted(d["deseos"], key=lambda x: (ORDEN.get(x["prioridad"], 9), x["agregado"]))
con_obj = [x["precio_objetivo"] for x in deseos if x["precio_objetivo"]]
sin_obj = len(deseos) - len(con_obj)

k = st.columns(3)
k[0].markdown(theme.kpi("corazon", "Perfumes pendientes", str(len(deseos))), unsafe_allow_html=True)
k[1].markdown(theme.kpi("cartera", "Suma de precios objetivo", ui.mxn(sum(con_obj)).replace(" MXN", ""), "MXN"), unsafe_allow_html=True)
k[2].markdown(theme.kpi("tendencia", "Sin precio objetivo", str(sin_obj)), unsafe_allow_html=True)
if deseos and sin_obj:
    st.caption(f"La suma solo incluye los {len(con_obj)} perfume(s) con precio objetivo; faltan {sin_obj} por definir.")

if deseos:
    fin = finanzas.resumen_deseos(d, catalog, offers)
    with st.container(border=True):
        st.markdown(theme.card_title("Resumen financiero (precios de referencia)"), unsafe_allow_html=True)
        m = st.columns(4)
        m[0].metric("Costo estimado de referencia", ui.mxn(fin["estimado"]) if fin["con_referencia"] else "No disponible")
        m[1].metric("Con / sin precio de referencia", f"{fin['con_referencia']} / {fin['sin_referencia']}")
        m[2].metric("Precios objetivo definidos", ui.mxn(fin["objetivos"]) if fin["con_objetivo"] else "No definidos")
        m[3].metric("Sin precio objetivo", fin["sin_objetivo"])
        txt = (f"Ahorro potencial: {ui.mxn(fin['ahorro'])} en {fin['ahorro_n']} perfume(s) con ofertas de la misma "
               "concentración y tamaño." if fin["ahorro_n"] else "Sin ahorro confirmable: no hay ofertas comparables "
               "(misma concentración y tamaño) para tus deseos.")
        st.caption(("El estimado es INCOMPLETO: solo suma los perfumes con precio de referencia; los demás no se cuentan como $0. "
                    if fin["sin_referencia"] else "") + txt +
                   " Son precios de referencia importados, no ofertas verificadas en vivo.")
st.write("")

if deseos:
    with st.expander("Analizar mi lista de deseos con IA", icon=":material/auto_awesome:"):
        ui_ia.aviso_modo()
        fin_d = finanzas.resumen_deseos(d, catalog, offers)
        payload = {"deseos": [{**ui_ia.ficha_ia(ui.fila_catalogo(catalog, x["clave"])),
                               "prioridad": x["prioridad"], "precio_objetivo_mxn": x["precio_objetivo"],
                               "ya_lo_tengo": personal.estado(d, x["clave"])["botellas"] > 0} for x in deseos[:40]],
                   "coleccion": adn.resumen_coleccion(d, catalog), "totales_calculados": fin_d}
        if len(deseos) > 40:
            st.caption("Se analizan las 40 primeras por prioridad.")
        nombre_de = lambda k: ui.fila_catalogo(catalog, k)["perfume"]            # noqa: E731
        if st.button("Analizar mi lista de deseos", type="primary", key="dw_go", icon=":material/auto_awesome:"):
            ui_ia.ejecutar("dw_res", lambda: ia.analizar_deseos(payload))
        res = ui_ia.guardado("dw_res", "deseos", ia.huella(payload))
        if res:
            ui_ia.render_deseos(res, nombre_de)
            if res.origen != "simulado" and st.button("Actualizar análisis", key="dw_re", icon=":material/refresh:"):
                ui_ia.ejecutar("dw_res", lambda: ia.analizar_deseos(payload, forzar=True))
                st.rerun()
    st.write("")

if d.get("importacion_inicial"):
    st.caption(f"Lista inicial importada el {ui.fecha_txt(d['importacion_inicial']['fecha'])} "
               f"({d['importacion_inicial']['agregados']} perfumes).")
else:
    ui.panel_importar(catalog, d, "wi")

with st.container(border=True):
    st.markdown(theme.card_title("Agregar a mi lista de deseos"), unsafe_allow_html=True)
    sel = ui.elegir_perfume(catalog, "deseo")
    with st.form("nuevo_deseo", clear_on_submit=True, border=False):
        a, b = st.columns(2)
        pri = a.selectbox("Prioridad", personal.PRIORIDADES, index=1)
        obj = b.number_input("Precio objetivo (MXN, opcional)", min_value=0.0, value=None, step=50.0, format="%.2f")
        nt = st.text_input("Notas (opcional)")
        st.caption("Puedes agregar un perfume que ya tienes si quieres otra botella.")
        if st.form_submit_button("Agregar a mi lista de deseos", type="primary", icon=":material/bookmark_add:"):
            if not sel["clave"]:
                st.error("Elige o registra un perfume.")
            elif personal.agregar_deseo(sel["clave"], pri, obj, nt):
                if err := sel["fin"]():
                    st.error(err)
                    st.stop()
                ui.aviso("Agregado a tu lista de deseos.")
                st.rerun()
            else:
                st.warning("Ese perfume ya está en tu lista de deseos.")

if not deseos:
    theme.vacio("Tu lista de deseos está vacía", "Agrega perfumes aquí o márcalos con «Lo quiero» en el catálogo.")
    st.page_link("views/catalogo.py", label="Explorar el catálogo", icon=":material/menu_book:")
    st.stop()

pub = st.selectbox("Público y tendencia", usuario.PUBLICOS, key="dw_pub", help=usuario.AYUDA_PUBLICO)
if pub != "Cualquiera":
    _pub = dict(zip(catalog["clave"], catalog["publico"]))
    _ten = dict(zip(catalog["clave"], catalog["tendencia_olfativa"]))
    sin_clas = sum(1 for x in deseos if not _pub.get(x["clave"]))
    deseos = [x for x in deseos if usuario.coincide_publico(_pub.get(x["clave"]), _ten.get(x["clave"]), pub)]
    st.caption(f"{len(deseos)} deseo(s) que cumplen «{pub}»." + (f" {sin_clas} sin clasificar de público quedan fuera: puedes clasificarlos en «Editar información» de su ficha." if sin_clas else ""))
    if not deseos:
        theme.vacio("Sin deseos con ese público", "Prueba con otro público o con «Cualquiera».")
        st.stop()
for i in range(0, len(deseos), 4):
    for col, x in zip(st.columns(4), deseos[i:i + 4]):
        kk = x["clave"]
        r = ui.fila_catalogo(catalog, kk)
        ref = (f"Desde <b>{ui.mxn(r['precio_min'])}</b> (referencia importada)" if r["precio_min"] == r["precio_min"]
               else "Sin precio de referencia")
        obj = f"<b>{ui.mxn(x['precio_objetivo'])}</b>" if x["precio_objetivo"] else "<span class='sp-na'>No definido</span>"
        tengo = personal.estado(d, kk)["botellas"]
        cuerpo = (f"<div style='margin-top:6px'><span class='sp-pri {x['prioridad']}'>Prioridad {x['prioridad']}</span>"
                  + (" <span class='sp-st own'>Ya lo tienes</span>" if tengo else "") + "</div>"
                  f"<div class='sp-line' style='min-height:64px;margin-top:6px'>Objetivo: {obj}<br>{ref}"
                  + (f"<br><i>{theme.dato(x['notas'][:70])}</i>" if x["notas"] else "") + "</div>")
        with col:
            st.markdown(theme.tarjeta(r, usuario.imagen_uri(r["imagen"]), cuerpo), unsafe_allow_html=True)
            st.button("Ver perfume", key=f"dv_{kk}", type="primary", width="stretch", on_click=ui.ir_detalle, args=(kk,))
            if st.button("Precios de referencia", key=f"dcmp_{kk}", icon=":material/sell:", width="stretch"):
                ss["prec_sel"] = kk
                st.switch_page("views/precios.py")
            if st.button("Registrar compra", key=f"wc_{kk}", icon=":material/shopping_bag:", width="stretch"):
                ui.dlg_compra(r, f"wc_{kk}",
                              nota="Al registrarla, el perfume sale de tu lista de deseos y entra a tu colección.")
            if st.button("Editar", key=f"we_{kk}", icon=":material/edit:", width="stretch"):
                dlg_editar(r, x)
            st.button("Quitar de la lista", key=f"dq_{kk}", icon=":material/delete:", width="stretch",
                      on_click=ui.tras, args=(personal.quitar_deseo, "Quitado de tu lista de deseos.", kk))
            st.write("")
