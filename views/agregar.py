import streamlit as st

from scentpilot import formulario, theme, ui_ia, usuario
from scentpilot.state import get_all

_, catalog, _ = get_all()
theme.header("Agregar perfume", "Registra un perfume que no está en el catálogo importado.")
st.caption("Se guarda solo en tu equipo (data/user). Nombre y marca son obligatorios; el resto es opcional.")

with st.form("nuevo", clear_on_submit=False):
    a, b, c = st.columns(3)
    nombre = a.text_input("Nombre *")
    marca = b.text_input("Marca *")
    conc = c.selectbox("Concentración", formulario.CONCENTRACIONES)
    tam = st.text_input("Tamaños en ml (separados por comas)", placeholder="50, 100")
    meta = formulario.campos_meta({}, "nuevo")
    foto = st.file_uploader("Imagen local (JPG, PNG o WEBP, máx. 3 MB)", type=["jpg", "jpeg", "png", "webp"])
    enviar = st.form_submit_button("Guardar perfume", type="primary")

if enviar:
    tallas = [int(x) for x in usuario.lista(tam) if x.isdigit()]
    ok, res = usuario.agregar_perfume(nombre, marca, None if conc == formulario.NA else conc, tallas, catalog)
    if not ok:
        st.error(res)
    else:
        usuario.guardar_meta(res, meta)
        if foto is not None:
            ok2, msg = usuario.guardar_imagen(res, foto.name, foto.getvalue())
            if not ok2:
                st.warning(f"El perfume se guardó, pero la imagen no: {msg}")
        st.session_state["perfume_sel"] = res
        st.success("Perfume guardado. Búscalo en el catálogo o ábrelo desde allí.")
        st.page_link("views/catalogo.py", label="Ir al catálogo", icon=":material/menu_book:")
        st.session_state["agregar_ultimo"] = {"clave": res, "nombre": nombre.strip(), "marca": marca.strip(),
                                              "conc": None if conc == formulario.NA else conc}

nuevo = st.session_state.get("agregar_ultimo")
if nuevo:
    st.write("")
    with st.expander(f"Investigar con IA: {nuevo['nombre']}", expanded=False, icon=":material/auto_awesome:"):
        existentes = usuario._read(usuario.USER / "metadatos.json", {}).get(nuevo["clave"], {})
        ui_ia.panel_investigar(nuevo["clave"], nuevo["nombre"], nuevo["marca"], nuevo["conc"], existentes, "inv_nuevo", catalog)
    ui_ia.corregir_identidad(nuevo["clave"], catalog, None, "man_nuevo")
