"""Componentes de Streamlit para las funciones de IA (etiquetas, ejecución segura y presentación de resultados).

El texto que genera la IA o la web se escapa siempre: nunca se interpreta como HTML ni como Markdown.
"""
from __future__ import annotations

import html
import re

import streamlit as st

from . import ia, theme, ui_personal as ui, verificacion

ss = st.session_state
TIPO_TXT = {"verificado": "Verificado en fuentes", "reportado": "Reportado (subjetivo)", "interpretacion": "Interpretación de la IA"}
ETIQ = {"publico": "Público (clasificación comercial)", "tendencia_olfativa": "Tendencia olfativa (percibida)", "familia": "Familia olfativa", "acordes": "Acordes", "notas_salida": "Notas de salida", "notas_corazon": "Notas de corazón",
        "notas_fondo": "Notas de fondo", "descripcion": "Descripción", "temporadas": "Temporadas", "ocasiones": "Ocasiones",
        "duracion": "Duración", "proyeccion": "Proyección"}
VEREDICTO = {"si": "Sí", "parcial": "Parcialmente", "no": "No", "sin_datos": "No hay datos suficientes para decidir"}


def esc(x) -> str:
    return html.escape(str(x)) if x is not None else ""


_IMG = re.compile(r"!\[([^\]]*)\]\([^)]*\)")
_ENL = re.compile(r"\[([^\]]+)\]\(([^)\s]+)[^)]*\)")


def markdown_seguro(texto) -> str:
    """Texto de la IA/web listo para st.markdown SIN HTML: sin imágenes (no se cargan recursos remotos), solo enlaces
    http(s), y títulos/HTML crudo neutralizados. Se renderiza en Markdown para que sea legible (viñetas, negritas)."""
    t = _IMG.sub(lambda m: m.group(1), str(texto or ""))
    t = _ENL.sub(lambda m: m.group(0) if m.group(2).lower().startswith(("http://", "https://")) else m.group(1), t)
    return t.replace("<", "&lt;").replace(">", "&gt;")


def parrafo(titulo: str, texto) -> None:
    if texto:
        st.markdown(f"<div class='sp-lbl'>{esc(titulo)}</div><div>{esc(texto)}</div>", unsafe_allow_html=True)


def lista(titulo: str, items) -> None:
    if items:
        st.markdown(f"<div class='sp-lbl'>{esc(titulo)}</div>" + "".join(f"<div>• {esc(i)}</div>" for i in items), unsafe_allow_html=True)


def aviso_modo() -> bool:
    """Devuelve True si la IA real está activa. En FULL_MOCK explica que los resultados son simulados."""
    cfg = ia.cargar_config()
    if not cfg.real:
        st.markdown(f"{theme.badge('mock')} &nbsp;<span style='color:#B7B5C9;font-size:.82rem'>La IA está en modo simulado "
                    "(FULL_MOCK): no se contacta ningún servicio y los textos son de ejemplo, no un análisis de tus datos. "
                    "Consulta Configuración para activar la IA real.</span>", unsafe_allow_html=True)
        return False
    return True


def encabezado(res: ia.Resultado) -> None:
    if res.origen == "simulado":
        st.markdown(f"{theme.badge('mock')} &nbsp;<span class='sp-line'>Texto de ejemplo del modo simulado: no es un análisis de tus datos.</span>",
                    unsafe_allow_html=True)
        return
    partes = [theme.badge("cache") if res.origen == "cache" else theme.badge("ia")]
    if not res.vigente:
        partes.append(theme.badge("old"))
    fecha = (res.fecha or "")[:16].replace("T", " ")
    costo = f" · costo estimado US${res.costo_usd:.4f}" if res.costo_usd is not None else ""
    st.markdown(" ".join(partes) + f" &nbsp;<span class='sp-line'>{esc(res.modelo)} · {esc(fecha)}{costo}</span>", unsafe_allow_html=True)
    if not res.vigente:
        st.warning("Tus datos cambiaron desde que se generó este análisis. Actualízalo para reflejar los cambios.")


