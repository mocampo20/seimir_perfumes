import streamlit as st

from . import data, demo, precios, usuario


@st.cache_data(show_spinner=False)
def _load(user_version: tuple):
    """Lee los JSON locales de data/mock (no el Excel). Se recarga si cambian las categorías editadas."""
    offers, catalog = data.load_mock()
    catalog = usuario.aplicar(catalog)
    offers = precios.aplicar(offers, catalog)              # + precios manuales/correcciones (data/user); no toca el Excel ni data/mock
    return offers, precios.actualizar_catalogo(catalog, offers)


def get_all():
    """Ofertas, catálogo (con categorías editables) y datos simulados de demostración."""
    offers, catalog = _load(usuario.version())
    return offers, catalog, demo.build_demo(catalog[catalog["ofertas"] > 0])
