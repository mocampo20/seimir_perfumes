"""Componentes de Streamlit para acciones personales (colección, deseos, compras)."""
from __future__ import annotations

import uuid
from datetime import date

import streamlit as st

from . import data, formulario, personal, theme, ui_distribuidores as ui_dist, usuario

ss = st.session_state


# ------------------------------------------------------------------ utilidades
def fecha_txt(iso: str | None) -> str:
    return "Fecha no registrada" if not iso else date.fromisoformat(iso).strftime("%d/%m/%Y")


def ml_txt(ml) -> str:
    return f"{int(ml)} ml" if ml else "Tamaño no registrado"


def mxn(x) -> str:
    return f"${x:,.2f} MXN"


def _ayuda_tamanos(tams: list[int]) -> str:
    return ("Tamaños conocidos: " + ", ".join(f"{t} ml" for t in tams) + ".") if tams else "Tamaño de la botella en mililitros."


def tamanos(r) -> list[int]:
    return [int(x.split()[0]) for x in (r["presentaciones"] or "").split(",") if x.strip()]


def aviso(msg: str) -> None:
    """Mensaje que sobrevive al rerun posterior a una acción."""
    ss["_aviso"] = msg


def mostrar_aviso() -> None:
    if msg := ss.pop("_aviso", None):
        st.toast(msg, icon=":material/check_circle:")


def tras(fn, msg, *a, **kw):
    """Callback de botón: ejecuta la acción personal y deja un aviso."""
    fn(*a, **kw)
    aviso(msg)


def _fav(k: str):
    nuevo = personal.toggle_favorito(k)
    aviso("Agregado a favoritos." if nuevo else "Quitado de favoritos.")


def _deseo(k: str, quitar: bool):
    if quitar:
        personal.quitar_deseo(k)
        aviso("Quitado de tu lista de deseos.")
    else:
        personal.agregar_deseo(k)
        aviso("Agregado a tu lista de deseos.")


def _lo_tengo(k: str):
    personal.agregar_botella(k)
    aviso("Agregado a tu colección. No se registró ningún gasto.")


def _abrir_compra(k: str):
    ss["perfume_sel"] = k
    ss["abrir_compra"] = True


# ------------------------------------------------------------------ acciones en tarjetas
def acciones_card(r, d: dict, pref: str) -> None:
    """Menú de acciones personales de una tarjeta del catálogo."""
    k, est = r["clave"], personal.estado(d, r["clave"])
    with st.popover("Acciones", icon=":material/more_horiz:", width="stretch"):
        if est["botellas"]:
            st.caption(f"Ya tienes {est['botellas']} botella(s). Agrega más desde el detalle.")
        else:
            st.button("Lo tengo", key=f"{pref}_lt_{k}", icon=":material/inventory_2:", width="stretch", on_click=_lo_tengo, args=(k,))
        st.button("Quitar de deseos" if est["deseo"] else "Lo quiero", key=f"{pref}_lq_{k}", icon=":material/bookmark:",
                  width="stretch", on_click=_deseo, args=(k, est["deseo"]))
        st.button("Quitar favorito" if est["favorito"] else "Favorito", key=f"{pref}_fv_{k}", icon=":material/star:",
                  width="stretch", on_click=_fav, args=(k,))
        st.button("Registrar compra", key=f"{pref}_rc_{k}", icon=":material/shopping_bag:", width="stretch",
                  on_click=_abrir_compra, args=(k,))