def fuentes(items: list[dict]) -> None:
    if not items:
        return
    st.markdown("<div class='sp-lbl'>Fuentes consultadas</div>", unsafe_allow_html=True)
    for f in items:
        url = f.get("url", "")
        if url.startswith(("http://", "https://")):
            t = (f.get("titulo") or url).replace("[", "(").replace("]", ")")
            st.markdown(f"- [{t}]({url}) · consultada el {esc(f.get('consultado'))}")


def ejecutar(clave: str, fn) -> None:
    """Ejecuta una operación de IA iniciada por el usuario y guarda el resultado en la sesión (nunca la clave)."""
    try:
        with st.spinner("Consultando a la IA…"):
            ss[clave] = fn()
    except ia.ErrorIA as e:
        ss.pop(clave, None)
        st.error(e.mensaje)


def guardado(clave: str, scope: str, h: str) -> ia.Resultado | None:
    """Resultado de esta sesión o, si no hay, el análisis en caché (marcado como desactualizado si cambió)."""
    return ss.get(clave) or ia.consultar_cache(scope, h)


# ------------------------------------------------------------------ presentaciones
def render_adn(res: ia.Resultado) -> None:
    encabezado(res)
    d = res.datos
    for t, k in [("Resumen", "resumen"), ("Familias olfativas", "familias"), ("Acordes", "acordes"), ("Diversidad", "diversidad"),
                 ("Redundancias", "redundancias"), ("Perfiles poco representados", "lagunas")]:
        parrafo(t, d.get(k))
    lista("Recomendaciones", d.get("recomendaciones"))
    parrafo("Limitaciones", d.get("limitaciones"))


def render_comparacion(res: ia.Resultado) -> None:
    encabezado(res)
    d = res.datos
    lista("Notas compartidas", d["notas_compartidas"])
    lista("Acordes compartidos", d["acordes_compartidos"])
    lista("Diferencias", [ia.terminar_natural(x) for x in d["diferencias"]])
    parrafo("Redundancia", ia.terminar_natural(d["redundancia"]))
    parrafo("Versatilidad", ia.terminar_natural(d["versatilidad"]))
    parrafo("Usos complementarios", ia.terminar_natural(d["usos_complementarios"]))
    lista("Advertencias", [ia.terminar_natural(x) for x in d["advertencias"]])


ESTADO = {"verificado": "Verificado con fuente", "reportado": "Reportado por usuarios", "interpretacion": "Interpretación de la IA",
          "contradictorio": "Contradictorio (no se usa)", "sin_respaldo": "Sin fuente que lo respalde"}
CAMPO = {"publico": "Público (comercial)", "tendencia_olfativa": "Tendencia olfativa (percibida)", "familia": "Familia", "acordes": "Acordes", "notas_salida": "Notas de salida", "notas_corazon": "Notas de corazón",
         "notas_fondo": "Notas de fondo", "duracion": "Duración", "proyeccion": "Proyección", "temporadas": "Temporadas", "ocasiones": "Ocasiones"}


