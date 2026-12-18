import html

import pandas as pd
import streamlit as st

from scentpilot import comparacion, data, ia, theme, ui_ia, usuario
from scentpilot.data import mxn2
from scentpilot.state import get_all

offers, catalog, _ = get_all()
theme.header("Comparar perfumes", "Compara lado a lado la información disponible de 2 o 3 perfumes.")
st.caption("Solo se muestra lo registrado; no hay porcentajes de similitud. El análisis con IA es opcional y solo ocurre cuando lo pides.")

sel = st.multiselect("Elige de 2 a 3 perfumes", catalog[~catalog["archivado"]]["clave"], max_selections=3, format_func=data.etiqueta,
                     placeholder="Busca por nombre o casa")
if len(sel) < 2:
    st.markdown("<div class='sp-card sp-soon'><div style='color:#D4B483;font-size:1.6rem'>◇</div>"
                "<h3>Elige al menos dos perfumes</h3></div>", unsafe_allow_html=True)
    st.stop()

# `clave` se conserva como columna (no solo como índice): ficha_ia() y el resto de la página dependen de ella
rows = catalog.drop_duplicates("clave").set_index("clave", drop=False).loc[sel].reset_index(drop=True)


fichas = [ui_ia.ficha_ia(r) for _, r in rows.iterrows()]
nombres = {r["clave"]: f"{r['perfume']} ({r['marca']})" for _, r in rows.iterrows()}
scope_web = "comparar_web:" + "|".join(sorted(sel))
# lo ya investigado (sesión o caché): actualizar la tabla NO consulta a la IA ni cuesta nada
res_web = st.session_state.get("cmp_res_web") or ia.consultar_cache(scope_web, ia.huella(fichas, "web"))
if res_web is not None and res_web.origen == "simulado":
    res_web = None
usar_ia = False
if res_web is not None:
    usar_ia = st.toggle("Completar la tabla con lo investigado por IA", value=True, key="cmp_tabla_ia",
                        help="Lo registrado siempre se conserva; lo investigado solo completa lo que falta y se rotula según su respaldo.")
enr = comparacion.tabla_enriquecida(rows, res_web) if usar_ia else None


def celda_ia(k, c):
    x = enr["celdas"][(k, c)]
    if x["origen"] == "no_disponible":
        return theme.dato(None)
    txt = theme.dato(x["valor"])
    tag = f"<span class='sp-tag {x['origen']}'>{comparacion.ORIGENES[x['origen']]}</span>"
    fu = "".join(f" <a href=\"{html.escape(f['url'])}\" target='_blank' rel='noopener noreferrer'>[fuente]</a>" for f in x["fuentes"][:2]
                 if str(f.get("url", "")).startswith(("http://", "https://")))
    alt = ""
    if x["ia"]:
        v = x["ia"]["valor"]
        alt = f"<span class='ia'>IA ({ia_estado(x['ia']['estado'])}): {theme.dato(v)}</span>"
    return f"{txt}{tag}{fu}{alt}"


def ia_estado(e):
    return {"verificado": "verificado", "reportado": "reportado"}.get(e, "provisional")


def precio(r):
    return mxn2(r["precio_min"]) if r["ofertas"] else None


def celda(v):
    return theme.dato(v)


filas = [
    ("Categoría", "categoria"), ("Concentración", "concentracion"), ("Público (comercial)", "publico"), ("Tendencia olfativa (percibida)", "tendencia_olfativa"),
    ("Familia olfativa", "familia"), ("Acordes principales", "acordes"), ("Notas de salida", "notas_salida"),
    ("Notas de corazón", "notas_corazon"), ("Notas de fondo", "notas_fondo"), ("Duración", "duracion"),
    ("Proyección", "proyeccion"), ("Temporadas", "temporadas"), ("Ocasiones", "ocasiones"),
    ("Presentaciones conocidas", "presentaciones"),
]
head = "<tr><th></th>" + "".join(
    f"<td><img src=\"{usuario.imagen_uri(r['imagen']) or theme.placeholder(r['perfume'], r['marca'])}\" alt=''>"
    f"<div><b>{html.escape(r['perfume'])}</b></div><div class='sp-na'>{html.escape(r['marca'])}</div></td>"
    for _, r in rows.iterrows()) + "</tr>"
body = "".join(f"<tr><th>{t}</th>" + "".join(f"<td>{celda_ia(r['clave'], c) if enr and c in comparacion.CAMPOS_TABLA else celda(r[c])}</td>"
                                           for _, r in rows.iterrows()) + "</tr>" for t, c in filas)