# ------------------------------------------------------------------ formularios
def form_compra(r, key: str, fin=None) -> None:
    """Registro de compra. El token por formulario evita duplicados si Streamlit repite el envío."""
    k = r["clave"]
    tok = ss.setdefault(f"tok_{key}", uuid.uuid4().hex)
    tams = tamanos(r)
    with st.form(key, clear_on_submit=True, border=False):
        a, b, c = st.columns(3)
        fecha = a.date_input("Fecha de compra", value=date.today(), max_value=date.today(), format="DD/MM/YYYY")
        sel_t, nuevo_t = ui_dist.selector_tienda(b, key)
        ml = c.number_input("Tamaño (ml)", min_value=1, max_value=1000, value=None, step=5,
                            placeholder=f"Ej. {tams[0] if tams else 100}", help=_ayuda_tamanos(tams))
        d1, d2 = st.columns(2)
        cant = d1.number_input("Cantidad", min_value=1, max_value=20, value=None, step=1, placeholder="1")
        total = d2.number_input("Total pagado (MXN)", min_value=0.0, value=None, step=50.0, format="%.2f",
                                placeholder="Ej. 2500.50", help="Escribe el monto con punto decimal. 0 solo si de verdad no pagaste nada.")
        notas = st.text_input("Notas (opcional)")
        if st.form_submit_button("Registrar compra", type="primary"):
            tienda, did = ui_dist.tienda_final(sel_t, nuevo_t)
            if err := personal.validar_compra(tienda, ml, cant or 1, total, fecha):
                ok, msg = False, err                                            # nada se crea si la compra es inválida
            else:
                ok, msg = personal.registrar_compra(k, fecha, tienda, ml, cant or 1, total, notas, token=tok, distribuidor_id=ui_dist.asegurar(tienda, did))
            if ok:
                ss.pop(f"tok_{key}", None)
                if fin and (err := fin()):
                    st.error(err)
                    return
                aviso("Compra registrada: botella(s) agregadas a tu colección.")
                st.rerun()
            elif "ya estaba" in msg:
                st.rerun()
            else:
                st.error(msg)


def form_botella(r, key: str, fin=None) -> None:
    """Agrega una botella sin gasto (ya la tenía / regalo)."""
    tok = ss.setdefault(f"tok_{key}", uuid.uuid4().hex)
    tams = tamanos(r)
    with st.form(key, clear_on_submit=True, border=False):
        a, b, c = st.columns(3)
        tipo = a.selectbox("Tipo de adquisición", personal.TIPOS_SIN_COSTO)
        ml = b.number_input("Tamaño (ml, opcional)", min_value=1, max_value=1000, value=None, step=5,
                            placeholder="No lo sé", help=_ayuda_tamanos(tams))
        fecha = c.date_input("Fecha (opcional)", value=None, max_value=date.today(), format="DD/MM/YYYY")
        notas = st.text_input("Notas (opcional)")
        st.caption("No se crea ningún gasto: el costo queda como «no registrado».")
        if st.form_submit_button("Agregar a mi colección", type="primary"):
            personal.agregar_botella(r["clave"], tipo, ml, fecha, notas, token=tok)
            ss.pop(f"tok_{key}", None)
            if fin and (err := fin()):
                st.error(err)
                return
            aviso("Botella agregada a tu colección.")
            st.rerun()


def form_costo(b: dict, key: str) -> None:
    """Registra el costo de una botella existente sin compra (no crea botellas nuevas)."""
    tok = ss.setdefault(f"tok_{key}", uuid.uuid4().hex)
    with st.form(key, clear_on_submit=True, border=False):
        a, c = st.columns(2)
        fecha = a.date_input("Fecha de compra", value=date.fromisoformat(b["fecha"]) if b["fecha"] else date.today(),
                             max_value=date.today(), format="DD/MM/YYYY")
        sel_t, nuevo_t = ui_dist.selector_tienda(c, key)
        d1, d2 = st.columns(2)
        ml = d1.number_input("Tamaño (ml)", min_value=1, max_value=1000, value=None, step=5,
                             placeholder=f"{b['ml']} ml (actual)" if b["ml"] else "Ej. 100")
        total = d2.number_input("Total pagado (MXN)", min_value=0.0, value=None, step=50.0, format="%.2f",
                                placeholder="Ej. 2500.50", help="0 solo si de verdad no pagaste nada.")
        notas = st.text_input("Notas (opcional)")
        if st.form_submit_button("Registrar costo de adquisición", type="primary"):
            tienda, did = ui_dist.tienda_final(sel_t, nuevo_t)
            if err := personal.validar_compra(tienda, ml or b["ml"], 1, total, fecha):
                ok, msg = False, err
            else:
                ok, msg = personal.registrar_costo(b["id"], fecha, tienda, ml or b["ml"], total, notas, token=tok, distribuidor_id=ui_dist.asegurar(tienda, did))
            if ok or "ya estaba" in msg:
                ss.pop(f"tok_{key}", None)
                aviso("Costo registrado en tu historial de compras.")
                st.rerun()
            else:
                st.error(msg)