def render_comparacion_web(res: ia.Resultado, nombres: dict) -> None:
    """Comparación investigada: primero la identidad exacta de cada perfume y lo hallado con su estado/fuentes; luego el análisis."""
    encabezado(res)
    d = res.datos
    perfiles = ia.perfiles_verificados(res)
    seg = ia.narrativa_segura(res, list(nombres))
    st.markdown("<div class='sp-lbl'>Lo investigado (no se guarda en tus datos)</div>", unsafe_allow_html=True)
    for k, nombre in nombres.items():
        p = perfiles.get(k)
        with st.container(border=True):
            if not p:
                st.markdown(f"**{esc(nombre)}** — la IA no devolvió información investigada de este perfume.")
                continue
            if p["ok"]:
                st.markdown(f"**{esc(nombre)}** — identidad exacta confirmada.")
            else:
                st.markdown(f"**{esc(nombre)}** — ⚠ identidad NO confirmada: lo investigado es provisional y no se usa como dato.")
                for m in p["motivos"]:
                    st.caption(esc(m))
                continue
            for c, e in p["campos"].items():
                if e["estado"] in ("contradictorio", "sin_respaldo") or not e["valor"]:
                    continue
                val = ", ".join(e["valor"]) if isinstance(e["valor"], list) else e["valor"]
                src = " · " + " ".join(f"[{(f.get('titulo') or f['url'])[:40].replace('[', '(').replace(']', ')')}]({f['url']})"
                                       for f in e["respaldo"] if str(f.get("url", "")).startswith(("http://", "https://"))) if e["respaldo"] else ""
                st.markdown(f"- **{CAMPO[c]}:** {esc(val)} _({ESTADO[e['estado']]})_{src}")
    if seg["provisional"]:
        st.warning("No se pudo confirmar la identidad exacta de: " + ", ".join(nombres[k] for k in seg["sin_confirmar"] if k in nombres) +
                   ". El análisis siguiente es PROVISIONAL: puede apoyarse en datos de una identidad no confirmada. "
                   "Compáralos solo con lo registrado o corrige la concentración en la ficha.")
    sufijo = " (provisional)" if seg["provisional"] else ""
    pt = lambda x: ia.terminar_natural(x) if x else x                         # noqa: E731 — texto siempre completo, nunca cortado a media palabra
    lista("Notas compartidas" + sufijo, d["notas_compartidas"])
    lista("Acordes compartidos" + sufijo, d["acordes_compartidos"])
    lista("Diferencias" + sufijo, [pt(x) for x in d["diferencias"]])
    parrafo("Redundancia" + sufijo, pt(d["redundancia"]))
    parrafo("Versatilidad" + sufijo, pt(d["versatilidad"]))
    parrafo("Usos complementarios" + sufijo, pt(d["usos_complementarios"]))
    parrafo("Perfiles complementarios" + sufijo, pt(d.get("complementariedad")))
    lista("Advertencias", seg["advertencias"])
    fuentes(res.fuentes)


def revisar_y_guardar(res: ia.Resultado, rows, scope: str) -> None:
    """«Revisar y guardar información en el catálogo»: revisión individual por perfume con la vista previa existente
    (identidad exacta, fuentes por campo, aprobación y reemplazo explícitos). No usa la API: trabaja con lo ya investigado."""
    if res.origen == "simulado":
        return
    ok = ss.get("cmp_rev") == scope
    if not ok:
        if st.button("Revisar y guardar información en el catálogo", icon=":material/fact_check:", key="cmp_rev_go", help="Sin costo: usa lo ya investigado."):
            ss["cmp_rev"] = scope
            st.rerun()
        return
    st.markdown(theme_titulo("Revisar y guardar información en el catálogo"), unsafe_allow_html=True)
    st.caption("Revisa cada perfume por separado. Solo se guarda lo que apruebes, con identidad exacta confirmada y sin reemplazar datos registrados salvo que lo marques.")
    claves = list(rows["clave"])
    tabs = st.tabs([f"{r['perfume']}" for _, r in rows.iterrows()])
    for tab, (_, r) in zip(tabs, rows.iterrows()):
        with tab:
            previo = ia.perfil_investigado(res, r["clave"])
            if previo is None:
                st.info("La IA no devolvió información investigada de este perfume.")
                continue
            existentes = {c: r.get(c) for c in ia.CAMPOS_INVESTIGACION if c in r}
            vista_previa(r["clave"], previo, existentes, f"cmprv_{claves.index(r['clave'])}")
    if st.button("Cerrar revisión", key="cmp_rev_x"):
        ss.pop("cmp_rev", None)
        st.rerun()


def theme_titulo(t: str) -> str:
    from . import theme
    return theme.card_title(t)


