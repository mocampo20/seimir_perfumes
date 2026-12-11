from pathlib import Path

import streamlit as st

from scentpilot import theme

st.set_page_config(page_title="ScentPilot AI", page_icon=":material/water_drop:", layout="wide")
theme.inject()
st.logo(str(Path(__file__).parent / "assets" / "brand" / "logo.svg"), size="large")


def soon(titulo, desc, inc="Incremento 3"):
    def _p():
        theme.soon(titulo, desc, inc)
    return _p


def page(fn, titulo, icono, path):
    return st.Page(fn, title=titulo, icon=f":material/{icono}:", url_path=path)


nav = st.navigation({
    "": [st.Page("views/dashboard.py", title="Inicio", icon=":material/home:", default=True)],
    "Mi colección": [
        st.Page("views/catalogo.py", title="Catálogo de perfumes", icon=":material/menu_book:"),
        page(soon("Mi colección (Lo tengo)", "Todos los perfumes que ya tienes."), "Mi colección (Lo tengo)", "inventory_2", "coleccion"),
        page(soon("Lista de deseos (Por comprar)", "Perfumes que te gustaría adquirir."), "Lista de deseos (Por comprar)", "favorite", "deseos"),
    ],
    "Descubrimiento": [
        page(soon("Descubrir perfumes", "Explora aromas nuevos.", "Incremento 5"), "Descubrir perfumes", "explore", "descubrir"),
        page(soon("Mi ADN olfativo", "Tu huella olfativa.", "Incremento 5"), "Mi ADN olfativo", "fingerprint", "adn"),
        page(soon("Recomendador IA", "Sugerencias según tus gustos y presupuesto.", "Incremento 7"), "Recomendador IA", "auto_awesome", "ia"),
    ],
    "Compras y finanzas": [
        st.Page("views/comparador.py", title="Comparador de precios", icon=":material/shopping_cart:"),
        page(soon("Alertas de ofertas", "Avisos cuando baje el precio de tus perfumes.", "Incremento 6"), "Alertas de ofertas", "notifications", "alertas"),
        page(soon("Mis gastos", "Controla cuánto inviertes en tu colección.", "Incremento 4"), "Mis gastos", "payments", "gastos"),
        page(soon("Presupuestos", "Define y sigue tus presupuestos.", "Incremento 4"), "Presupuestos", "savings", "presupuestos"),
        page(soon("Estadísticas", "Tendencias de tu colección.", "Incremento 4"), "Estadísticas", "bar_chart", "estadisticas"),
    ],
    "Sistema": [page(soon("Configuración", "Preferencias de la app.", "Incremento 3"), "Configuración", "settings", "config")],
})
nav.run()
