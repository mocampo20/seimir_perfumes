import math

import pandas as pd
import streamlit as st

from scentpilot import data, formulario, personal, precios, theme, ui_chat, ui_gestion, ui_ia, ui_personal, usuario
from scentpilot.data import CATEGORIAS, mxn2
from scentpilot.state import get_all

offers, catalog, _ = get_all()
ss = st.session_state
POR_PAGINA = 24
d = personal.cargar()
ui_personal.mostrar_aviso()


def ir(k):
    ss["perfume_sel"] = k


def volver():
    ss.pop("perfume_sel", None)


def img_de(r):
    return usuario.imagen_uri(r["imagen"]) or theme.placeholder(r["perfume"], r["marca"])


# ------------------------------------------------------------------ detalle
def detalle(k: str):
    r = catalog[catalog["clave"] == k]
    if r.empty:
        volver()
        st.rerun()
    r = r.iloc[0]
    of = offers[offers["clave"] == k].sort_values("precio")
    st.button("← Volver al catálogo", on_click=volver)
    color = theme.CAT_COLOR.get(r["categoria"], "#6B7090")
    a, b = st.columns([2, 3], gap="large")
    a.markdown(f"<img class='sp-hero-img' src=\"{img_de(r)}\" alt=''>", unsafe_allow_html=True)
    with b:
        origen = ("" if r["origen"] == "Importado" else " <span class='sp-tag g'>Agregado por ti</span>") + (
            " <span class='sp-tag'>Archivado</span>" if r["archivado"] else "")
        st.markdown(f"<div class='sp-hero'>{theme.dato(r['perfume'])}</div>"
                    f"<div class='sp-sub'>{theme.dato(r['marca'])}{origen}</div>", unsafe_allow_html=True)
        st.markdown(f"<span class='sp-chip' style='color:{color};border-color:{color}66'>{r['categoria']}</span> "
                    f"<span class='sp-tag'>{theme.dato(r['concentracion']) if pd.notna(r['concentracion']) else 'Concentración no disponible'}</span>"
                    f"<span class='sp-tag'>{theme.dato(r['publico'])}</span>"
                    f"<span class='sp-tag' title='Orientación olfativa percibida'>Tendencia: {theme.dato(r['tendencia_olfativa']) if r['tendencia_olfativa'] else 'No determinada'}</span>",
                    unsafe_allow_html=True)
        st.markdown("<div class='sp-lbl'>Presentaciones conocidas</div>" + theme.tags(
            [x.strip() for x in r["presentaciones"].split(",") if x.strip()], "g"), unsafe_allow_html=True)
        st.markdown(f"<div class='sp-lbl'>Descripción</div><div>{theme.dato(r['descripcion'])}</div>", unsafe_allow_html=True)
        _prov = usuario._read(usuario.USER / "procedencia_importacion.json", {}).get(k)
        if _prov and _prov.get("fuentes"):
            st.caption("Fuentes de tu lista importada (sin verificar; no se abren solas): "
                       + " · ".join(f"{x.get('titulo') + ': ' if x.get('titulo') else ''}`{x['url']}`" for x in _prov["fuentes"]))

    st.write("")
    st.markdown(theme.card_title("Mi colección personal"), unsafe_allow_html=True)
    ui_personal.panel_detalle(r, d)

    ui_ia.corregir_identidad(k, catalog, None, f"man_{k}")
    ui_gestion.panel_gestion(k, catalog, r["origen"] != "Importado", bool(r["archivado"]), f"ges_{k}")
    with st.expander("Investigar con IA", icon=":material/auto_awesome:"):
        existentes = {c: r[c] for c in ui_ia.ETIQ}
        ui_ia.panel_investigar(k, r["perfume"], r["marca"], r["concentracion"] if isinstance(r["concentracion"], str) else None,
                               existentes, f"inv_{k}", catalog)
    with st.expander("Asistente de investigación", icon=":material/forum:"):
        ui_chat.panel_asistente(k, existentes, f"chat_{k}", catalog)
    with st.expander("Análisis con IA frente a mi colección", icon=":material/psychology:"):
        ui_ia.consultas_perfume(r, d, catalog, f"q_{k}")

    st.write("")
    c1, c2 = st.columns(2)
    c1.markdown("<div class='sp-card'>" + theme.card_title("Perfil olfativo") +
                f"<div class='sp-lbl'>Familia olfativa</div>{theme.dato(r['familia'])}"
                f"<div class='sp-lbl'>Acordes principales</div>{theme.tags(r['acordes'])}</div>", unsafe_allow_html=True)
    c2.markdown("<div class='sp-card'>" + theme.card_title("Rendimiento") +
                f"<div class='sp-lbl'>Duración · Proyección</div>{theme.dato(r['duracion'])} · {theme.dato(r['proyeccion'])}"
                f"<div class='sp-lbl'>Temporadas</div>{theme.tags(r['temporadas'], 'g')}"
                f"<div class='sp-lbl'>Ocasiones</div>{theme.tags(r['ocasiones'], 'g')}</div>", unsafe_allow_html=True)
    st.write("")
    n = st.columns(3)
    for col, (tit, campo) in zip(n, [("Notas de salida", "notas_salida"), ("Notas de corazón", "notas_corazon"),
                                     ("Notas de fondo", "notas_fondo")]):
        col.markdown(f"<div class='sp-card'>{theme.card_title(tit)}{theme.tags(r[campo])}</div>", unsafe_allow_html=True)
    st.caption("La información olfativa no viene del Excel: solo aparece lo que tú agregues. Nada se infiere automáticamente.")

    st.write("")
    st.markdown(theme.card_title("Precios de referencia", "imp") if r["origen"] == "Importado" else theme.card_title("Precios de referencia"),
                unsafe_allow_html=True)
    if st.button("Ver y registrar precios de referencia", key=f"vp_{k}", icon=":material/sell:"):
        ss["prec_sel"] = k
        st.switch_page("views/precios.py")
    if len(of):
        t = of.assign(tam=of["ml"].map(lambda x: "No disponible" if pd.isna(x) else f"{int(x)} ml"),
                      fecha=of["fecha_precio"].fillna("Excel (sin fecha)"))[
            ["plataforma", "vendedor", "tam", "precio", "origen_precio", "fecha", "url"]]
        st.dataframe(t, hide_index=True, width="stretch", column_config={
            "plataforma": st.column_config.TextColumn("Tienda", width="medium"),
            "vendedor": st.column_config.TextColumn("Vendedor", width="medium"), "tam": "Tamaño",
            "precio": st.column_config.NumberColumn("Precio de referencia (MXN)", format="$%.2f", width="medium"),
            "origen_precio": st.column_config.TextColumn("Origen", width="small"), "fecha": st.column_config.TextColumn("Fecha", width="small"),
            "url": st.column_config.LinkColumn("Enlace", display_text="Ver oferta")})
        st.caption(f"Menor precio de referencia: {mxn2(of['precio'].min())}. {precios.ROTULO}")
    else:
        st.info("Este perfume no tiene ofertas con precio registradas.")
    for f in r["fichas_sin_precio"]:
        st.markdown(f"- Ficha sin precio en {f['plataforma']}: [ver ficha]({f['url']})")

    with st.expander("Editar información"):
        st.caption("Tus cambios se guardan en data/user y no modifican los datos importados.")
        with st.form(f"ed_{k}"):
            meta = formulario.campos_meta(r.to_dict(), f"ed_{k}")
            foto = st.file_uploader("Imagen local (JPG, PNG o WEBP, máx. 3 MB)", type=["jpg", "jpeg", "png", "webp"], key=f"img_{k}")
            if st.form_submit_button("Guardar cambios", type="primary"):
                usuario.guardar_meta(k, meta)
                if foto is not None:
                    ok, msg = usuario.guardar_imagen(k, foto.name, foto.getvalue())
                    if not ok:
                        st.error(msg)
                        st.stop()
                st.rerun()


