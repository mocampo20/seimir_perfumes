import pandas as pd
import streamlit as st

from scentpilot import adn, data, descubrimiento as dsc, ia, personal, theme, ui_ia, ui_personal as ui, usuario
from scentpilot.state import get_all

offers, catalog, _ = get_all()
d = personal.cargar()
ss = st.session_state
theme.header("Descubrir perfumes", "Explora tu wishlist, tu catálogo o descubre perfumes nuevos según lo que buscas hoy.")
ui.mostrar_aviso()
real = ui_ia.aviso_modo()

MODOS = {"deseos": "Explorar mi wishlist", "catalogo": "Explorar mi catálogo", "nuevos": "Descubrir perfumes nuevos"}
AYUDA = {"deseos": "Ordena tu lista de deseos según tus preferencias. Usa solo tus datos, sin búsqueda web.",
         "catalogo": "Sugiere perfumes de tu catálogo que aún no tienes. Usa solo tus datos, sin búsqueda web. Los precios son de referencia local.",
         "nuevos": "Investiga en la web perfumes que NO están en tu catálogo (identidad e información olfativa; nunca precios ni tiendas). "
                   "Es una consulta de pago y exige IA real."}
modo = st.radio("Modo", list(MODOS), index=1, format_func=MODOS.get, horizontal=True, key="ds_modo", label_visibility="collapsed")
st.caption(AYUDA[modo])

poseidos = {b["clave"] for b in d["coleccion"]}
deseos = {x["clave"] for x in d["deseos"]}
with st.container(border=True):
    f = st.columns(4 if modo != "nuevos" else 3)
    fam = f[0].selectbox("Familia", ["Cualquiera"] + sorted({x for x in catalog["familia"].dropna() if x}), key="ds_f")
    temp = f[1].selectbox("Temporada", ["Cualquiera", "Primavera", "Verano", "Otoño", "Invierno"], key="ds_t")
    oca = f[2].selectbox("Ocasión", ["Cualquiera", "Diario", "Oficina", "Noche", "Citas", "Eventos formales", "Deporte"], key="ds_o")
    pres = f[3].text_input("Presupuesto máximo (MXN, opcional)", key="ds_p", placeholder="Ej. 2500") if modo != "nuevos" else ""
    g = st.columns(2)
    pub = g[0].selectbox("Público y tendencia", usuario.PUBLICOS, key="ds_pub", help=usuario.AYUDA_PUBLICO)
    cat = g[1].selectbox("Categoría de perfumería", usuario.CATEGORIAS_BUSQUEDA, key="ds_cat",
                         help="Clasificación del catálogo. «Inspiración» es un aroma inspirado en otro, no el original. Con una categoría "
                              "concreta, lo no clasificado queda fuera (no se asume).")
    texto = st.text_area("Lo que buscas (opcional)", key="ds_txt", max_chars=300, height=70,
                         placeholder="Ej. algo fresco y elegante para oficina, sin dulce; me gustan los cítricos con madera")
if modo == "nuevos":
    st.caption("El descubrimiento externo no usa presupuesto: la app no busca precios ni tiendas.")

pres_v = None
if pres.strip():
    try:
        pres_v = float(pres.replace(",", "").replace("$", ""))
        if pres_v <= 0:
            raise ValueError
    except ValueError:
        st.error("El presupuesto debe ser un número mayor que cero.")
        st.stop()

# ------------------------------------------------------------------ preferencias (calculadas en Python)
perfil = adn.construir(d, catalog)
pref = perfil["preferencias"]
declaradas = bool(perfil["hay_preferencias"] or texto.strip())
if not declaradas:
    st.info("Aún no hay datos de preferencia suficientes: no tienes favoritos ni valoraciones y no escribiste lo que buscas. "
            "Las sugerencias se basarán solo en los filtros y serán más generales. Marca favoritos, valora perfumes o describe lo que buscas.")
