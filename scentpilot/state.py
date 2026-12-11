import streamlit as st

from . import data, demo


@st.cache_data(show_spinner=False)
def _load(overrides_mtime: float):
    """Lee los JSON locales de data/mock (no el Excel). Se recarga si cambian las categorías editadas."""
    return data.load_mock()


def get_all():
    """Ofertas, catálogo (con categorías editables) y datos simulados de demostración."""
    f = data.OVERRIDES
    offers, catalog = _load(f.stat().st_mtime if f.exists() else 0.0)
    return offers, catalog, demo.build_demo(catalog)