def render_consulta(res: ia.Resultado, nombre_de) -> None:
    encabezado(res)
    d = res.datos
    parrafo("Veredicto", VEREDICTO[d["veredicto"]])
    lista("Razones", d["razones"])
    if d["similares"]:
        st.markdown("<div class='sp-lbl'>Parecidos en tu colección</div>" + "".join(
            f"<div>• <b>{esc(nombre_de(x['clave']))}</b>: {esc(x['motivo'])}</div>" for x in d["similares"]), unsafe_allow_html=True)
    parrafo("Limitaciones", d["limitaciones"])


def render_deseos(res: ia.Resultado, nombre_de) -> None:
    encabezado(res)
    d = res.datos
    parrafo("Resumen", d["resumen"])
    if d["prioridades"]:
        st.markdown("<div class='sp-lbl'>Prioridades sugeridas</div>" + "".join(
            f"<div>• <b>{esc(nombre_de(x['clave']))}</b>: {esc(x['motivo'])}</div>" for x in d["prioridades"]), unsafe_allow_html=True)
    lista("Solapamientos con tu colección", d["solapamientos"])
    parrafo("Presupuesto", d["presupuesto"])
    lista("Advertencias", d["advertencias"])
    st.caption("Los montos salen de tus datos y de precios de referencia importados; no son ofertas vigentes.")


# ------------------------------------------------------------------ investigar con IA
ESTADO_TXT = {"verificado": "Verificado en fuentes", "reportado": "Reportado (subjetivo)",
              "interpretacion": "Interpretación de la IA (sin respaldo de fuentes)",
              "sin_respaldo": "Sin respaldo: la IA lo marcó verificado pero ninguna fuente lo sustenta",
              "contradictorio": "Contradictorio: no se puede guardar"}


def _sugerencia(res: ia.Resultado, clave: str) -> dict:
    """Identidad que la IA dice haber investigado (solo como sugerencia editable; nunca se aplica sola)."""
    from . import verificacion as v
    base = v.identidad_de_clave(clave)
    i = res.datos["identidad"]
    c = v.conc_canonica(i.get("concentracion"))
    return {"nombre": i.get("nombre") or base["nombre"], "marca": i.get("marca") or base["marca"], "concentracion": c}


def _impacto(rel: dict) -> str:
    return (f"{rel['coleccion']} botella(s), {rel['deseos']} deseo(s), {rel['compras']} compra(s)"
            + (", favorito" if rel["favorito"] else "") + (", valoración" if rel["valoracion"] else ""))