_nombres = {k: (p, m) for k, p, m in zip(catalog["clave"], catalog["perfume"], catalog["marca"])}
# Consulta COMPACTA (límite en caracteres): sin fichas completas ni notas/compras/precios; sin favoritos ni valoraciones no hay detalle de preferencias
contexto = {"perfumes_que_posee": adn.resumen_compacto(d, catalog),
            "preferencias": ({k: (pref[k][:12] if isinstance(pref[k], list) else pref[k])
                              for k in ("favoritos", "valorados_alto", "valorados_bajo", "acordes_en_gustados", "familias_en_gustados")}
                             if perfil["hay_preferencias"] else {}),
            "preferencias_texto": texto.strip() or None, "preferencias_suficientes": declaradas,
            "perfumes_en_lista_de_deseos": ([] if modo == "deseos" else      # en ese modo los candidatos ya SON la lista de deseos
                                            [f"{_nombres.get(k, (k, ''))[1]} – {_nombres.get(k, (k, ''))[0]}" + (" [ya lo tengo]" if k in poseidos else "")
                                             for k in sorted(deseos)][:30]),
            "filtros": {"familia": fam, "temporada": temp, "ocasion": oca, "presupuesto_mxn": pres_v, "publico": pub, "categoria": cat}}


def candidatos(solo_deseos: bool):
    c = catalog[~catalog["archivado"]].copy()
    if solo_deseos:                                   # la lista de deseos incluye lo que ya tienes y quieres recomprar
        c = c[c["clave"].isin(deseos)]
    else:
        c = c[~c["clave"].isin(poseidos)]
    if fam != "Cualquiera":
        c = c[c["familia"] == fam]
    if temp != "Cualquiera":
        c = c[c["temporadas"].map(lambda l: temp in l)]
    if oca != "Cualquiera":
        c = c[c["ocasiones"].map(lambda l: oca in l)]
    if pres_v:
        c = c[c["precio_min"].notna() & (c["precio_min"] <= pres_v)]
    if pub != "Cualquiera":
        sin = int((~c["publico"].isin(usuario.PUBLICOS_REGISTRO)).sum())
        c = c[usuario.mascara_publico(c, pub)]
        if sin:
            st.caption(f"{sin} perfume(s) sin clasificación de público quedan fuera de este filtro (no se asume ninguna). "
                       "Para las opciones con tendencia también hace falta la tendencia olfativa. Puedes clasificarlos en «Editar información» de su ficha.")
    if cat != "Cualquiera":
        sin = int((~c["categoria"].isin(data.CATEGORIAS[:-1])).sum()) if cat != "Inspiración" else 0
        c = c[usuario.mascara_categoria(c, cat)]
        if sin:
            st.caption(f"{sin} perfume(s) sin categoría quedan fuera de este filtro (no se asume ninguna). Puedes clasificarlos en «Editar información» de su ficha.")
    return dsc.muestra_equilibrada(c, 30, ia.huella(modo, fam, temp, oca, pres_v, texto.strip(), pub, cat))


