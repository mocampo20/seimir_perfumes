from datetime import date

import streamlit as st

from scentpilot import finanzas, graficos, personal, theme, ui_personal as ui
from scentpilot.state import get_all

_, catalog, _ = get_all()
d = personal.cargar()
hoy = date.today()
actual = finanzas.mes_de(hoy)
df = finanzas.compras_df(d, catalog)
pres = finanzas.cargar_presupuestos()
gasto_mes = df.groupby("mes")["total"].sum().round(2).to_dict()

theme.header("Presupuestos", "Define cuánto quieres gastar cada mes en perfumes.")
ui.mostrar_aviso()
st.caption("El presupuesto es opcional: tus gastos se calculan igual sin él. El gasto sale de tus compras registradas.")

siguiente = f"{hoy.year + (hoy.month == 12)}-{hoy.month % 12 + 1:02d}"
meses = sorted({actual, siguiente, *pres, *gasto_mes}, reverse=True)
mes = st.selectbox("Mes", meses, index=meses.index(actual), format_func=finanzas.mes_txt, key="pre_mes")
gasto = gasto_mes.get(mes, 0.0)

a, b = st.columns([2, 3], gap="medium")
with a, graficos.seccion("Presupuesto del mes"):
    with st.form(f"pre_form_{mes}", border=False):
        monto = st.number_input(f"Presupuesto de {finanzas.mes_txt(mes)} (MXN)", min_value=0.0, value=pres.get(mes), step=100.0,
                                format="%.2f", placeholder="Ej. 2000.00")
        if st.form_submit_button("Guardar presupuesto" if mes not in pres else "Actualizar presupuesto", type="primary"):
            if monto and monto > 0:
                finanzas.guardar_presupuesto(mes, monto)
                ui.aviso("Presupuesto guardado.")
                st.rerun()
            else:
                st.error("Indica un monto mayor a $0.")
    if mes in pres:
        st.button("Eliminar presupuesto de este mes", icon=":material/delete:", key=f"pre_del_{mes}",
                  on_click=ui.tras, args=(finanzas.guardar_presupuesto, "Presupuesto eliminado.", mes, None))
with b, graficos.seccion(f"Gasto de {finanzas.mes_txt(mes)}"):
    if mes in pres:
        e = finanzas.estado_presupuesto(pres[mes], gasto)
        m = st.columns(3)
        m[0].metric("Presupuesto", ui.mxn(e["presupuesto"]))
        m[1].metric("Gastado", ui.mxn(e["gasto"]))
        m[2].metric("Excedido" if e["excedido"] else "Disponible", ui.mxn(abs(e["restante"])))
        st.progress(min(e["pct"], 1.0), text=f"{e['pct']:.0%} del presupuesto utilizado")
        if e["excedido"]:
            st.warning(f"Te pasaste {ui.mxn(-e['restante'])} del presupuesto de este mes.")
    else:
        st.metric("Gastado", ui.mxn(gasto))
        st.info("Este mes no tiene presupuesto. Puedes definir uno a la izquierda.")

with graficos.seccion("Presupuestos anteriores"):
    previos = [m for m in sorted(pres, reverse=True) if m <= actual]
    if not previos:
        theme.vacio("Aún no hay presupuestos", "Cuando definas presupuestos mensuales aparecerán aquí junto con tu gasto real.")
    else:
        import pandas as pd
        filas = []
        for m in previos:
            e = finanzas.estado_presupuesto(pres[m], gasto_mes.get(m, 0.0))
            filas.append({"Mes": finanzas.mes_txt(m), "Presupuesto": e["presupuesto"], "Gastado": e["gasto"],
                          "Diferencia": e["restante"], "Estado": "Excedido" if e["excedido"] else "Dentro del presupuesto"})
        fmt = st.column_config.NumberColumn(format="$%.2f MXN")
        st.dataframe(pd.DataFrame(filas), hide_index=True, width="stretch",
                     column_config={"Presupuesto": fmt, "Gastado": fmt, "Diferencia": fmt})
        g = finanzas.gasto_mensual(df, hoy)
        if len(g):
            graficos.mostrar(graficos.barras_mensuales(g, pres))