def corregir_identidad(clave: str, catalog, res: ia.Resultado | None, key: str, expandido: bool = False) -> None:
    """Acción permanente (no usa la IA ni la API) para corregir la identidad o mover tus registros a otra variante.
    Siempre con vista previa del impacto, confirmación explícita y respaldo previo."""
    from . import formulario, identidad, verificacion as v
    act = v.identidad_de_clave(clave)
    sug = {"nombre": act["nombre"], "marca": act["marca"], "concentracion": act["concentracion"]}
    res = res or ia.cache_investigacion(clave)         # sugerencia (editable) solo si la investigación guardada no confirmó la identidad
    if res is not None and res.origen != "simulado" and not v.evaluar(res.datos, res.fuentes, clave)["identidad"]["ok"]:
        s = _sugerencia(res, clave)
        sug = {x: s[x] or sug[x] for x in sug}
    with st.expander("Corregir identidad", icon=":material/edit:", expanded=expandido):
        st.caption("Una variante es casa + perfume + concentración. Tus botellas, deseos, compras, favoritos y valoraciones se "
                   "conservan; las ofertas importadas nunca se reasignan ni se mezclan con otra variante. No usa la IA.")
        # variantes existentes de la misma casa y perfume: destino directo, sin crear duplicados
        hermanas = [k for k in catalog["clave"] if k != clave and usuario_norm(v.identidad_de_clave(k)["marca"]) == usuario_norm(act["marca"])
                    and usuario_norm(v.identidad_de_clave(k)["nombre"]) == usuario_norm(act["nombre"])]
        a, b, c = st.columns(3)
        modo_exist = False
        if hermanas:
            elegido = st.selectbox("Mover mis registros a una variante existente del catálogo", ["— Escribir otra identidad —"] + hermanas,
                                   key=f"{key}_id_ex", format_func=lambda k: k if k.startswith("—") else identidad_etq(k))
            if not elegido.startswith("—"):
                ident = v.identidad_de_clave(elegido)
                sug = {"nombre": ident["nombre"], "marca": ident["marca"], "concentracion": ident["concentracion"]}
                modo_exist = True
        nombre = a.text_input("Nombre", sug["nombre"], key=f"{key}_id_n{'x' if modo_exist else ''}_{sug['nombre']}", disabled=modo_exist)
        marca = b.text_input("Marca", sug["marca"], key=f"{key}_id_m{'x' if modo_exist else ''}_{sug['marca']}", disabled=modo_exist)
        opciones = [x for x in formulario.CONCENTRACIONES if x != formulario.NA]
        conc = c.selectbox("Concentración", opciones, index=opciones.index(sug["concentracion"]) if sug["concentracion"] in opciones else 0,
                           key=f"{key}_id_c{'x' if modo_exist else ''}_{sug['concentracion']}", disabled=modo_exist)
        plan = identidad.plan_correccion(clave, nombre, marca, conc, catalog)
        if plan["error"]:
            st.info(plan["error"])
        else:
            rel = plan["relaciones"]
            resumen = _impacto(rel)
            st.markdown(f"**Variante actual:** {esc(clave)}  \n**Variante corregida:** {esc(plan['destino'])}")
            if plan["modo"] == "renombrar":
                st.write(f"Se corregirá este perfume en su lugar. Se conservan sus datos asociados: {resumen}.")
            elif plan["modo"] == "crear":
                st.write(f"Se creará la variante corregida (agregada por ti). Puedes mover a ella tus registros personales: {resumen}. "
                         f"Los metadatos y las {plan['ofertas_origen']} oferta(s) importadas se quedan en la variante original; no se copian.")
            else:
                st.warning("Esa variante ya existe en el catálogo: no se crea ni se fusiona nada. Solo se mueven tus registros "
                           f"personales ({resumen}); sus ofertas y metadatos no se tocan y siguen con su variante.")
            mover, quitar = True, False
            if plan["modo"] == "crear":
                mover = st.checkbox("Mover mis registros personales a la variante corregida", value=True, key=f"{key}_id_mv")
            if plan["modo"] == "mover" and identidad.es_propio(clave):
                quitar = st.checkbox("Quitar esta variante agregada por ti si queda vacía (evita duplicados; se puede revertir)",
                                     value=True, key=f"{key}_id_rm")
            ok = st.checkbox("Confirmo la corrección. Se hará un respaldo de data/user antes de escribir.", key=f"{key}_id_ok")
            if st.button("Aplicar corrección de identidad", key=f"{key}_id_go", type="primary", disabled=not ok):
                try:
                    r = identidad.aplicar_correccion(clave, nombre, marca, conc, catalog, True, mover, quitar_origen_vacio=quitar)
                except identidad.ErrorIdentidad as e:
                    st.error(str(e))
                else:
                    _tras_cambio(r["clave"], nombre, marca, conc, key)
                    ui.aviso("Identidad corregida. Respaldo en " + r["respaldo"] + ".")
                    st.rerun()
        previas = identidad.historial(k=clave)
        pendientes = [x for x in previas if not x["revertida"]]
        if pendientes:
            st.markdown("<div class='sp-lbl'>Correcciones anteriores</div>", unsafe_allow_html=True)
        for x in pendientes:
            pr = identidad.plan_reversion(x["id"], catalog)
            st.markdown(f"{esc(x['fecha'][:16].replace('T', ' '))}: {esc(x['origen'])} → {esc(x['destino'])}")
            if pr["error"]:
                st.caption(pr["error"])
                continue
            st.caption(f"Revertir devuelve a «{x['origen']}» solo lo que esa corrección movió. Ahora en «{x['destino']}»: {_impacto(pr['relaciones'])}.")
            c1 = st.checkbox("Confirmo revertir esta corrección (con respaldo previo).", key=f"{key}_rv_ok_{x['id']}")
            if st.button("Revertir corrección", key=f"{key}_rv_{x['id']}", disabled=not c1):
                try:
                    r = identidad.revertir_correccion(x["id"], catalog, True)
                except identidad.ErrorIdentidad as e:
                    st.error(str(e))
                else:
                    _tras_cambio(r["clave"], None, None, None, key)
                    ui.aviso("Corrección revertida. Respaldo en " + r["respaldo"] + ".")
                    st.rerun()


