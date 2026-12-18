import html
from datetime import date

import streamlit as st

from scentpilot import finanzas, graficos, ia, personal, theme, ui_personal as ui
from scentpilot.state import get_all

offers, catalog, _ = get_all()
p = personal.cargar()
res = personal.resumen(p)
hoy = date.today()
df = finanzas.compras_df(p, catalog)
g = finanzas.resumen_gasto(df, hoy)

theme.header("Inicio", "Resumen de tu colección, gastos y próximos objetivos.")
ui.mostrar_aviso()
ui.panel_importar(catalog, p, "di")

k = st.columns(4, gap="medium")
sub = f"· {res['botellas']} botella{'s' if res['botellas'] != 1 else ''}"
k[0].markdown(theme.kpi("frasco", "Perfumes en colección", str(res["unicos"]), sub), unsafe_allow_html=True)
k[1].markdown(theme.kpi("corazon", "En lista de deseos", str(res["deseos"])), unsafe_allow_html=True)
k[2].markdown(theme.kpi("cartera", "Gasto total registrado", ui.mxn(g["total"]).replace(" MXN", ""), "MXN"), unsafe_allow_html=True)
k[3].markdown(theme.kpi("tendencia", f"Gasto de {finanzas.mes_txt(finanzas.mes_de(hoy))}", ui.mxn(g["mes"]).replace(" MXN", ""), "MXN"), unsafe_allow_html=True)
st.caption("Datos reales que tú registraste. El gasto suma únicamente compras registradas; "
           "las botellas «Ya lo tenía» o «Regalo» sin costo registrado no generan gasto.")

c1, c2 = st.columns([3, 2], gap="medium")
with c1, graficos.seccion("Gasto por mes"):
    if df.empty:
        theme.vacio("Sin compras todavía", "Registra una compra para ver tu gasto mensual.")
    else:
        graficos.mostrar(graficos.barras_mensuales(finanzas.gasto_mensual(df, hoy)))
with c2, graficos.seccion("Distribución por categoría"):
    if df.empty:
        theme.vacio("Sin compras todavía", "Aquí verás en qué categorías gastas.")
    else:
        graficos.mostrar(graficos.dona(finanzas.agrupar(df, "categoria"), f"<b>{ui.mxn(g['total'])}</b>", theme.CAT_COLOR))

c3, c4, c5 = st.columns(3, gap="medium")
ALTO = 270                                              # misma altura en las tres tarjetas inferiores
with c3, graficos.seccion("Compras recientes", height=ALTO):
    ult = personal.compras_ordenadas(p)[:2]
    if ult:
        st.markdown("".join(theme.row_item(r["perfume"], r["marca"], f"{ui.mxn(c['total'])} · {ui.fecha_txt(c['fecha'])}")
                            for c in ult for r in [ui.fila_catalogo(catalog, c["clave"])]), unsafe_allow_html=True)
        st.page_link("views/gastos.py", label="Ver todas", icon=":material/arrow_forward:")
    else:
        theme.vacio("Sin compras", "Aún no has registrado compras.")
with c4, graficos.seccion("Próximos objetivos", height=ALTO):
    dese = sorted(p["deseos"], key=lambda x: personal.PRIORIDADES.index(x["prioridad"]))[:2]
    if dese:
        items = ""
        for x in dese:
            r = ui.fila_catalogo(catalog, x["clave"])
            obj = f"Objetivo {ui.mxn(x['precio_objetivo'])}" if x["precio_objetivo"] else "Sin precio objetivo"
            items += theme.row_item(r["perfume"], r["marca"], obj, f"<span class='sp-pri {x['prioridad']}'>{x['prioridad']}</span>")
        st.markdown(items, unsafe_allow_html=True)
        st.page_link("views/deseos.py", label="Ver lista de deseos", icon=":material/arrow_forward:")
    else:
        theme.vacio("Lista vacía", "Tu lista de deseos está vacía.")
with c5, graficos.seccion("Tu perfil olfativo", height=ALTO):
    _a = ia.consultar_cache("adn")                       # solo análisis REALES guardados; nunca simulados
    if _a:
        _t = _a.datos.get("resumen") or "Análisis guardado."
        st.markdown(f"{theme.badge('cache')} <span class='sp-line'>{_a.fecha[:10]}</span>"
                    f"<div style='margin-top:6px;font-size:.88rem'>{html.escape(_t[:260])}{'…' if len(_t) > 260 else ''}</div>",
                    unsafe_allow_html=True)
        st.page_link("views/adn.py", label="Ver mi ADN olfativo", icon=":material/arrow_forward:")
    else:
        theme.vacio("Sin análisis todavía", "Abre Mi ADN olfativo para ver tu perfil calculado con tus datos y, si quieres, interpretarlo con IA.")
        st.page_link("views/adn.py", label="Ir a Mi ADN olfativo", icon=":material/arrow_forward:")

st.write("")
st.markdown(theme.card_title("Catálogo importado", "imp"), unsafe_allow_html=True)
catalog = catalog[(catalog["origen"] == "Importado") & ~catalog["archivado"]]
m = st.columns(4)
m[0].metric("Variantes de perfume", len(catalog))
m[1].metric("Ofertas registradas", len(offers))
m[2].metric("Precio mediano de referencia", f"{ui.mxn(offers['precio'].median())}")
m[3].metric("Sin precio u oferta", int((catalog["ofertas"] == 0).sum()))
st.caption("Fuente: Catalogo_perfumes_Mexico.xlsx. Son precios de referencia importados, no precios en vivo.")