def form_valoracion(k: str, est: dict) -> None:
    with st.form(f"val_{k}", border=False):
        e = st.radio("Mi valoración", [0, 1, 2, 3, 4, 5], index=est["estrellas"] or 0, horizontal=True,
                     format_func=lambda n: "Sin valorar" if n == 0 else "★" * n)
        com = st.text_area("Comentario personal (opcional)", est["comentario"], height=80)
        if st.form_submit_button("Guardar valoración", type="primary"):
            personal.valorar(k, e, com)
            aviso("Valoración guardada.")
            st.rerun()


# ------------------------------------------------------------------ panel del detalle
def panel_detalle(r, d: dict) -> None:
    k, est = r["clave"], personal.estado(d, r["clave"])
    abrir = ss.pop("abrir_compra", False)
    st.markdown(f"<div class='sp-lbl'>Mi estado</div>{theme.estado_chips(est)}", unsafe_allow_html=True)
    b = st.columns(4)
    b[0].button("Lo tengo" if not est["botellas"] else "Ya en colección", key=f"d_lt_{k}", icon=":material/inventory_2:",
                width="stretch", type="primary" if not est["botellas"] else "secondary", disabled=bool(est["botellas"]),
                on_click=_lo_tengo, args=(k,))
    b[1].button("Quitar de deseos" if est["deseo"] else "Lo quiero", key=f"d_lq_{k}", icon=":material/bookmark:",
                width="stretch", on_click=_deseo, args=(k, est["deseo"]))
    b[2].button("Quitar favorito" if est["favorito"] else "Favorito", key=f"d_fv_{k}", icon=":material/star:",
                width="stretch", on_click=_fav, args=(k,))
    b[3].button("Registrar compra", key=f"d_rc_{k}", icon=":material/shopping_bag:", width="stretch", type="primary",
                on_click=_abrir_compra, args=(k,))
    with st.expander("Registrar compra", expanded=abrir, icon=":material/shopping_bag:"):
        form_compra(r, f"compra_{k}")
    with st.expander("Agregar botella que ya tengo o me regalaron", icon=":material/inventory_2:"):
        form_botella(r, f"botella_{k}")
    with st.expander("Mi valoración y comentarios", icon=":material/star:"):
        form_valoracion(k, est)
    bs = personal.botellas(d, k)
    if bs:
        st.markdown("<div class='sp-lbl'>Mis botellas</div>", unsafe_allow_html=True)
        for x in bs:
            tx, bt = st.columns([3, 2], vertical_alignment="center")
            tx.markdown(f"<div class='sp-line'><b>{ml_txt(x['ml'])}</b> · {x['tipo']} · {fecha_txt(x['fecha'])}</div>", unsafe_allow_html=True)
            quitar_botella_ui(x, f"det_{k}", bt)


def fila_catalogo(catalog, k: str):
    """Fila del catálogo para la clave; si la variante ya no existe, una ficha mínima (nunca se pierde el registro)."""
    m = catalog[catalog["clave"] == k]
    if len(m):
        return m.iloc[0]
    import pandas as pd
    marca, perfume, conc = (k.split(" | ") + ["", "", ""])[:3]
    return pd.Series({"clave": k, "perfume": perfume or k, "marca": marca, "concentracion": conc or None,
                      "categoria": "Sin clasificar", "presentaciones": "", "imagen": None, "ofertas": 0,
                      "precio_min": float("nan")})


