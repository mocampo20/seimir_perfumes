from datetime import date

import pandas as pd
import streamlit as st

from scentpilot import finanzas, graficos, personal, theme, ui_personal as ui
from scentpilot.state import get_all

offers, catalog, _ = get_all()
d = personal.cargar()
hoy = date.today()
df = finanzas.compras_df(d, catalog)
res = finanzas.resumen_gasto(df, hoy)
prom = finanzas.precios_promedio(df)

theme.header("Estadísticas", "Tus gastos y tu colección en números (solo datos que registraste).")
ui.mostrar_aviso()
_cl = st.radio("Clasificación de la colección", ["Todas", "Principal", "Inspiración"], horizontal=True, key="est_cl",
               help="Filtra las estadísticas de colección y de gasto. «Inspiración» = aromas inspirados en otro perfume; es independiente del original.")
if _cl != "Todas":
    _insp = {k for k, c in zip(catalog["clave"], catalog["clasificacion"]) if c == "Inspiración"}
    _es = lambda k: (k in _insp) == (_cl == "Inspiración")                      # noqa: E731
    d = {**d, "coleccion": [b for b in d["coleccion"] if _es(b["clave"])], "compras": [c for c in d["compras"] if _es(c["clave"])]}
    df = finanzas.compras_df(d, catalog)
    res = finanzas.resumen_gasto(df, hoy)
    prom = finanzas.precios_promedio(df)
    st.caption(f"Mostrando solo la clasificación «{_cl}».")
k = st.columns(4, gap="medium")
k[0].markdown(theme.kpi("cartera", "Gasto registrado", ui.mxn(res["total"]).replace(" MXN", ""), "MXN"), unsafe_allow_html=True)
k[1].markdown(theme.kpi("frasco", "Compras", str(res["compras"])), unsafe_allow_html=True)
k[2].markdown(theme.kpi("tendencia", "Promedio por compra", ui.mxn(prom["por_compra"]).replace(" MXN", "") if prom["por_compra"] is not None else "—"), unsafe_allow_html=True)
k[3].markdown(theme.kpi("tendencia", "Promedio por botella", ui.mxn(prom["por_botella"]).replace(" MXN", "") if prom["por_botella"] is not None else "—"), unsafe_allow_html=True)

if df.empty:
    theme.vacio("Aún no hay estadísticas de gasto", "Registra compras para ver tus gastos por marca, categoría y tienda.")
else:
    c1, c2 = st.columns(2, gap="medium")
    with c1, graficos.seccion("Gasto por marca"):
        graficos.mostrar(graficos.barras_h(finanzas.agrupar(df, "marca")))
    with c2, graficos.seccion("Gasto por tienda"):
        graficos.mostrar(graficos.barras_h(finanzas.agrupar(df, "tienda")))
    c3, c4 = st.columns(2, gap="medium")
    with c3, graficos.seccion("Gasto por categoría"):
        graficos.mostrar(graficos.dona(finanzas.agrupar(df, "categoria"), f"<b>{ui.mxn(res['total'])}</b>", theme.CAT_COLOR))
    with c4, graficos.seccion("Gasto por año"):
        anual = df.groupby("anio")["total"].sum().round(2)
        graficos.mostrar(graficos.barras_h(anual.rename(index=str).sort_index(ascending=False)))
    with graficos.seccion("Gasto mensual"):
        graficos.mostrar(graficos.barras_mensuales(finanzas.gasto_mensual(df, hoy)))
    with graficos.seccion("Compras más caras"):
        top = finanzas.mas_caras(df)
        st.dataframe(pd.DataFrame({"Fecha": top["fecha"].dt.strftime("%d/%m/%Y"), "Perfume": top["perfume"] + " — " + top["marca"],
                                   "Tienda": top["tienda"], "Total pagado": top["total"]}), hide_index=True, width="stretch",
                     column_config={"Total pagado": st.column_config.NumberColumn(format="$%.2f MXN")})
    sin = finanzas.botellas_sin_costo(d)
    if sin:
        st.caption(f"{sin} botella(s) sin costo registrado no entran en estos cálculos (costo desconocido, no $0).")

c5, c6 = st.columns(2, gap="medium")
with c5, graficos.seccion("Mi colección por categoría"):
    if not d["coleccion"]:
        theme.vacio("Tu colección está vacía", "Agrega botellas para ver su distribución.")
    else:
        import plotly.graph_objects as go
        cat_de = dict(zip(catalog["clave"], catalog["categoria"]))
        dist = pd.Series([cat_de.get(b["clave"], "Sin clasificar") for b in d["coleccion"]]).value_counts()
        fig = go.Figure(go.Pie(labels=list(dist.index), values=list(dist.values), hole=.64, sort=False,
                               marker=dict(colors=[theme.CAT_COLOR.get(c, "#6B7090") for c in dist.index], line=dict(color="#111322", width=2)),
                               hovertemplate="%{label}: %{value} botella(s)<extra></extra>"))
        fig.update_layout(**graficos.BASE, annotations=[dict(text=f"<b>{len(d['coleccion'])}</b><br>botellas", showarrow=False, font=dict(size=14))])
        graficos.mostrar(fig)
with c6, graficos.seccion("Valor de reposición estimado"):
    vr = finanzas.valor_reposicion(d, offers)
    if not vr["botellas"]:
        theme.vacio("Sin botellas", "Sin botellas en tu colección no hay nada que valorar.")
    else:
        m = st.columns(2)
        m[0].metric("Valor estimado", ui.mxn(vr["valor"]) if vr["valoradas"] else "No disponible")
        m[1].metric("Botellas valoradas", f"{vr['valoradas']} de {vr['botellas']} ({vr['cobertura']:.0%})")
        st.caption("Estimación con el precio de referencia importado más bajo del mismo perfume, concentración y tamaño (incluye regalos). "
                   "No es un gasto real ni un valor de reventa, y no son ofertas verificadas en vivo.")
        if vr["faltantes"]:
            with st.expander(f"Botellas sin valoración ({len(vr['faltantes'])})"):
                for kk, motivo in vr["faltantes"]:
                    r = ui.fila_catalogo(catalog, kk)
                    st.markdown(f"- {r['perfume']} — {r['marca']}: {motivo}")