def tarjetas_catalogo(res: ia.Resultado) -> None:
    ui_ia.encabezado(res)
    if res.datos["catalogo"]:
        for x in res.datos["catalogo"]:
            r = ui.fila_catalogo(catalog, x["clave"])
            with st.container(border=True):
                a, b = st.columns([4, 2], vertical_alignment="center")
                ref = f" · Referencia local {ui.mxn(r['precio_min'])}" if pd.notna(r["precio_min"]) else ""
                a.markdown(f"**{ui_ia.esc(r['perfume'])}** — {ui_ia.esc(r['marca'])}{ref}<br>{ui_ia.esc(ia.terminar_natural(x['motivo']) or '')}<br>"
                           f"<span class='sp-line'>{'Con datos olfativos registrados' if x['respaldo'] == 'datos_disponibles' else 'Sin datos olfativos registrados: basado en criterios generales'}"
                           f"{' · Ya está en tu lista de deseos' if x['clave'] in deseos else ''}{' · Ya lo tienes (recompra)' if x['clave'] in poseidos else ''}"
                           f" · {ui_ia.esc(usuario.clasificacion_txt(r['publico'], r['tendencia_olfativa']))}"
                           f" · Categoría: {ui_ia.esc(r['categoria'])}{' (inspiración)' if r.get('clasificacion') == 'Inspiración' else ''}</span>", unsafe_allow_html=True)
                with b:
                    if x["clave"] not in deseos:
                        st.button("Agregar a deseos", key=f"ds_add_{x['clave']}", icon=":material/bookmark:", width="stretch",
                                  on_click=ui.tras, args=(personal.agregar_deseo, "Agregado a tu lista de deseos.", x["clave"]))
                    st.button("Ver detalle", key=f"ds_ver_{x['clave']}", width="stretch", on_click=ui.ir_detalle, args=(x["clave"],))
    else:
        st.caption("No hubo recomendaciones con los datos disponibles.")
    ui_ia.lista("Advertencias", res.datos["advertencias"])


def _meta(x: dict) -> dict:
    """Lo clasificado por las fuentes que se guarda al agregar al catálogo (solo con tu confirmación)."""
    m = {c: x[c] for c in ("publico", "tendencia_olfativa", "categoria") if x.get(c)}
    if x.get("es_inspiracion"):                        # clasificación independiente; no se mezcla con el original
        m.update(clasificacion="Inspiración", inspirado_en=x["inspirado_en"])
    return m


def _meta_txt(x: dict) -> str:
    et = {"publico": "público", "tendencia_olfativa": "tendencia", "categoria": "categoría", "clasificacion": "clasificación", "inspirado_en": "inspirado en"}
    return " · ".join(f"{et[c]} «{v}»" for c, v in _meta(x).items()) + " según las fuentes"


def tarjetas_externas(res: ia.Resultado) -> None:
    ui_ia.encabezado(res)
    st.markdown(theme.card_title("Descubiertos en la web (no verificados aquí)"), unsafe_allow_html=True)
    desc = res.datos["descartados"]
    if desc["ya_registrados"]:
        st.caption(f"Se omitieron {desc['ya_registrados']} sugerencia(s) que ya están en tu catálogo.")
    if desc["otro_publico"] or desc["sin_publico"]:
        st.caption(f"Se omitieron {desc['otro_publico'] + desc['sin_publico']} sugerencia(s) que no cumplen «{pub}» o cuya clasificación no está "
                   "confirmada en las fuentes (no se asume ninguna).")
    if desc["otra_categoria"] or desc["sin_categoria"]:
        st.caption(f"Se omitieron {desc['otra_categoria'] + desc['sin_categoria']} sugerencia(s) que no cumplen «{cat}» o cuya categoría no está "
                   "respaldada en las fuentes (no se asume ninguna).")
    if desc["sin_fuente"]:
        st.caption(f"Se omitieron {desc['sin_fuente']} sugerencia(s) sin una fuente consultada que las respalde.")
    if not res.datos["externas"]:
        st.warning("La búsqueda no encontró perfumes nuevos con fuente que cumplan lo que pides. Prueba con otros criterios.")
    for i, x in enumerate(res.datos["externas"]):
        with st.container(border=True):
            conc = (f" · {ui_ia.esc(x['concentracion'])}" if x["concentracion"] else "") + " · " + ui_ia.esc(
                usuario.clasificacion_txt(x["publico"], x["tendencia_olfativa"], x["origen_publico"], x["origen_tendencia"]))
            if x.get("categoria") or x.get("es_inspiracion"):
                conc += " · " + ui_ia.esc(x["categoria"] or "Categoría no determinada") + (f" · Inspiración de {ui_ia.esc(x['inspirado_en'])}" if x.get("es_inspiracion") else "")
            st.markdown(f"**{ui_ia.esc(x['nombre'])}** — {ui_ia.esc(x['marca'])}{conc}<br>{ui_ia.esc(ia.terminar_natural(x['motivo']) or 'Sin descripción')}", unsafe_allow_html=True)
            if x.get("evidencia_categoria"):
                st.caption(f"Evidencia de la categoría: {x['evidencia_categoria']}")
            ui_ia.fuentes(x["fuentes"])
            if not x["concentracion"]:
                st.caption("La concentración no está confirmada: se agregará sin concentración y podrás corregirla.")
            ok = st.checkbox("Confirmo agregarlo a mi catálogo personal (sin datos olfativos"
                             + (f"; se guarda: {_meta_txt(x)})" if _meta(x) else "; sin público ni tendencia)"), key=f"ds_ok_{i}")
            c1, c2 = st.columns(2)
            if c1.button("Agregar al catálogo", key=f"ds_ext_{i}", icon=":material/add_circle:", width="stretch", disabled=not ok):
                done, msg = usuario.agregar_perfume(x["nombre"], x["marca"], x["concentracion"], [], catalog)
                if done and (m := _meta(x)):
                    usuario.guardar_meta(msg, m)
                st.success("Agregado a tu catálogo personal.") if done else st.warning(msg)
            if c2.button("Agregar al catálogo y a deseos", key=f"ds_extw_{i}", icon=":material/bookmark:", width="stretch", disabled=not ok):
                done, msg = usuario.agregar_perfume(x["nombre"], x["marca"], x["concentracion"], [], catalog)
                if done:
                    if m := _meta(x):
                        usuario.guardar_meta(msg, m)
                    personal.agregar_deseo(msg)
                    st.success("Agregado a tu catálogo personal y a tu lista de deseos.")
                else:
                    st.warning(msg)
    ui_ia.lista("Advertencias", res.datos["advertencias"])