def ir_detalle(k: str, abrir_compra: bool = False) -> None:
    """Abre el detalle del perfume en el catálogo (desde otra página)."""
    ss["perfume_sel"] = k
    if abrir_compra:
        ss["abrir_compra"] = True
    st.switch_page("views/catalogo.py")


# ------------------------------------------------------------------ importación inicial, selector y acciones rápidas
def _importar(claves: list, key_conf: str) -> None:
    ok, n = personal.importar_deseos_iniciales(claves)
    ss[key_conf] = False
    aviso(f"Se importaron {n} perfumes a tu lista de deseos." if ok else "La lista inicial ya había sido importada.")


def panel_importar(catalog, d: dict, pref: str) -> None:
    """Importación única de la lista inicial (Excel). Solo se muestra mientras no se haya completado."""
    if d.get("importacion_inicial"):
        return
    claves = list(catalog.loc[catalog["origen"] == "Importado", "clave"])
    n = len(personal.pendientes_importacion(d, claves))
    with st.container(border=True):
        st.markdown(theme.card_title("Importar mi lista de deseos"), unsafe_allow_html=True)
        st.write(f"El Excel original es tu lista de deseos inicial. Se agregarán **{n}** perfumes con prioridad Media "
                 "y sin precio objetivo.")
        st.caption("Se omiten los que ya están en tu lista o en tu colección. No crea compras, gastos, favoritos ni "
                   "botellas. Es una importación única: lo que compres o quites después no se vuelve a agregar.")
        conf = st.checkbox("Confirmo que quiero importar mi lista de deseos inicial", key=f"{pref}_conf")
        st.button("Importar mi lista de deseos", key=f"{pref}_imp", type="primary", icon=":material/upload:",
                  disabled=not conf, on_click=_importar, args=(claves, f"{pref}_conf"))


def selector(catalog, key: str, etiqueta: str = "Perfume del catálogo") -> str | None:
    """Selector con búsqueda sobre todo el catálogo (importado y agregado por ti)."""
    c = (catalog if "archivado" not in catalog else catalog[~catalog["archivado"]]).sort_values(["marca", "perfume"])
    return st.selectbox(etiqueta, c["clave"], index=None, key=key, format_func=data.etiqueta,
                        placeholder="Escribe el nombre o la marca para buscar…")


def _fin(pref: str, nuevo: dict | None, catalog):
    """Crea el perfume nuevo (si aplica) con la lógica existente y reinicia el selector. Devuelve error o None."""
    err = None
    if nuevo:
        ok, res = usuario.agregar_perfume(nuevo["nombre"], nuevo["marca"], nuevo["conc"], nuevo["tallas"], catalog)
        if not ok and "Ya existe" not in res:
            err = res
        elif ok:
            if nuevo["categoria"] != "Sin clasificar":
                usuario.guardar_meta(res, {"categoria": nuevo["categoria"]})
            if nuevo["foto"] is not None:
                good, msg = usuario.guardar_imagen(res, nuevo["foto"].name, nuevo["foto"].getvalue())
                if not good:
                    aviso(f"El perfume se guardó, pero la imagen no: {msg}")
    if not err:
        ss[f"_n_{pref}"] = ss.get(f"_n_{pref}", 0) + 1       # limpia el selector en el siguiente rerun
    return err