def usuario_norm(x) -> str:
    from .usuario import norm
    return norm(x)


def identidad_etq(k: str) -> str:
    from .verificacion import identidad_de_clave
    i = identidad_de_clave(k)
    return f"{i['nombre']} — {i['marca']} ({i['concentracion'] or 'sin concentración'})"


def _tras_cambio(nueva: str, nombre, marca, conc, key: str) -> None:
    ss["perfume_sel"] = nueva
    if nombre:
        ss["agregar_ultimo"] = {"clave": nueva, "nombre": nombre.strip(), "marca": marca.strip(), "conc": conc}
    ss.pop(f"{key}_res", None)


def panel_investigar(clave: str, nombre: str, marca: str, concentracion: str | None, existentes: dict, key: str,
                     catalog=None) -> None:
    """Investiga UN perfume y muestra una vista previa; solo se guarda lo que apruebes y esté verificado como esta variante."""
    st.caption("La IA propone información y tú decides qué guardar. Nada se guarda ni se sobrescribe sin tu confirmación.")
    real = aviso_modo()
    cfg = ia.cargar_config()
    busq = st.checkbox(f"Usar búsqueda web (hasta {cfg.max_busquedas} búsquedas; costo adicional estimado)", key=f"{key}_web",
                       disabled=not real, help="Permite citar fuentes. Sin ella la IA responde solo con su conocimiento general "
                                                "y todo se marca como interpretación.")
    cl, cr = st.columns(2)
    clic = cl.button("Investigar con IA", key=f"{key}_go", icon=":material/search:", type="primary", width="stretch")
    previo = ss.get(f"{key}_res") or ia.cache_investigacion(clave)
    if previo is not None and previo.origen == "cache" and previo.vigente:
        st.caption("Hay una investigación guardada de esta variante: se reutiliza sin consumir la API.")
    refrescar = previo is not None and previo.origen != "simulado" and cr.button(
        "Actualizar investigación (nueva consulta)", key=f"{key}_re", icon=":material/refresh:", width="stretch")
    if clic or refrescar:
        ejecutar(f"{key}_res", lambda: ia.investigar(clave, nombre, marca, concentracion, busq, forzar=refrescar))
        previo = ss.get(f"{key}_res")
    if previo is None:
        return
    vista_previa(clave, previo, existentes, key, catalog)


def _fila_identidad(i: dict) -> str:
    return (f"<span class='sp-line'>Casa:</span> {esc(i.get('marca') or '—')}<br>"
            f"<span class='sp-line'>Perfume:</span> {esc(i.get('nombre') or '—')}<br>"
            f"<span class='sp-line'>Concentración:</span> {esc(i.get('concentracion') or 'No indicada')}"
            + (f"<br><span class='sp-line'>Edición:</span> {esc(i['edicion'])}" if i.get("edicion") else ""))


