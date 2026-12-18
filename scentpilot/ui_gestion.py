"""Interfaz de gestión del catálogo: eliminar perfumes propios, archivar y restaurar importados."""
from __future__ import annotations

import streamlit as st

from . import gestion, ui_personal as ui
from .ui_ia import esc

ss = st.session_state


def _tras_cambio(msg: str, volver: bool) -> None:
    st.cache_data.clear()                         # el catálogo en caché se recalcula con los archivos cambiados
    if volver:
        ss.pop("perfume_sel", None)
    ui.aviso(msg)
    st.rerun()


def panel_gestion(k: str, catalog, propio: bool, archivado: bool, key: str) -> None:
    """Acción de gestión del perfume abierto, siempre con vista previa, confirmación y respaldo."""
    if archivado:
        with st.expander("Restaurar perfume", icon=":material/unarchive:"):
            st.caption("Este perfume está archivado: no aparece en el catálogo, selectores ni comparaciones. "
                       "Restaurarlo lo devuelve tal cual estaba.")
            ok = st.checkbox("Confirmo restaurar este perfume (con respaldo previo).", key=f"{key}_rs_ok")
            if st.button("Restaurar perfume", key=f"{key}_rs", type="primary", disabled=not ok):
                try:
                    r = gestion.restaurar(k, True)
                except gestion.ErrorGestion as e:
                    st.error(str(e))
                else:
                    _tras_cambio("Perfume restaurado. Respaldo en " + r["respaldo"] + ".", False)
        return
    if propio:
        with st.expander("Eliminar del catálogo", icon=":material/delete:"):
            plan = gestion.plan_eliminar(k, catalog)
            if plan["error"]:
                st.info(plan["error"])
                return
            st.write("Este perfume (agregado por ti) no tiene colección, deseos, compras, favoritos, valoraciones ni información "
                     "asociadas. Se quitará de tu catálogo local; los datos importados no se tocan.")
            ok = st.checkbox("Confirmo eliminar este perfume. Se hará un respaldo de data/user antes.", key=f"{key}_el_ok")
            if st.button("Eliminar del catálogo", key=f"{key}_el", type="primary", disabled=not ok):
                try:
                    r = gestion.eliminar(k, catalog, True)
                except gestion.ErrorGestion as e:
                    st.error(str(e))
                else:
                    _tras_cambio("Perfume eliminado. Respaldo en " + r["respaldo"] + ".", True)
        return
    with st.expander("Archivar perfume", icon=":material/archive:"):
        plan = gestion.plan_archivar(k, catalog)
        if plan["error"]:
            st.info(plan["error"])
            return
        st.write(f"Se ocultará del catálogo, los selectores y las comparaciones. Los datos importados (Excel y {plan['ofertas']} oferta(s)) "
                 "no se modifican y puedes restaurarlo cuando quieras.")
        if plan["personal"]:
            st.warning("Tus registros NO se borran ni se mueven; seguirán en tus listas: " + esc("; ".join(plan["personal"])) + ".")
        ok = st.checkbox("Confirmo archivar este perfume. Se hará un respaldo de data/user antes.", key=f"{key}_ar_ok")
        if st.button("Archivar perfume", key=f"{key}_ar", type="primary", disabled=not ok):
            try:
                r = gestion.archivar(k, catalog, True)
            except gestion.ErrorGestion as e:
                st.error(str(e))
            else:
                _tras_cambio("Perfume archivado. Respaldo en " + r["respaldo"] + ".", True)