body += "<tr><th>Menor precio de referencia</th>" + "".join(f"<td>{celda(precio(r))}</td>" for _, r in rows.iterrows()) + "</tr>"
body += "<tr><th>Ofertas registradas</th>" + "".join(f"<td>{int(r['ofertas'])}</td>" for _, r in rows.iterrows()) + "</tr>"
st.markdown(f"<div class='sp-card'><table class='sp-cmp'>{head}{body}</table></div>", unsafe_allow_html=True)
st.caption("Los precios son de referencia importada. Presentaciones distintas no son directamente comparables en precio.")
if enr:
    st.caption("Etiquetas: **Registrado** = tu catálogo (siempre se conserva) · **Verificado** = respaldado por fuentes consultadas y con la identidad exacta confirmada · "
               "**Reportado** = opinión de usuarios · **Provisional** = interpretación de la IA sin fuente · **No disponible** = sin dato. "
               "Nada de esto se guarda en tu catálogo hasta que lo apruebes.")
    if enr["sin_confirmar"]:
        st.warning("No se confirmó la identidad exacta de: " + ", ".join(nombres[k] for k in enr["sin_confirmar"]) +
                   ". Sus hallazgos NO aparecen en la tabla como datos; solo se muestran abajo como provisionales.")
    for k, campos in enr["provisionales"].items():
        with st.expander(f"Hallazgos provisionales de {nombres[k]} (identidad no confirmada)"):
            for c, x in campos.items():
                val = ", ".join(x["valor"]) if isinstance(x["valor"], list) else x["valor"]
                st.markdown(f"- **{ui_ia.ETIQ[c]}:** {ui_ia.esc(val)} — _provisional, no verificado_")

st.write("")
modo = st.radio("Tipo de comparación", ["local", "ia"], horizontal=True, key="cmp_modo",
                format_func={"local": "Comparación local", "ia": "Comparación con IA"}.get)
if modo == "local":
    st.caption("Usa solo la información registrada en tu catálogo. No consume IA ni usa internet.")
    loc = comparacion.comparar_local(rows)
    with st.container(border=True):
        st.markdown(theme.card_title("Comparación local"), unsafe_allow_html=True)
        ui_ia.lista("Acordes en común", loc["compartido"]["acordes"])
        notas = [f"{x} ({n})" for n, c in (("salida", "notas_salida"), ("corazón", "notas_corazon"), ("fondo", "notas_fondo")) for x in loc["compartido"][c]]
        ui_ia.lista("Notas en común", notas)
        ui_ia.lista("Temporadas en común", loc["compartido"]["temporadas"])
        ui_ia.lista("Ocasiones en común", loc["compartido"]["ocasiones"])
        ui_ia.lista("Diferencias", loc["diferencias"])
        ui_ia.lista("Lectura (calculada, sin porcentajes)", loc["lecturas"])
        falt = [f"{loc['etiquetas'][k]}: sin " + ", ".join(f) for k, f in loc["faltantes"].items() if f]
        if falt:
            ui_ia.lista("Datos que faltan", falt)
            st.caption("Los datos faltantes no se inventan. Puedes completarlos con «Investigar con IA» en la ficha o con la comparación con IA.")
    st.stop()

with st.container(border=True):
    st.markdown(theme.card_title("Comparar con IA"), unsafe_allow_html=True)
    real = ui_ia.aviso_modo()
    web = st.checkbox("Investigar en la web lo que falte (solo identidad e información olfativa; costo adicional)", key="cmp_web", disabled=not real,
                      help="Verifica la identidad exacta de cada perfume antes de usar lo investigado. Nunca busca precios ni tiendas. No guarda nada en tus datos.")
    if web:
        cfg = ia.cargar_config()
        st.caption(f"Usa hasta {cfg.max_busquedas} búsquedas web. Lo ya investigado antes se reutiliza sin costo. Si no hay búsqueda o fuentes, verás un error claro.")
    claves = sorted(sel)
    fn = ia.comparar_con_web if web else ia.comparar
    h = ia.huella(fichas, "web") if web else ia.huella(fichas)
    scope = ("comparar_web:" if web else "comparar:") + "|".join(claves)
    rk = "cmp_res_web" if web else "cmp_res"
    if st.button("Comparar con IA", type="primary", icon=":material/auto_awesome:", key="cmp_ia"):
        ui_ia.ejecutar(rk, lambda: fn(fichas))
        if rk in st.session_state:
            st.rerun()                                                    # la tabla de arriba se actualiza con el resultado
    res = st.session_state.get(rk) or ia.consultar_cache(scope, h)
    if res:
        if web:
            ui_ia.render_comparacion_web(res, nombres)
            ui_ia.revisar_y_guardar(res, rows, scope)
        else:
            ui_ia.render_comparacion(res)
        if res.origen != "simulado" and st.button("Actualizar análisis", key="cmp_re", icon=":material/refresh:"):
            ui_ia.ejecutar(rk, lambda: fn(fichas, forzar=True))
            st.rerun()