def elegir_perfume(catalog, pref: str) -> dict:
    """Elegir un perfume del catálogo o registrar uno nuevo (solo nombre y marca obligatorios).

    Devuelve {"clave", "row", "fin"}: `fin()` crea el perfume nuevo (si aplica) y debe llamarse
    SOLO cuando la acción final (colección, deseo o compra) ya se completó.
    """
    n = ss.get(f"_n_{pref}", 0)
    modo = st.radio("Perfume", ["Elegir del catálogo", "Registrar perfume nuevo"], horizontal=True,
                    key=f"{pref}_modo_{n}", label_visibility="collapsed")
    if modo == "Elegir del catálogo":
        k = selector(catalog, f"{pref}_sel_{n}")
        return {"clave": k, "row": fila_catalogo(catalog, k) if k else None, "fin": lambda: _fin(pref, None, catalog)}
    a, b, c = st.columns(3)
    nombre = a.text_input("Nombre *", key=f"{pref}_nom_{n}").strip()
    marca = b.text_input("Marca *", key=f"{pref}_mar_{n}").strip()
    conc = c.selectbox("Concentración", formulario.CONCENTRACIONES, key=f"{pref}_con_{n}")
    conc = None if conc == formulario.NA else conc
    with st.expander("Más datos opcionales (categoría, tamaño y foto)"):
        d1, d2 = st.columns(2)
        categoria = d1.selectbox("Categoría", data.CATEGORIAS, index=data.CATEGORIAS.index("Sin clasificar"), key=f"{pref}_cat_{n}")
        ml = d2.number_input("Tamaño (ml, opcional)", min_value=1, max_value=1000, value=None, step=5, key=f"{pref}_ml_{n}")
        foto = st.file_uploader("Foto (JPG, PNG o WEBP, máx. 3 MB)", type=["jpg", "jpeg", "png", "webp"], key=f"{pref}_img_{n}")
    if not nombre or not marca:
        st.caption("Escribe al menos el nombre y la marca. El resto puedes completarlo después en el detalle del perfume.")
        return {"clave": None, "row": None, "fin": lambda: None}
    existe = catalog[[usuario.norm(m) == usuario.norm(marca) and usuario.norm(p) == usuario.norm(nombre)
                      and usuario.norm(cc) == usuario.norm(conc)
                      for m, p, cc in zip(catalog["marca"], catalog["perfume"], catalog["concentracion"].fillna(""))]]
    if len(existe):
        st.info("Ese perfume ya existe en el catálogo: se usará el existente, sin duplicarlo.")
        k = existe.iloc[0]["clave"]
        return {"clave": k, "row": existe.iloc[0], "fin": lambda: _fin(pref, None, catalog)}
    import pandas as pd
    k = data.clave(nombre, marca, conc)
    row = pd.Series({"clave": k, "perfume": nombre, "marca": marca, "concentracion": conc, "categoria": categoria,
                     "presentaciones": f"{ml} ml" if ml else "", "imagen": None, "ofertas": 0, "precio_min": float("nan")})
    nuevo = {"nombre": nombre, "marca": marca, "conc": conc, "tallas": [ml] if ml else [], "categoria": categoria, "foto": foto}
    return {"clave": k, "row": row, "fin": lambda: _fin(pref, nuevo, catalog)}


def _cabecera(r, nota: str = "") -> None:
    st.markdown(f"**{r['perfume']}** · {r['marca']}")
    if nota:
        st.caption(nota)


def _cancelar(key: str) -> None:
    if st.button("Cancelar", key=f"x_{key}", width="stretch"):
        st.rerun()                                    # un rerun completo cierra el diálogo


@st.dialog("Registrar compra")
def dlg_compra(r, key: str, fin=None, nota: str = "") -> None:
    _cabecera(r, nota or "Agrega botella(s) nuevas a tu colección y registra su gasto.")
    form_compra(r, key, fin)
    _cancelar(key)


@st.dialog("Agregar a mi colección")
def dlg_botella(r, key: str, fin=None) -> None:
    _cabecera(r, "Para algo que ya tenías o te regalaron. No crea ningún gasto.")
    form_botella(r, key, fin)
    _cancelar(key)


@st.dialog("Registrar costo de adquisición")
def dlg_costo(r, bs: list, key: str) -> None:
    _cabecera(r, "Para una botella que ya tienes y aún no tiene costo. No agrega otra botella.")
    bid = st.selectbox("Botella", [b["id"] for b in bs], key=f"{key}_sel", format_func=lambda x: _rotulo(bs, x))
    form_costo(next(b for b in bs if b["id"] == bid), f"co_{bid}")
    _cancelar(key)


