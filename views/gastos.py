from datetime import date

import streamlit as st

from scentpilot import data, finanzas, graficos, personal, theme, ui_personal as ui
from scentpilot.state import get_all

_, catalog, _ = get_all()
d = personal.cargar()
hoy = date.today()
df = finanzas.compras_df(d, catalog)
res = finanzas.resumen_gasto(df, hoy)

theme.header("Mis gastos", "Lo que has gastado según tus compras registradas (MXN).")
ui.mostrar_aviso()
k = st.columns(5, gap="medium")
k[0].markdown(theme.kpi("cartera", "Gasto histórico", ui.mxn(res["total"]).replace(" MXN", ""), "MXN"), unsafe_allow_html=True)
k[1].markdown(theme.kpi("tendencia", f"Este mes ({finanzas.mes_txt(finanzas.mes_de(hoy))})", ui.mxn(res["mes"]).replace(" MXN", ""), "MXN"), unsafe_allow_html=True)
k[2].markdown(theme.kpi("tendencia", f"Año {hoy.year}", ui.mxn(res["anio"]).replace(" MXN", ""), "MXN"), unsafe_allow_html=True)
k[3].markdown(theme.kpi("frasco", "Compras registradas", str(res["compras"])), unsafe_allow_html=True)
prom = ui.mxn(res["promedio_mensual"]).replace(" MXN", "") if res["promedio_mensual"] is not None else "—"
k[4].markdown(theme.kpi("cartera", "Promedio mensual", prom, "MXN" if res["promedio_mensual"] is not None else ""), unsafe_allow_html=True)
st.caption(f"Promedio mensual = gasto histórico ÷ meses naturales desde la primera compra hasta el mes actual: {res['periodo']}. "
           "Solo cuentan las compras que registraste; regalos y botellas sin costo registrado no suman gasto.")
sin_costo = finanzas.botellas_sin_costo(d)
if sin_costo:
    st.caption(f"{sin_costo} botella(s) de tu colección no tienen costo registrado (costo desconocido, no $0).")

if df.empty:
    theme.vacio("Aún no hay gastos", "Registra una compra desde el catálogo, tu colección o tu lista de deseos.")
    st.page_link("views/coleccion.py", label="Ir a Mi colección", icon=":material/inventory_2:")
    st.stop()

with graficos.seccion("Filtros"):
    f1, f2 = st.columns([2, 3], gap="medium")
    rango = f1.date_input("Rango de fechas", value=(), max_value=hoy, format="DD/MM/YYYY", key="g_rango")
    claves = f2.multiselect("Perfume", list(dict.fromkeys(df["clave"])), format_func=data.etiqueta, placeholder="Todos los perfumes", key="g_claves")
    g1, g2, g3 = st.columns(3, gap="medium")
    marcas = g1.multiselect("Marca", sorted(df["marca"].unique()), placeholder="Todas las marcas", key="g_marcas")
    cats = g2.multiselect("Categoría", sorted(df["categoria"].unique()), placeholder="Todas las categorías", key="g_cats")
    tiendas = g3.multiselect("Tienda", sorted(df["tienda"].unique()), placeholder="Todas las tiendas", key="g_tiendas")
desde, hasta = (rango[0] if len(rango) else None), (rango[1] if len(rango) == 2 else rango[0] if len(rango) else None)
v = finanzas.filtrar(df, desde, hasta, claves, marcas, cats, tiendas)

st.markdown(f"**{len(v)}** compra(s) · **{ui.mxn(finanzas.dinero(v['total'].sum()))}** con los filtros aplicados")
if v.empty:
    st.info("Ninguna compra coincide con los filtros.")
    st.stop()

with graficos.seccion("Tendencia mensual"):
    graficos.mostrar(graficos.barras_mensuales(finanzas.gasto_mensual(v, hoy)))
with graficos.seccion("Historial de compras"):
    por_id = {c["id"]: c for c in d["compras"]}
    ui.gestion_compras(catalog, [por_id[i] for i in v["id"]], "gx")