if ss.get("perfume_sel"):
    detalle(ss["perfume_sel"])
    st.stop()

# ------------------------------------------------------------------ lista
theme.header("Catálogo de perfumes", "Explora, filtra y conoce nuevos perfumes.")
st.markdown(f"{theme.badge('imp')} &nbsp;<span style='color:#B7B5C9;font-size:.82rem'>Las categorías son provisionales "
            "y puedes corregirlas en cada perfume. Los precios son de referencia importada, no verificados en vivo.</span>",
            unsafe_allow_html=True)
st.write("")

pmin = math.floor(catalog["precio_min"].min())
pmax = math.ceil(catalog["precio_max"].max())
DEFAULTS = {"f_q": "", "f_marcas": [], "f_cat": "Todas", "f_conc": "Todas", "f_pub": "Cualquiera", "f_rango": (pmin, pmax),
            "f_sin": True, "f_orden": "Nombre (A-Z)"}
for k_, v_ in DEFAULTS.items():
    ss.setdefault(k_, v_)


def reset_pag():
    ss["n_cards"] = POR_PAGINA


def limpiar():
    ss.update(DEFAULTS)
    reset_pag()


ss.setdefault("n_cards", POR_PAGINA)
f1, f2, f3 = st.columns([3, 3, 2])
f1.text_input("Buscar", key="f_q", placeholder="Buscar perfume o marca…", label_visibility="collapsed", on_change=reset_pag)
f2.multiselect("Marca", sorted(catalog["marca"].unique()), key="f_marcas", placeholder="Marca", label_visibility="collapsed", on_change=reset_pag)
f3.selectbox("Categoría", ["Todas"] + CATEGORIAS, key="f_cat", label_visibility="collapsed", on_change=reset_pag)
g1, gp, g2, g3, g4 = st.columns([2, 2, 3, 2, 2], vertical_alignment="bottom")
concs = ["Todas"] + sorted(catalog["concentracion"].dropna().unique()) + ["No disponible"]
g1.selectbox("Concentración", concs, key="f_conc", on_change=reset_pag)
gp.selectbox("Público y tendencia", usuario.PUBLICOS, key="f_pub", on_change=reset_pag, help=usuario.AYUDA_PUBLICO)
g2.slider("Rango de precio de referencia (MXN)", pmin, pmax, key="f_rango", on_change=reset_pag)
g3.selectbox("Ordenar por", ["Nombre (A-Z)", "Marca (A-Z)", "Precio: menor a mayor", "Precio: mayor a menor"], key="f_orden")
g4.button("Limpiar filtros", on_click=limpiar, width="stretch")
st.checkbox("Mostrar también perfumes sin precio registrado", key="f_sin", on_change=reset_pag)
ver_arch = st.checkbox("Mostrar perfumes archivados", key="f_arch", on_change=reset_pag)