def _rotulo(bs: list, bid: str) -> str:
    b = next(b for b in bs if b["id"] == bid)
    return f"{ml_txt(b['ml'])} · {b['tipo']} · {fecha_txt(b['fecha'])}"


def _pedir_quitar(pk: str) -> None:
    ss[pk] = True


def _no_quitar(pk: str) -> None:
    ss.pop(pk, None)


def quitar_botella_ui(b: dict, key: str, col=None) -> None:
    """Botón VISIBLE «Quitar de mi colección» (en `col`, junto a la botella, si se da) y confirmación en dos pasos.

    Lo usan la ficha del perfume («Mis botellas») y «Editar botellas» de Mi colección. Solo quita esa botella (`personal.quitar_botella`).
    """
    pk = f"qpend_{key}_{b['id']}"
    (col or st).button("Quitar de mi colección", key=f"qb_{key}_{b['id']}", icon=":material/delete:", width="stretch",
                       on_click=_pedir_quitar, args=(pk,))
    if not ss.get(pk):
        return
    with st.container(border=True):
        st.markdown(f"**¿Quitar esta botella de tu colección?** {ml_txt(b['ml'])} · {b['tipo']} · {fecha_txt(b['fecha'])}")
        st.caption("Se conservan el perfume en el catálogo, tu lista de deseos, favoritos, valoración, investigación e imágenes."
                   + (" Viene de una compra: NO se cancela la compra ni se borra el gasto registrado (para corregir un gasto usa «Historial de compras»)."
                      if b["compra_id"] else ""))
        c1, c2 = st.columns(2)
        if c1.button("Sí, quitar esta botella", key=f"qy_{key}_{b['id']}", type="primary", icon=":material/delete:", width="stretch"):
            personal.quitar_botella(b["id"])
            ss.pop(pk, None)
            aviso("Botella quitada de tu colección.")
            st.rerun()
        c2.button("Cancelar", key=f"qn_{key}_{b['id']}", width="stretch", on_click=_no_quitar, args=(pk,))


@st.dialog("Editar botellas")
def dlg_botellas(r, bs: list, key: str) -> None:
    _cabecera(r)
    bid = st.selectbox("Botella", [b["id"] for b in bs], key=f"{key}_sel", format_func=lambda x: _rotulo(bs, x))
    b = next(b for b in bs if b["id"] == bid)
    with st.form(f"eb_{bid}", border=False):
        ml = st.number_input("Tamaño (ml, 0 = no lo sé)", 0, 1000, b["ml"] or 0, step=5)
        fecha = st.date_input("Fecha (opcional)", value=date.fromisoformat(b["fecha"]) if b["fecha"] else None,
                              max_value=date.today(), format="DD/MM/YYYY")
        tipo = None if b["compra_id"] else st.selectbox(
            "Tipo", personal.TIPOS_SIN_COSTO, index=personal.TIPOS_SIN_COSTO.index(b["tipo"]))
        notas = st.text_input("Notas", b["notas"])
        if st.form_submit_button("Guardar cambios", type="primary"):
            personal.editar_botella(bid, ml, fecha, notas, tipo)
            aviso("Botella actualizada.")
            st.rerun()
    quitar_botella_ui(b, f"dlg_{key}")
    _cancelar(key)