def panel_identidad(clave: str, previo: ia.Resultado, ev: dict, key: str, catalog=None) -> None:
    """Estado de la identidad de una investigación. Si la IA solo OMITIÓ datos (p. ej. la concentración) se puede confirmar a mano
    con la investigación ya guardada (local, sin tokens); una contradicción explícita sigue bloqueada."""
    idn = ev["identidad"]
    if idn["estado"] == "confirmada":
        st.caption("Identidad confirmada por la IA con fuentes consultadas.")
        return
    if idn["estado"] == "manual":
        st.success("Identidad confirmada por ti (no por las fuentes). Ya puedes elegir qué datos guardar.", icon=":material/verified_user:")
        if st.button("Quitar mi confirmación de identidad", key=f"{key}_idrev", icon=":material/undo:"):
            ia.revocar_confirmacion(clave)
            st.rerun()
        return
    if idn["estado"] in ("contradictoria", "no_resoluble"):
        st.error("No se puede guardar: la identidad de la investigación contradice a esta variante.")
        for m in idn["motivos"]:
            st.markdown(f"- {esc(m)}")
        if catalog is not None:
            st.info("Si el perfume está mal identificado, usa la acción «Corregir identidad» de esta ficha.")
        return
    st.warning("La IA dejó incompleta la identidad exacta de esta variante, así que todavía no se puede guardar. "
               "Puedes revisar la investigación y confirmarla tú; no hace falta volver a consultar la IA.", icon=":material/rule:")
    with st.expander("Revisar y confirmar identidad", icon=":material/fact_check:"):
        a, b = st.columns(2)
        a.markdown("**Tu catálogo**<br>" + _fila_identidad(verificacion.identidad_de_clave(clave)), unsafe_allow_html=True)
        b.markdown("**Lo que investigó la IA**<br>" + _fila_identidad(previo.datos["identidad"]), unsafe_allow_html=True)
        for m in idn["faltantes"]:
            st.markdown(f"- {esc(m)}")
        ev_f = verificacion.evidencia_identidad(previo.fuentes, clave)
        if ev_f:
            st.markdown("**Fuentes consultadas** · <span class='sp-line'>Orientativas: un título no demuestra la identidad.</span>",
                        unsafe_allow_html=True)
            for f in ev_f:
                marca = ("menciona " + ", ".join(f["concentraciones"]) + (" (coincide)" if f["coincide"] else " (otra concentración)")
                         if f["concentraciones"] else "el título no indica concentración")
                st.markdown(f"- {esc(f['titulo'])} — <span class='sp-line'>{esc(marca)}</span>", unsafe_allow_html=True)
        st.caption("Confirmar aquí es local: reutiliza la investigación guardada, no consume tokens ni hace otra consulta, y conserva "
                   "su fecha, fuentes y costo. No cambia la identidad de tu catálogo.")
        ok = st.checkbox(f"Confirmo que esta investigación corresponde a {identidad_etq(clave)}", key=f"{key}_idck")
        if st.button("Confirmar identidad", key=f"{key}_idgo", type="primary", disabled=not ok, icon=":material/check:"):
            try:
                ia.confirmar_identidad(clave, previo)
            except ia.ErrorIA as e:
                st.error(e.mensaje)
                return
            st.rerun()