# ------------------------------------------------------------------ modos 1 y 2: datos propios, sin web
if modo != "nuevos":
    c = candidatos(modo == "deseos")
    st.markdown(f"**{len(c)}** candidatos {'de tu lista de deseos' if modo == 'deseos' else 'del catálogo'} tras tus filtros "
                "(máx. 30; " + ("incluye lo que ya tienes y quieres recomprar)." if modo == "deseos" else "no incluye lo que ya tienes)."))
    if pres_v:
        st.caption("Con presupuesto solo se consideran perfumes con precio de referencia local conocido.")
    cands = []
    for _, r in c.iterrows():
        x = ui_ia.ficha_ia(r)
        if pd.notna(r["precio_min"]):
            x["precio_referencia_mxn"] = float(r["precio_min"])
        x["estado"] = (("lo_tengo_y_en_lista_de_deseos_para_recompra" if r["clave"] in poseidos else "en_lista_de_deseos")
                       if r["clave"] in deseos else "solo_en_catalogo")
        cands.append(x)
    if not cands:
        theme.vacio("Sin candidatos", "Tu lista de deseos no tiene perfumes que cumplan los filtros." if modo == "deseos"
                    else "Ningún perfume del catálogo cumple los filtros. Prueba con criterios más amplios.")
        st.stop()
    clave_res = f"ds_res_{modo}"
    if st.button("Obtener recomendaciones", type="primary", icon=":material/auto_awesome:", key="ds_go"):
        ui_ia.ejecutar(clave_res, lambda: ia.recomendar(cands, contexto, modo))
    res = ui_ia.guardado(clave_res, f"recomendar:{modo}:" + ia.huella(contexto), ia.huella(contexto, cands, modo))
    if not res:
        st.stop()
    tarjetas_catalogo(res)
    ui_ia.fuentes(res.fuentes)
    if res.origen != "simulado" and st.button("Actualizar recomendaciones", key="ds_re", icon=":material/refresh:"):
        ui_ia.ejecutar(clave_res, lambda: ia.recomendar(cands, contexto, modo, forzar=True))
        st.rerun()
    st.stop()

