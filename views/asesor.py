import streamlit as st

from scentpilot import asesor, finanzas, herramientas as H, ia, personal, theme, ui_ia, usuario
from scentpilot import ui_personal as ui
from scentpilot.state import get_all

offers, catalog, _ = get_all()
ss = st.session_state
theme.header("Recomendador IA", "Tu asesor personal de fragancias, con tus datos y solo en modo lectura.")
ui.mostrar_aviso()
real = ui_ia.aviso_modo()
st.caption("El asesor consulta herramientas locales de solo lectura y solo recibe los datos relevantes para cada pregunta. "
           "No modifica tu catálogo, colección, deseos, compras ni presupuestos: cualquier cambio lo haces tú desde la aplicación. "
           "No busca precios ni tiendas en la web: los precios son los de referencia locales. "
           + ("Cada pregunta es una consulta de pago (con límites y costo estimado)." if real else ""))


def contexto() -> H.Contexto:
    return H.Contexto(catalog, offers, personal.cargar(), finanzas.cargar_presupuestos(),
                      usuario._read(usuario.USER / "investigaciones.json", {}))


def ir(k: str) -> None:
    ss["perfume_sel"] = k
    st.switch_page("views/catalogo.py")


def tarjetas(ments: list[str], ctx: H.Contexto, mid: str) -> None:
    """Tarjetas compactas (imagen del catálogo, casa, concentración y estado personal) de los perfumes que la respuesta menciona."""
    cols = st.columns(min(len(ments), 3))
    for i, k in enumerate(ments):
        r = ui.fila_catalogo(ctx.catalog, k)
        est = personal.estado(ctx.d, k)
        with cols[i % len(cols)]:
            st.markdown(theme.tarjeta(r, usuario.imagen_uri(r["imagen"]), f"<div class='est'>{theme.estado_chips(est)}</div>"), unsafe_allow_html=True)
            st.button("Ver ficha", key=f"v_{mid}_{i}", icon=":material/open_in_new:", width="stretch", on_click=ir, args=(k,))


def burbuja(m: dict, nuevo: bool, ctx: H.Contexto) -> None:
    with st.chat_message("user" if m["rol"] == "usuario" else "assistant"):
        st.markdown(ui_ia.markdown_seguro(asesor.presentar(m["texto"])))                # nunca JSON crudo: se presenta en prosa
        if m["rol"] == "usuario":
            return
        fecha = (m.get("fecha") or "")[:16].replace("T", " ")
        if m.get("origen") == "simulado":
            st.markdown(f"{theme.badge('mock')} &nbsp;<span class='sp-line'>Respuesta de ejemplo: no se consultó la IA ni se usaron tus datos; no se guarda.</span>",
                        unsafe_allow_html=True)
            return
        ments = asesor.mencionados(m["texto"], m.get("claves", []), ctx)
        if ments:
            tarjetas(ments, ctx, m["id"])
        parciales = [h for h in m.get("herramientas", []) if h.get("parcial")]
        if parciales:
            st.caption("Ojo: en esta consulta solo se revisó una parte de tus datos (" + ", ".join(h["parcial"] for h in parciales)
                       + "), así que la respuesta puede no cubrir todo.")
        costo = f" · costo estimado US${m['costo_usd']:.4f}" if m.get("costo_usd") is not None else ""
        datos = asesor.resumen_datos(m.get("herramientas", []))
        with st.expander("Detalles de esta respuesta", icon=":material/fact_check:"):
            st.markdown(f"{theme.badge('ia') if nuevo else theme.badge('cache')} &nbsp;<span class='sp-line'>"
                        f"{'Nueva consulta de pago' if nuevo else 'Guardada localmente (sin costo al verla)'} · {ui_ia.esc(m.get('modelo'))} · {ui_ia.esc(fecha)}"
                        f"{costo} · {m.get('llamadas', 0)} solicitud(es) al modelo</span>", unsafe_allow_html=True)
            if datos:
                st.markdown("Datos consultados (solo lectura): " + ", ".join(datos) + ".")
                for h in m["herramientas"]:
                    if h.get("error"):
                        st.caption(f"Consulta rechazada por validación: {h['nombre']}")
            else:
                st.caption("No consultó datos personales; la respuesta es general.")
            st.caption("Las cifras vienen de cálculos en Python; la IA las interpreta. Los precios son referencias locales, no ofertas verificadas.")


# ------------------------------------------------------------------ conversaciones
estado = asesor.cargar()
convs = estado["conversaciones"]
cid = ss.get("asesor_cid") or estado["activa"]
if cid not in [c["id"] for c in convs]:
    cid = None
c1, c2, c3 = st.columns([4, 2, 2], vertical_alignment="bottom")
if convs:
    ids = [c["id"] for c in reversed(convs)]
    cid = c1.selectbox("Conversación", ids, index=ids.index(cid) if cid in ids else 0, label_visibility="collapsed",
                       format_func=lambda i: next(c["titulo"] for c in convs if c["id"] == i) or "Conversación")
    if cid != estado["activa"]:
        asesor.activar(cid)
if c2.button("Nueva conversación", icon=":material/add:", width="stretch"):
    ss["asesor_cid"] = asesor.nueva_conversacion()
    ss.pop("asesor_demo", None)
    st.rerun()
conv = asesor.conversacion(cid)
if conv and conv["mensajes"]:
    with c3.popover("Reiniciar", icon=":material/restart_alt:", width="stretch"):
        st.write("Se vacía esta conversación (no tus datos, investigaciones ni otras conversaciones).")
        if st.button("Sí, reiniciar", key="asesor_rst", type="primary"):
            asesor.reiniciar(cid, True)
            ss.pop("asesor_nuevos", None)
            st.rerun()
ss["asesor_cid"] = cid

ctx = contexto()
msgs = (conv or {}).get("mensajes", [])
demo = ss.get("asesor_demo", [])
nuevos = ss.get("asesor_nuevos", set())
pregunta = None
if not msgs and not demo:
    st.markdown("<div class='sp-lbl'>Preguntas para empezar</div>", unsafe_allow_html=True)
    cols = st.columns(2)
    for i, q in enumerate(asesor.PREGUNTAS):
        if cols[i % 2].button(q, key=f"sq_{i}", width="stretch"):
            pregunta = q
for m in msgs:
    burbuja(m, m["id"] in nuevos, ctx)
for m in demo:
    burbuja(m, True, ctx)

pregunta = st.chat_input("Pregunta sobre tu colección, tus deseos, tus gastos o nuevos perfiles…", max_chars=asesor.MAX_TEXTO) or pregunta
if pregunta:
    if not cid:
        cid = ss["asesor_cid"] = asesor.nueva_conversacion()
    try:
        with st.spinner("Consultando a tu asesor…"):
            r = asesor.responder(cid, pregunta, ctx)
    except ia.ErrorIA as e:
        st.error(e.mensaje)
    else:
        if r["guardado"]:
            ss["asesor_nuevos"] = nuevos | {r["usuario"]["id"], r["asistente"]["id"]}
        else:
            ss["asesor_demo"] = (demo + [r["usuario"], r["asistente"]])[-6:]
        st.rerun()
