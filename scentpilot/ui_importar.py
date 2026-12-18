"""Panel «Importar mi colección» (Mi colección): lista de texto o CSV -> vista previa editable -> confirmación -> importación con respaldo."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from . import importacion as imp, personal, theme, usuario

ss = st.session_state
CODIGOS = {"existente": "Coincide con el catálogo", "nuevo": "Nuevo en el catálogo", "posible": "Posible coincidencia",
           "pendiente": "Pendiente", "en_coleccion": "Ya en tu colección", "duplicado": "Duplicado en la lista"}


# columnas opcionales del formato enriquecido (texto tal cual; se validan al evaluar): etiqueta -> clave de `campos`
EXTRA = {"Público": "publico", "Categoría": "categoria", "Familia olfativa": "familia", "Acordes": "acordes", "Notas de salida": "notas_salida",
         "Notas de corazón": "notas_corazon", "Notas de fondo": "notas_fondo", "Duración": "duracion", "Proyección": "proyeccion",
         "Temporadas": "temporadas", "Ocasiones": "ocasiones", "Favorito": "favorito", "Valoración": "valoracion", "Recompra": "recompra",
         "Fuentes": "fuentes"}


def _fmt(v) -> str:
    return "; ".join(map(str, v)) if isinstance(v, list) else str(v)


def _cargar(filas: list[dict]) -> None:
    ss["imp_base"] = filas
    ss["imp_dec"] = {}
    ss.pop("imp_res", None)
    ss.pop("imp_ed", None)


def _origen() -> None:
    modo = st.radio("Origen de la lista", ["Pegar texto", "Subir CSV", "Lista guardada en este equipo", "Pendientes de una importación anterior"],
                    horizontal=True, key="imp_modo")
    st.caption("Una entrada por línea: «Casa – Perfume» (guion o raya). Los encabezados «LISTA PRINCIPAL» e «INSPIRACIÓN» definen la clasificación; "
               "en inspiraciones, lo que va entre paréntesis queda como «inspirado en». También puedes pegar bloques «Campo: valor» separados por una línea en blanco "
               "(Marca, Nombre y opcionales como Público, Notas, Favorito, Valoración, Recompra, Fuentes). En el CSV usa columnas como casa, perfume, concentración, ml, cantidad, clasificación e inspirado en. "
               "Nada se importa hasta que lo confirmes.")
    try:
        if modo == "Pegar texto":
            t = st.text_area("Tu lista", height=160, key="imp_txt", placeholder="LISTA PRINCIPAL\nArmani – Acqua di Giò Profondo\nLattafa – Asad\n\nINSPIRACIÓN\nAromante - Instinto Salvaje (Sauvage)\nFraiche - Santal 33")
            if st.button("Preparar vista previa", key="imp_go_t", type="primary", disabled=not t.strip()):
                _cargar(imp.parsear_texto(t))
        elif modo == "Subir CSV":
            f = st.file_uploader("Archivo CSV", type=["csv", "txt"], key="imp_csv")
            if f is not None and st.button("Preparar vista previa", key="imp_go_c", type="primary"):
                if f.size > 1_000_000:
                    st.error("El archivo supera 1 MB.")
                else:
                    _cargar(imp.parsear_csv(f.getvalue().decode("utf-8-sig", errors="replace")))
        elif modo == "Lista guardada en este equipo":
            nombres = imp.listas_guardadas()
            if not nombres:
                st.info("No hay listas guardadas en la carpeta local de importación.")
            else:
                n = st.selectbox("Lista", nombres, key="imp_lista")
                if st.button("Preparar vista previa", key="imp_go_l", type="primary"):
                    _cargar(imp.parsear_texto(imp.leer_lista(n)))
        else:
            p = imp.leer_pendientes()
            st.caption(f"{len(p)} entrada(s) pendiente(s) guardada(s).")
            if p and st.button("Preparar vista previa", key="imp_go_p", type="primary"):
                _cargar(p)
    except ValueError as e:
        st.error(str(e))


def panel(catalog: pd.DataFrame, d: dict) -> None:
    st.markdown(theme.card_title("Importar mi colección"), unsafe_allow_html=True)
    st.caption("Registra tus botellas como «Ya lo tenía»: no crea compras ni gastos, no usa IA ni internet y no toca tu lista de deseos, "
               "valoraciones ni precios (salvo lo que escribas en el formato enriquecido); un perfume puede estar en tu colección y en tu lista de deseos a la vez (recompra). El tamaño y la fecha desconocidos quedan sin definir.")
    _origen()
    base = ss.get("imp_base")
    if ss.get("imp_res"):
        r = ss["imp_res"]
        st.success(f"Importación lista: {r['botellas']} botella(s) · {r['nuevos']} perfume(s) nuevo(s) en el catálogo · {r['reutilizados']} reutilizado(s). {r.get('metadatos', 0)} con metadatos guardados y {r.get('preferencias', 0)} con preferencias (favorito, valoración o recompra). "
                   f"Quedan {r['pendientes']} entrada(s) pendiente(s) para confirmar más tarde (puedes cargarlas desde «Pendientes»). "
                   f"Respaldo: {r['respaldo'].name if r['respaldo'] else '—'}.")
        for e in r["errores"]:
            st.warning(e)
    if not base:
        return
    # ---------------------------------------------------------------- vista previa editable
    df = pd.DataFrame([{"Importar": True, "Entrada original": f["entrada"], "Casa": f["marca"], "Perfume": f["nombre"], "Concentración": f["conc"],
                        "Tamaño (ml)": f["ml"], "Cantidad": f["cantidad"], "Clasificación": f["clase"], "Inspirado en": f["inspirado_en"], "Tendencia olfativa": f.get("tendencia", ""),
                        **{e: f.get("campos", {}).get(k, "") for e, k in EXTRA.items()}} for f in base])
    st.markdown("**Vista previa editable.** Corrige casa, perfume, concentración, tamaño, cantidad o clasificación; lo desconocido déjalo vacío.")
    ed = st.data_editor(df, key="imp_ed", hide_index=True, width="stretch", num_rows="fixed", height=min(560, 60 + 35 * len(df)), column_config={
        "Importar": st.column_config.CheckboxColumn(help="Desmarca para dejarla pendiente."),
        "Entrada original": st.column_config.TextColumn(disabled=True),
        "Concentración": st.column_config.SelectboxColumn(options=imp.CONCS, help="Vacía = desconocida (no se asume)."),
        "Tamaño (ml)": st.column_config.NumberColumn(min_value=1, max_value=1000, step=1, help="Vacío = desconocido."),
        "Cantidad": st.column_config.NumberColumn(min_value=1, max_value=20, step=1, default=1),
        "Clasificación": st.column_config.SelectboxColumn(options=imp.CLASES, help="«Inspiración» es independiente del perfume original."),
        "Inspirado en": st.column_config.TextColumn(help="Referencia opcional; no copia datos ni precios del original."),
        "Tendencia olfativa": st.column_config.SelectboxColumn(options=["", *imp.usuario.TENDENCIAS], help="Opcional: orientación percibida (independiente del público). "
                                                               "Vacía = No determinada."),
        **{e: st.column_config.TextColumn(help="Opcional; listas separadas por «;». Vacío = desconocido (no es una preferencia negativa). "
                                               "Fuentes: URLs separadas por «;» (no se abren).") for e in EXTRA}})
    filas = []
    for (_, r), orig in zip(ed.iterrows(), base):
        ml = r["Tamaño (ml)"]
        filas.append(imp.fila(orig["entrada"], str(r["Casa"] or ""), str(r["Perfume"] or ""), str(r["Concentración"] or ""),
                              int(ml) if pd.notna(ml) and ml else None, int(r["Cantidad"]) if pd.notna(r["Cantidad"]) and r["Cantidad"] else 1,
                              r["Clasificación"], str(r["Inspirado en"] or ""), str(r["Tendencia olfativa"] or ""),
                              {k: str(r[e]) for e, k in EXTRA.items() if pd.notna(r[e]) and str(r[e]).strip()}, orig.get("avisos"), orig.get("original", "")))
    elegidas = {i for i, v in enumerate(ed["Importar"]) if v}
    dec = ss.setdefault("imp_dec", {})
    ev = imp.evaluar(filas, catalog, d, dec)
    # ---------------------------------------------------------------- dudas por resolver
    dudas = [r for r in ev if r["codigo"] == "posible"]
    if dudas:
        st.markdown(f"**{len(dudas)} entrada(s) con posible coincidencia.** Confirma cuál es; nunca se fusionan concentraciones ni ediciones distintas.")
        for r in dudas:
            ops = {"pendiente": "Dejar pendiente", "nuevo": "Es otro perfume: crear uno nuevo"}
            ops.update({f"clave:{k}": f"Es este: {et}" for k, et in r["candidatos"]})
            dec[r["i"]] = st.selectbox(f"«{r['entrada']}»", list(ops), format_func=ops.get, key=f"imp_dec_{r['i']}")
        ev = imp.evaluar(filas, catalog, d, dec)
    # ---------------------------------------------------------------- conflictos con metadatos ya guardados (nada se sobrescribe sin aprobación)
    sob: dict[int, set[str]] = {}
    con = [r for r in ev if r["conflictos"] and r["importable"] and r["i"] in elegidas]
    if con:
        st.markdown(f"**{len(con)} entrada(s) con datos distintos a los que ya tienes guardados.** Por omisión se conservan los actuales; "
                    "elige solo lo que quieras sobrescribir.")
        for r in con:
            ops = {c["campo"]: f"{c['campo']}: {_fmt(c['actual'])} → {_fmt(c['nuevo'])}" for c in r["conflictos"]}
            sob[r["i"]] = set(st.multiselect(f"«{r['entrada']}» — sobrescribir", list(ops), format_func=ops.get, key=f"imp_sob_{r['i']}"))
    # ---------------------------------------------------------------- resultado
    def _pref(r):
        p = r["prefs"]
        return " · ".join(x for x in (("Favorito" if p["favorito"] else ""), (f"{p['valoracion']}★" if p["valoracion"] else ""),
                                      ("Recompra: también en deseos" if p["recompra"] else "")) if x)
    estado = pd.DataFrame([{"#": r["i"] + 1, "Entrada": r["entrada"], "Clasificación": r["clase"], "Situación": CODIGOS[r["codigo"]],
                            "Detalle": r["estado"], "Se importará": bool(r["importable"] and r["i"] in elegidas),
                            "Revisar": " ".join(r["avisos"]), "Se completará": ", ".join(r["completa"]),
                            "Conflictos": ", ".join(c["campo"] for c in r["conflictos"]), "Preferencias": _pref(r),
                            "Fuentes (sin verificar)": len(r["fuentes"]), "Texto original": r["original"] if r["original"] != r["entrada"] else ""}
                           for r in ev])
    c = st.columns(5)
    n_ok = int(estado["Se importará"].sum())
    c[0].metric("Se importarán", n_ok)
    c[1].metric("Nuevas en el catálogo", sum(1 for r in ev if r["importable"] and r["nuevo"] and r["i"] in elegidas))
    c[2].metric("Reutilizan el catálogo", sum(1 for r in ev if r["importable"] and not r["nuevo"] and r["i"] in elegidas))
    c[3].metric("Pendientes", sum(1 for r in ev if not (r["importable"] and r["i"] in elegidas)))
    c[4].metric("Ya en colección", sum(1 for r in ev if r["codigo"] == "en_coleccion"))
    st.dataframe(estado, hide_index=True, width="stretch", height=min(420, 60 + 35 * len(estado)))
    st.caption("Lo que se parece mucho a otro registro (posible errata) se te pregunta: nunca se fusiona ni se duplica sin tu confirmación. "
               "Las inspiraciones sin casa real quedan pendientes: no se les asigna la marca del original. "
               "Las que quedan pendientes se guardan localmente al importar para continuar después.")
    botellas = sum(max(1, r["cantidad"]) for r in ev if r["importable"] and r["i"] in elegidas)
    ok = st.checkbox(f"Confirmo importar {n_ok} entrada(s) ({botellas} botella(s) «Ya lo tenía», sin compras ni gastos). "
                     "Se creará un respaldo antes de escribir.", key="imp_ok", disabled=not n_ok)
    if st.button(f"Importar {n_ok} entrada(s) confirmadas", key="imp_run", type="primary", icon=":material/playlist_add_check:", disabled=not (ok and n_ok)):
        try:
            ss["imp_res"] = imp.ejecutar(filas, catalog, d, dec, elegidas, sobrescribir=sob)
        except OSError as e:
            st.error(f"No se pudo importar: {e}")
            return
        ss.pop("imp_base", None)
        ss.pop("imp_ok", None)
        st.rerun()
