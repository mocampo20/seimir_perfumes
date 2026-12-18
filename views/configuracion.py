import streamlit as st

from scentpilot import __version__, graficos, ia, theme

theme.header("Configuración", "Modo de IA, modelo, uso y límites locales.")
st.caption(f"ScentPilot AI v{__version__}")
cfg = ia.cargar_config()
u = ia.resumen_uso()
ss = st.session_state

with graficos.seccion("Estado de la IA"):
    k = st.columns(4)
    k[0].metric("Modo", cfg.modo)
    k[1].metric("Clave de API", "Configurada" if ia.clave_configurada() else "No configurada")
    k[2].metric("Modelo", cfg.modelo)
    k[3].metric("Último análisis", (ia.ultimo_analisis() or "Ninguno")[:10])
    if not cfg.real:
        st.info("Modo FULL_MOCK: no se contacta ningún servicio ni se gasta nada; la IA devuelve textos de ejemplo rotulados como "
                "SIMULADOS. Para activar la IA real consulta el README (variables de entorno SCENTPILOT_MODE y ANTHROPIC_API_KEY). "
                "La clave nunca se muestra ni se guarda aquí.")
    elif not ia.clave_configurada():
        st.warning("El modo real está activo pero no hay ANTHROPIC_API_KEY en el entorno: las solicitudes de IA fallarán con un aviso.")
    else:
        st.success("IA real activa. Solo se consulta cuando pulsas un botón de IA.")
    st.caption("Todo lo que no es IA (colección, deseos, gastos, presupuestos) funciona igual con la IA desactivada.")

with graficos.seccion("Uso y costo estimado (control local)"):
    m = st.columns(4)
    m[0].metric("Solicitudes hoy", f"{u['hoy']} / {cfg.limite_solicitudes_dia}")
    m[1].metric("Gasto estimado del mes", f"US${u['gasto_mes']:.2f} / US${cfg.limite_gasto_mensual_usd:.2f}")
    m[2].metric("Tokens (entrada / salida)", f"{u['entrada']:,} / {u['salida']:,}")
    m[3].metric("Búsquedas web", u["busquedas"])
    st.caption("Son ESTIMACIONES locales (tokens × tarifas configuradas + búsquedas a US$" f"{cfg.precio_busqueda_1000:g} por 1,000). "
               "No son el cobro del proveedor: los límites de facturación reales se configuran en la consola del proveedor."
               + (f" {u['sin_tarifa']} solicitud(es) del mes usan un modelo sin tarifa configurada y no se contaron." if u["sin_tarifa"] else ""))
    if u["registros"]:
        with st.expander("Últimas solicitudes"):
            st.dataframe(u["registros"][-15:][::-1], hide_index=True, width="stretch")

with graficos.seccion("Límites locales"):
    st.info("Estos límites los aplica **solo esta app en tu equipo**, antes de enviar cada solicitud, con costos estimados. "
            "**No son límites de facturación del proveedor**: no frenan cobros hechos desde otra app, otra clave u otro equipo, "
            "ni corrigen diferencias con el cobro real. Para un tope real, configura un límite de gasto en la consola de Anthropic.")
    with st.form("ia_limites", border=False):
        a, b, c = st.columns(3)
        opciones = list(ia.PRECIOS_DEFECTO)
        if cfg.modelo not in opciones:
            opciones.insert(0, cfg.modelo)
        modelo = a.selectbox("Modelo", opciones, index=opciones.index(cfg.modelo),
                             help=f"Por defecto {ia.MODELO_DEFECTO}; {ia.MODELO_ALTERNATIVO} es la alternativa de mayor capacidad "
                                  "(y más cara). También se puede fijar con SCENTPILOT_MODEL, que tiene prioridad.")
        lim_d = b.number_input("Solicitudes por día", 1, 500, cfg.limite_solicitudes_dia, step=1)
        lim_m = c.number_input("Gasto estimado máximo por mes (USD)", 0.0, 1000.0, float(cfg.limite_gasto_mensual_usd), step=1.0, format="%.2f")
        d1, d2, d3 = st.columns(3)
        busq = d1.number_input("Búsquedas web por solicitud", 0, 10, cfg.max_busquedas, step=1)
        sal = d2.number_input("Máx. tokens de salida", 500, 16000, cfg.max_salida_tokens, step=500)
        ent = d3.number_input("Máx. caracteres de entrada", 2000, 100000, cfg.max_entrada_chars, step=2000)
        if st.form_submit_button("Guardar límites", type="primary"):
            ia.guardar_limites({"modelo": modelo or ia.MODELO_DEFECTO, "limite_solicitudes_dia": int(lim_d),
                                "limite_gasto_mensual_usd": float(lim_m), "max_busquedas": int(busq),
                                "max_salida_tokens": int(sal), "max_entrada_chars": int(ent)})
            st.success("Límites guardados.")
            st.rerun()