def vista_previa(clave: str, previo: ia.Resultado, existentes: dict, key: str, catalog=None) -> None:
    """Vista previa de una investigación o propuesta: verificación de identidad y de cada campo, y guardado con aprobación.
    Compartida por «Investigar con IA» y el asistente de investigación."""
    encabezado(previo)
    if previo.origen == "simulado":
        st.info("Resultado simulado: no se puede guardar.")
        return
    ev = ia.evaluar_investigacion(clave, previo)
    panel_identidad(clave, previo, ev, key, catalog)
    lista("Advertencias", previo.datos["advertencias"])
    fuentes(previo.fuentes)
    propuestos = {c: e for c, e in previo.datos["campos"].items() if e["valor"]}
    if not propuestos:
        st.info("No hay información para guardar.")
        return
    with st.form(f"{key}_form", border=False):
        marcas = {}
        for c, e in propuestos.items():
            v = ev["campos"][c]
            val = ", ".join(e["valor"]) if isinstance(e["valor"], list) else e["valor"]
            actual = existentes.get(c)
            hay = actual not in (None, "", [])
            apoyo = "".join(f"<br><span class='sp-line'>Fuente:</span> {esc(f.get('titulo') or f['url'])}" for f in v["respaldo"])
            motivos = "".join(f"<br><span class='sp-line'>⚠ {esc(m)}</span>" for m in v["motivos"])
            st.markdown(f"**{ETIQ[c]}** · <span class='sp-line'>{ESTADO_TXT.get(v['estado'], v['estado'])}</span><br>"
                        f"<span class='sp-line'>Propuesto:</span> {esc(val)}" + apoyo + motivos
                        + (f"<br><span class='sp-line'>Actual:</span> {esc(', '.join(actual) if isinstance(actual, list) else actual)}" if hay else ""),
                        unsafe_allow_html=True)
            marcas[c] = st.checkbox("Reemplazar el valor actual" if hay else "Guardar este dato", value=not hay and v["guardable"],
                                    key=f"{key}_ck_{c}", disabled=not v["guardable"])
        if not ev["identidad"]["ok"]:
            st.caption("Los datos se podrán seleccionar cuando la identidad esté confirmada.")
        if st.form_submit_button("Guardar lo seleccionado", type="primary", disabled=not ev["guardable"]):
            sel = [c for c, ok in marcas.items() if ok]
            try:
                r = ia.aplicar_investigacion(clave, previo, sel, existentes,
                                             sobrescribir=[c for c in sel if existentes.get(c) not in (None, "", [])])
            except ia.ErrorIA as e:
                st.error(e.mensaje)
                return
            ss.pop(f"{key}_res", None)
            ui.aviso(("Guardado en la ficha: " + ", ".join(ETIQ[c] for c in r["aplicados"]) + ".") if r["aplicados"] else "No se guardó ningún dato.")
            st.rerun()


# ------------------------------------------------------------------ acciones contextuales por perfume
def ficha_ia(r) -> dict:
    """Datos de un perfume que se envían a la IA (solo lo registrado; vacíos se omiten)."""
    out = {"clave": r["clave"], "nombre": r["perfume"], "marca": r["marca"],
           "concentracion": r["concentracion"] if isinstance(r["concentracion"], str) else None}
    if r.get("clasificacion") == "Inspiración":               # aroma inspirado en otro: nunca se presenta como el original
        out["clasificacion"] = "Inspiración"
        if isinstance(r.get("inspirado_en"), str) and r["inspirado_en"]:
            out["inspirado_en"] = r["inspirado_en"]
    for c in ("categoria", "familia", "duracion", "proyeccion", "publico", "tendencia_olfativa"):
        if isinstance(r.get(c), str) and r[c] and r[c] not in ("No determinada", "Sin clasificar"):
            out[c] = r[c]
    for c in ("acordes", "notas_salida", "notas_corazon", "notas_fondo", "temporadas", "ocasiones"):
        if len(r.get(c) or []):
            out[c] = list(r[c])
    return out


def consultas_perfume(r, d: dict, catalog, key: str) -> None:
    """«¿Complementa mi colección?» y «¿Se parece a alguno que tengo?» para un perfume (solo con clic)."""
    from . import adn
    if not d["coleccion"]:
        st.caption("Agrega perfumes a tu colección para poder compararlos con este.")
        return
    aviso_modo()
    col = adn.resumen_coleccion(d, catalog)
    ficha = ficha_ia(r)
    nombre_de = lambda k: next((p["nombre"] for p in col["perfumes"] if p["clave"] == k), k)       # noqa: E731
    for preg, etiqueta in (("complementa", "¿Complementa mi colección?"), ("parecido", "¿Se parece a alguno que tengo?")):
        h = ia.huella(preg, ficha, col)
        k = f"{key}_{preg}"
        c1, _ = st.columns([2, 3])
        if c1.button(etiqueta, key=f"{k}_go", width="stretch"):
            ejecutar(k, lambda: ia.consultar_perfume(preg, ficha, col))
        res = guardado(k, f"{preg}:{r['clave']}", h)
        if res:
            with st.container(border=True):
                render_consulta(res, nombre_de)
                if res.origen != "simulado" and st.button("Actualizar análisis", key=f"{k}_re", icon=":material/refresh:"):
                    ejecutar(k, lambda: ia.consultar_perfume(preg, ficha, col, forzar=True))
                    st.rerun()
