from pathlib import Path

import streamlit as st

from scentpilot import theme

st.set_page_config(page_title="ScentPilot AI", page_icon=":material/water_drop:", layout="wide")
theme.inject()
st.logo(str(Path(__file__).parent / "assets" / "brand" / "logo.svg"), size="large")


nav = st.navigation({
    "": [st.Page("views/dashboard.py", title="Inicio", icon=":material/home:", default=True)],
    "Mi colección": [
        st.Page("views/catalogo.py", title="Catálogo de perfumes", icon=":material/menu_book:"),
        st.Page("views/agregar.py", title="Agregar perfume", icon=":material/add_circle:"),
        st.Page("views/coleccion.py", title="Mi colección (Lo tengo)", icon=":material/inventory_2:", url_path="coleccion"),
        st.Page("views/deseos.py", title="Lista de deseos (Por comprar)", icon=":material/favorite:", url_path="deseos"),
    ],
    "Descubrimiento": [
        st.Page("views/comparar_aromas.py", title="Comparar perfumes", icon=":material/compare_arrows:"),
        st.Page("views/descubrir.py", title="Descubrir perfumes", icon=":material/explore:", url_path="descubrir"),
        st.Page("views/adn.py", title="Mi ADN olfativo", icon=":material/fingerprint:", url_path="adn"),
        st.Page("views/asesor.py", title="Recomendador IA", icon=":material/auto_awesome:", url_path="ia"),
    ],
    "Compras y finanzas": [
        st.Page("views/precios.py", title="Precios de referencia", icon=":material/sell:", url_path="precios"),
        st.Page("views/distribuidores.py", title="Mis distribuidores", icon=":material/storefront:", url_path="distribuidores"),
        st.Page("views/gastos.py", title="Mis gastos", icon=":material/payments:", url_path="gastos"),
        st.Page("views/presupuestos.py", title="Presupuestos", icon=":material/savings:", url_path="presupuestos"),
        st.Page("views/estadisticas.py", title="Estadísticas", icon=":material/bar_chart:", url_path="estadisticas"),
    ],
    "Sistema": [st.Page("views/configuracion.py", title="Configuración", icon=":material/settings:", url_path="config")],
})
nav.run()
