"""Asistente de investigación: chat compacto y contextual dentro de la ficha de cada perfume."""
from __future__ import annotations

import streamlit as st

from . import chat, ia, theme, ui_ia, ui_personal as ui
from .ui_ia import esc

ss = st.session_state


def _fuentes(items: list[dict]) -> None:
    for f in items or []:
        u = f.get("url", "")
        if u.startswith(("http://", "https://")):
            t = (f.get("titulo") or u).replace("[", "(").replace("]", ")")[:90]
            fecha = f" · consultada el {esc(f.get('consultado'))}" if f.get("consultado") else ""
            st.markdown(f"<span class='sp-line'>Fuente:</span> [{t}]({u}){fecha}", unsafe_allow_html=True)


def _burbuja(m: dict, transitorio: bool) -> None:
    if m["rol"] == "propuesta":
        return
    with st.chat_message("user" if m["rol"] == "usuario" else "assistant"):
        st.markdown(ui_ia.markdown_seguro(m["texto"]))
        if m["rol"] == "usuario":
            if m.get("urls"):
                st.caption("Enlaces tuyos tratados como pistas, no como fuentes verificadas: " + ", ".join(m["urls"]))
            return
        fecha = (m.get("fecha") or "")[:16].replace("T", " ")
        if m.get("origen") == "simulado":
            st.markdown(f"{theme.badge('mock')} <span class='sp-line'>Respuesta de ejemplo: no se consultó la IA y no se guarda.</span>",
                        unsafe_allow_html=True)
            return
        costo = f" · costo estimado US${m['costo_usd']:.4f}" if m.get("costo_usd") is not None else ""
        etiqueta = "Nueva consulta de pago" if transitorio else "Guardada localmente (sin costo al verla)"
        st.markdown(f"<span class='sp-line'>{etiqueta} · {esc(m.get('modelo'))} · {esc(fecha)}{costo}"
                    f"{' · con búsqueda web' if m.get('web') else ' · sin búsqueda web'}</span>", unsafe_allow_html=True)
        for c in m.get("candidatas") or []:
            partes = [x for x in (c.get("nombre"), c.get("marca"), c.get("concentracion"), c.get("edicion")) if x]
            st.markdown(f"<span class='sp-line'>Posible identidad alternativa (no aplicada):</span> <b>{esc(' · '.join(partes))}</b>"
                        + (f" — {esc(c['motivo'])}" if c.get("motivo") else ""), unsafe_allow_html=True)
        for a in m.get("advertencias") or []:
            st.markdown(f"<span class='sp-line'>⚠ {esc(a)}</span>", unsafe_allow_html=True)
        _fuentes(m.get("fuentes"))


def panel_asistente(clave: str, existentes: dict, key: str, catalog=None) -> None:
    st.caption("Conversa sobre este perfume. Cada mensaje que envías es una consulta de pago a la IA (con límites locales); "
               "lo que tú afirmas o enlazas se trata como una pista, no como un hecho verificado. No cambia la identidad "
               "del perfume ni tus registros: para eso usa «Corregir identidad».")
    real = ui_ia.aviso_modo()
    cfg = ia.cargar_config()
    ctx = chat.contexto_investigacion(clave)
    prev = ctx["investigacion_previa"]
    st.caption("Contexto: " + (f"investigación guardada del {prev['fecha'][:10]} (reutilizada sin costo)." if prev
                               else "no hay investigación guardada de esta variante."))
    msgs = chat.cargar(clave)
    demo = ss.get(f"{key}_demo", [])
    with st.container(height=340 if (msgs or demo) else "content", border=bool(msgs or demo)):
        for m in msgs:
            _burbuja(m, transitorio=ss.get(f"{key}_nuevos", set()).__contains__(m["id"]))
        for m in demo:
            _burbuja(m, True)
        if not msgs and not demo:
            st.caption("Aún no hay mensajes. Prueba: «¿Existe una edición 2026 en EDP distinta de la EDT?»")

    with st.form(f"{key}_form", clear_on_submit=True, border=False):
        txt = st.text_area("Tu mensaje", key=f"{key}_txt", height=90, max_chars=chat.MAX_TEXTO,
                           placeholder="Pregunta, cuestiona un dato, agrega contexto o pega un enlace público…")
        web = st.checkbox(f"Usar búsqueda web en este mensaje (hasta {cfg.max_busquedas} búsquedas; costo adicional)",
                          key=f"{key}_web", disabled=not real)
        enviar = st.form_submit_button("Enviar (consulta de pago)" if real else "Enviar (simulado)", type="primary")
    if enviar and txt.strip():
        try:
            with st.spinner("Consultando a la IA…"):
                r = chat.enviar(clave, txt, web)
        except ia.ErrorIA as e:
            st.error(e.mensaje)
        else:
            if r["guardado"]:
                ss.setdefault(f"{key}_nuevos", set()).update({r["usuario"]["id"], r["asistente"]["id"]})
            else:
                ss[f"{key}_demo"] = (demo + [r["usuario"], r["asistente"]])[-6:]
            st.rerun()

    c1, c2 = st.columns(2)
    prop = c1.button("Generar propuesta de metadatos", key=f"{key}_prop", icon=":material/auto_awesome:", width="stretch",
                     disabled=not (msgs or not real),
                     help="Nueva consulta que convierte la conversación en datos estructurados. Si la conversación no cambió, "
                          "se reutiliza la última propuesta sin costo.")
    if prop:
        ui_ia.ejecutar(f"{key}_p_res", lambda: chat.proponer(clave, bool(ss.get(f"{key}_web"))))
    ultima = chat.ultima_propuesta(clave)
    if ultima and not ss.get(f"{key}_p_res") and c2.button("Ver última propuesta guardada", key=f"{key}_ver", width="stretch"):
        ss[f"{key}_p_res"] = chat.a_resultado(ultima)
    if msgs or demo:
        with st.popover("Reiniciar conversación", icon=":material/restart_alt:"):
            st.write("Se borra solo esta conversación (no tus investigaciones, datos ni registros personales).")
            if st.button("Sí, reiniciar", key=f"{key}_rst", type="primary"):
                chat.reiniciar(clave, True)
                for s in (f"{key}_demo", f"{key}_nuevos", f"{key}_p_res"):
                    ss.pop(s, None)
                st.rerun()
    res = ss.get(f"{key}_p_res")
    if res is not None:
        st.markdown("<div class='sp-lbl'>Propuesta generada desde la conversación</div>", unsafe_allow_html=True)
        ui_ia.vista_previa(clave, res, existentes, f"{key}_p", catalog)