rango = ss["f_rango"] if tuple(ss["f_rango"]) != (pmin, pmax) else None
v = usuario.filtrar(catalog, ss["f_q"], ss["f_marcas"], ss["f_cat"], ss["f_conc"], rango, ss["f_sin"], archivados=ver_arch, publico=ss["f_pub"])
if not ss["f_sin"] and rango is None:
    v = v[v["precio_min"].notna()]
o = ss["f_orden"]
if o.startswith("Precio"):
    v = v.sort_values("precio_min", ascending="menor a mayor" in o, na_position="last")
else:
    v = v.sort_values("perfume" if o.startswith("Nombre") else "marca", key=lambda s: s.str.lower())

st.markdown(f"**{len(v)}** perfumes coinciden")
if v.empty:
    st.markdown("<div class='sp-card sp-soon'><div style='color:#D4B483;font-size:1.6rem'>◇</div><h3>Sin resultados</h3>"
                "<p style='color:#B7B5C9'>Prueba con otros filtros o usa «Limpiar filtros».</p></div>", unsafe_allow_html=True)
    st.stop()

shown = v.head(ss["n_cards"]).reset_index(drop=True)
for i in range(0, len(shown), 4):
    cols = st.columns(4)
    for col, (_, r) in zip(cols, shown.iloc[i:i + 4].iterrows()):
        with col:
            est = theme.estado_chips(personal.estado(d, r["clave"]))
            st.markdown(theme.perfume_card(r, img=usuario.imagen_uri(r["imagen"]), estado=est), unsafe_allow_html=True)
            st.button("Ver perfume", key=f"ver_{r['clave']}", type="primary", width="stretch", on_click=ir, args=(r["clave"],))
            ui_personal.acciones_card(r, d, "cat")
            st.write("")
if len(v) > len(shown):
    st.caption(f"Mostrando {len(shown)} de {len(v)}")
    st.button("Mostrar más", on_click=lambda: ss.update(n_cards=ss["n_cards"] + POR_PAGINA))