def acciones_coleccion(catalog) -> None:
    """Agregar a la colección o registrar una compra de cualquier perfume, nuevo o del catálogo."""
    with st.container(border=True):
        st.markdown(theme.card_title("Agregar a mi colección"), unsafe_allow_html=True)
        sel = elegir_perfume(catalog, "col")
        k, r = sel["clave"], sel["row"]
        a, b, c = st.columns(3, vertical_alignment="center")
        quiere_bot = a.button("Agregar a mi colección", icon=":material/inventory_2:", width="stretch", type="primary", key="col_go_b")
        quiere_cmp = b.button("Registrar compra", icon=":material/shopping_bag:", width="stretch", key="col_go_c")
        c.page_link("views/agregar.py", label="Agregar perfume nuevo", icon=":material/add_circle:")
        if quiere_bot or quiere_cmp:
            if not k:
                st.warning("Primero elige un perfume del catálogo o registra uno nuevo (nombre y marca).")
            elif quiere_bot:
                dlg_botella(r, f"cb_{k}", sel["fin"])
            else:
                dlg_compra(r, f"cc_{k}", sel["fin"])


def gestion_compras(catalog, compras: list[dict], pref: str) -> None:
    """Tabla de compras con corrección y cancelación (mismas reglas de negocio en cualquier página)."""
    import pandas as pd

    def nombre(c):
        r = fila_catalogo(catalog, c["clave"])
        return f"{r['perfume']} — {r['marca']}"

    tabla = pd.DataFrame([{"Fecha": fecha_txt(c["fecha"]), "Perfume": nombre(c), "Tienda": c["tienda"],
                           "Presentación": ml_txt(c["ml"]), "Cantidad": c["cantidad"], "Total pagado": c["total"],
                           "Notas": c["notas"]} for c in compras])
    st.dataframe(tabla, hide_index=True, width="stretch",
                 column_config={"Total pagado": st.column_config.NumberColumn(format="$%.2f MXN")})
    with st.expander("Corregir o cancelar una compra", icon=":material/edit_note:"):
        cid = st.selectbox("Compra", [c["id"] for c in compras], key=f"{pref}_sel", format_func=lambda x: next(
            f"{fecha_txt(c['fecha'])} · {nombre(c)} · {mxn(c['total'])}" for c in compras if c["id"] == x))
        c = next(c for c in compras if c["id"] == cid)
        with st.form(f"{pref}_ec_{cid}", border=False):
            a, b, e = st.columns(3)
            fecha = a.date_input("Fecha", value=date.fromisoformat(c["fecha"]), max_value=date.today(), format="DD/MM/YYYY")
            sel_t, nuevo_t = ui_dist.selector_tienda(b, f"{pref}_ec_{cid}", c["tienda"])
            ml = e.number_input("Tamaño (ml)", 0, 1000, c["ml"] or 0, step=5)
            f1, f2 = st.columns(2)
            cant = f1.number_input("Cantidad", 1, 20, c["cantidad"], disabled=bool(c.get("solo_costo")))
            total = f2.number_input("Total pagado (MXN)", min_value=0.0, value=float(c["total"]), step=50.0, format="%.2f")
            notas = st.text_input("Notas", c["notas"])
            st.caption("Al cambiar fecha, tamaño o cantidad se actualizan las botellas vinculadas a esta compra.")
            if st.form_submit_button("Guardar corrección", type="primary"):
                tienda, did = ui_dist.tienda_final(sel_t, nuevo_t)
                if personal.validar_compra(tienda, ml, cant, total, fecha):
                    ok, msg = personal.editar_compra(cid, fecha, tienda, ml, cant, total, notas)           # devuelve el mismo error
                else:
                    ok, msg = personal.editar_compra(cid, fecha, tienda, ml, cant, total, notas, distribuidor_id=ui_dist.asegurar(tienda, did))
                if ok:
                    aviso("Compra corregida.")
                    st.rerun()
                else:
                    st.error(msg)
        st.divider()
        conf = st.checkbox("Confirmo que quiero cancelar esta compra: se borrará del historial y se quitarán "
                           "las botellas que sigan vinculadas a ella.", key=f"{pref}_cf_{cid}")
        st.button("Cancelar compra", key=f"{pref}_dc_{cid}", icon=":material/delete:", disabled=not conf,
                  on_click=tras, args=(personal.eliminar_compra, "Compra cancelada.", cid))