# ------------------------------------------------------------------ modo 3: descubrimiento con búsqueda web OBLIGATORIA
excl, reg = dsc.lista_excluidos(catalog, prioritarias=poseidos | deseos), dsc.identidades_registradas(catalog)
cfg = ia.cargar_config()
if not real:
    st.warning("Descubrir perfumes nuevos requiere la IA real con búsqueda web. En modo simulado no se muestran sugerencias, ni se sustituyen "
               "por perfumes del catálogo. Consulta Configuración para activar la IA.")
st.caption("Público = clasificación comercial; tendencia = orientación olfativa percibida (oficial de la marca o percepción de la comunidad, se rotula cuál). "
           "La búsqueda respeta ambas y no se asume nada que las fuentes no confirmen.")
st.caption(f"Usa hasta {cfg.max_busquedas} búsquedas web (costo adicional estimado). Lo que ya está en tu catálogo se excluye.")
clave3 = "ds_res_nuevos_" + ia.huella(contexto)       # el resultado de la sesión pertenece a ESTOS filtros
previo = ss.get(clave3)
guardada = ia.descubrir_externos(contexto, excl, reg, solo_cache=True)   # solo lee la caché local: nunca consulta ni cuesta
ultimo = previo or guardada
ver = f"ds_ver_{clave3}"
if ultimo is not None and ultimo.origen != "simulado":
    f_ult = (ultimo.fecha or "")[:16].replace("T", " ")
    c_ult = f" · costo estimado US${ultimo.costo_usd:.4f}" if ultimo.costo_usd is not None else ""
    st.caption(f"Última consulta con estos filtros: {f_ult or 'fecha no registrada'} · {ultimo.modelo or 'modelo no registrado'}{c_ult}.")
b1, b2 = st.columns(2)
if guardada is None and previo is None:
    go_nueva = b1.button("Descubrir perfumes nuevos", type="primary", icon=":material/travel_explore:", key="ds_go3", disabled=not real)
    go_ver = False
else:
    go_ver = b1.button("Ver último descubrimiento", icon=":material/history:", key="ds_ver3", width="stretch",
                       help="Muestra el resultado guardado. No hace ninguna consulta ni tiene costo.")
    go_nueva = b2.button("Nueva búsqueda con IA", type="primary", icon=":material/travel_explore:", key="ds_go3n", width="stretch",
                         disabled=not real, help="Consulta de pago: hace una nueva solicitud a la IA con búsqueda web.")
if go_ver:
    ss[ver] = True
if go_nueva:
    try:
        with st.spinner("Buscando perfumes nuevos con la IA…"):
            ss[clave3] = ia.descubrir_externos(contexto, excl, reg, forzar=guardada is not None or previo is not None)
        ss[ver] = True
        st.rerun()                                   # refresca los botones con el nuevo estado de la caché
    except ia.ErrorIA as e:
        st.error(e.mensaje + (" Se conserva el resultado anterior." if ultimo is not None else ""))   # lo anterior no se pierde
res = ss.get(clave3) or (guardada if ss.get(ver) else None)
if not res:
    if guardada is not None:
        st.info("Hay un descubrimiento guardado para estos filtros. Pulsa «Ver último descubrimiento» (sin costo) o haz una nueva búsqueda.")
    st.stop()
if res.origen != "simulado":
    st.caption("Resultado guardado de una consulta anterior (sin costo ahora)." if res.origen == "cache"
               else "Resultado nuevo, generado en esta sesión con una consulta a la IA.")
tarjetas_externas(res)
_ex = res.datos.get("exclusiones")
if _ex and _ex["parcial"]:
    st.caption(f"Para respetar el límite de la consulta se enviaron {_ex['enviadas']} de {_ex['total']} perfumes registrados (primero los tuyos y tu lista de deseos); "
               "todo lo registrado se descarta igualmente en la app antes de mostrarte sugerencias.")
ui_ia.fuentes(res.fuentes)
