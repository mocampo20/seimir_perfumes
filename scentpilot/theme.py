"""Identidad visual: CSS, tarjetas HTML y placeholders SVG locales de frascos."""
from __future__ import annotations

import html
import zlib
from urllib.parse import quote

import pandas as pd
import streamlit as st

ACCENT = "#8B5CF6"
GOLD = "#D4B483"
CAT_COLOR = {"Árabe": "#D4B483", "Diseñador": "#C4A7FF", "Nicho": "#8B5CF6",
             "Lujo exclusivo": "#2DD4BF", "Sin clasificar": "#6B7090"}

CSS = """
<style>
.stApp{background:radial-gradient(1200px 600px at 85% -10%,rgba(139,92,246,.14),transparent 60%),
 radial-gradient(900px 500px at -10% 110%,rgba(45,212,191,.07),transparent 60%),#111322}
[data-testid="stHeader"]{background:transparent}
section[data-testid="stSidebar"]{background:#171A2B;border-right:1px solid #34394F}
.block-container{padding-top:2.2rem;max-width:1250px}
h1,h2,h3{letter-spacing:-.01em}
.sp-sub{color:#B7B5C9;margin:-.6rem 0 1.4rem}
.sp-card{background:#1B2032;
 border:1px solid #34394F;border-radius:16px;padding:16px 18px;height:100%}
.sp-kpi{display:flex;gap:14px;align-items:center}
.sp-kpi .ic{width:44px;height:44px;border-radius:12px;display:grid;place-items:center;color:#D4B483;background:rgba(212,180,131,.12)}
.sp-kpi .l{font-size:.78rem;color:#B7B5C9}.sp-kpi .v{font-size:1.55rem;font-weight:650;line-height:1.15}
.sp-kpi .v small{font-size:.7rem;color:#B7B5C9;font-weight:500}
.sp-badge{display:inline-block;font-size:.66rem;padding:2px 9px;border-radius:99px;font-weight:600;letter-spacing:.03em;vertical-align:middle}
.sp-imp{background:rgba(45,212,191,.12);color:#5eead4;border:1px solid rgba(45,212,191,.35)}
.sp-sim{background:rgba(212,180,131,.10);color:#D4B483;border:1px dashed rgba(212,180,131,.55)}
.sp-title{font-weight:600;font-size:1.02rem;margin-bottom:10px;display:flex;justify-content:space-between;align-items:center;gap:8px}
.sp-grid{display:grid;grid-template-columns:repeat(4,1fr);gap:16px}
@media(max-width:900px){.sp-grid{grid-template-columns:repeat(2,1fr)}}
.sp-perf{background:#1B2032;border:1px solid #34394F;
 border-radius:16px;overflow:hidden;transition:transform .15s,border-color .15s}
.sp-perf:hover{transform:translateY(-3px);border-color:#D4B483}
.sp-perf img{width:100%;display:block;aspect-ratio:4/4.4;object-fit:cover}
.sp-perf .b{padding:10px 12px 12px}.sp-perf .n{font-weight:600;font-size:.88rem;line-height:1.2;min-height:2.1em}
.sp-perf .m{color:#B7B5C9;font-size:.76rem}.sp-perf .p{margin-top:6px;font-weight:650}
.sp-chip{font-size:.66rem;padding:1px 8px;border-radius:99px;border:1px solid;display:inline-block;margin-top:4px}
.sp-row{display:flex;gap:12px;align-items:center;padding:8px 0;border-bottom:1px solid #34394F}
.sp-row:last-child{border:none}.sp-row img{width:42px;height:46px;border-radius:8px;object-fit:cover}
.sp-row .t{font-weight:600;font-size:.88rem}.sp-row .s{color:#B7B5C9;font-size:.76rem}
.sp-bar{display:flex;align-items:center;gap:10px;font-size:.82rem;margin:7px 0}
.sp-bar span:first-child{width:84px;color:#B7B5C9}.sp-bar i{flex:1;height:7px;border-radius:9px;background:#34394F;position:relative;overflow:hidden}
.sp-bar i u{position:absolute;inset:0 auto 0 0;background:linear-gradient(90deg,#8B5CF6,#C4A7FF);border-radius:9px}
.sp-off{background:rgba(45,212,191,.14);color:#2DD4BF;border-radius:6px;padding:1px 7px;font-size:.72rem;font-weight:700}
.sp-hero{font-size:2rem;font-weight:650;margin-bottom:.2rem}
.sp-hero:after{content:"";display:block;width:44px;height:2px;background:#D4B483;margin-top:8px}
.sp-soon{text-align:center;padding:70px 20px}.sp-soon .ic{font-size:3rem}
div[data-testid="stMetric"]{background:#1B2032;border:1px solid #34394F;border-radius:14px;padding:12px 16px}
.stButton>button,.stLinkButton>a{border-radius:10px}
</style>
"""


def inject() -> None:
    st.markdown(CSS, unsafe_allow_html=True)


def header(titulo: str, sub: str = "") -> None:
    st.markdown(f"<div class='sp-hero'>{html.escape(titulo)}</div><div class='sp-sub'>{html.escape(sub)}</div>",
                unsafe_allow_html=True)


def badge(kind: str) -> str:
    """kind: 'imp' (importado del Excel) o 'sim' (simulado de demostración)."""
    if kind == "imp":
        return "<span class='sp-badge sp-imp'>IMPORTADO</span>"
    return "<span class='sp-badge sp-sim'>DEMO</span>"


def card_title(texto: str, kind: str | None = None) -> str:
    b = badge(kind) if kind else ""
    return f"<div class='sp-title'><span>{html.escape(texto)}</span>{b}</div>"


_ICONS = {  # iconos lineales monocromáticos (SVG inline)
    "frasco": "<rect x='8' y='3' width='8' height='4' rx='1'/><rect x='5' y='8' width='14' height='13' rx='3'/>",
    "corazon": "<path d='M12 20s-7-4.4-7-10a4 4 0 0 1 7-2.5A4 4 0 0 1 19 10c0 5.600-7 10-7 10z'/>",
    "cartera": "<rect x='3' y='6' width='18' height='13' rx='3'/><path d='M3 10h18M16 14h2'/>",
    "tendencia": "<path d='M4 17l5-5 4 4 7-8M15 8h5v5'/>",
}


def icon(nombre: str) -> str:
    return ("<svg width='22' height='22' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='1.7' "
            f"stroke-linecap='round' stroke-linejoin='round'>{_ICONS[nombre]}</svg>")


def kpi(icono: str, etiqueta: str, valor: str, unidad: str = "") -> str:
    u = f" <small>{unidad}</small>" if unidad else ""
    return (f"<div class='sp-card sp-kpi'><div class='ic'>{icon(icono)}</div><div><div class='l'>{html.escape(etiqueta)}</div>"
            f"<div class='v'>{valor}{u}</div></div></div>")


def placeholder(perfume: str, marca: str) -> str:
    """Frasco elegante en SVG (data URI), con tono determinista por casa. Sin descargas."""
    hue = zlib.crc32(marca.encode()) % 360
    ini = html.escape("".join(w[0] for w in marca.split()[:2]).upper())
    svg = (
        f"<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 160 176'>"
        f"<defs><linearGradient id='b' x1='0' y1='0' x2='1' y2='1'><stop offset='0' stop-color='hsl({hue},45%,17%)'/>"
        f"<stop offset='1' stop-color='#111322'/></linearGradient>"
        f"<linearGradient id='g' x1='0' y1='0' x2='1' y2='1'><stop offset='0' stop-color='hsl({hue},70%,70%)' stop-opacity='.9'/>"
        f"<stop offset='1' stop-color='hsl({(hue + 40) % 360},60%,35%)' stop-opacity='.55'/></linearGradient></defs>"
        f"<rect width='160' height='176' fill='url(#b)'/>"
        f"<circle cx='80' cy='96' r='62' fill='hsl({hue},70%,60%)' opacity='.10'/>"
        f"<rect x='66' y='22' width='28' height='20' rx='4' fill='#d9d4f5' opacity='.85'/>"
        f"<rect x='73' y='40' width='14' height='10' fill='#a9a3d0' opacity='.7'/>"
        f"<rect x='42' y='50' width='76' height='94' rx='14' fill='url(#g)' stroke='#ffffff' stroke-opacity='.35'/>"
        f"<rect x='52' y='60' width='10' height='70' rx='5' fill='#fff' opacity='.18'/>"
        f"<text x='80' y='104' text-anchor='middle' font-family='Georgia,serif' font-size='22' fill='#fff' opacity='.85'>{ini}</text>"
        f"</svg>")
    return "data:image/svg+xml;utf8," + quote(svg)


def perfume_card(r, precio_txt: str | None = None) -> str:
    color = CAT_COLOR.get(r["categoria"], "#7C7A99")
    if precio_txt is None:
        precio_txt = (f"Desde ${r['precio_min']:,.2f} MXN" if r["ofertas"] else "Sin precio registrado")
    ofertas = (f"{int(r['ofertas'])} oferta{'s' if r['ofertas'] != 1 else ''} registrada{'s' if r['ofertas'] != 1 else ''}"
               if r["ofertas"] else "Sin ofertas registradas")
    conc = "Concentración no disponible" if pd.isna(r["concentracion"]) else str(r["concentracion"])
    pres = r["presentaciones"] or "Tamaño no disponible"
    return (f"<div class='sp-perf'><img src=\"{placeholder(r['perfume'], r['marca'])}\" alt=''>"
            f"<div class='b'><div class='n'>{html.escape(r['perfume'])}</div><div class='m'>{html.escape(r['marca'])}"
            f" · {html.escape(conc)}</div><div class='m'>{html.escape(pres)} · {ofertas}</div>"
            f"<span class='sp-chip' style='color:{color};border-color:{color}66'>{html.escape(r['categoria'])}</span>"
            f"<div class='p'>{precio_txt}</div><div class='m'>Precio de referencia</div></div></div>")


def row_item(perfume: str, marca: str, linea: str, derecha: str = "") -> str:
    return (f"<div class='sp-row'><img src=\"{placeholder(perfume, marca)}\" alt=''><div style='flex:1'>"
            f"<div class='t'>{html.escape(perfume)}</div><div class='s'>{html.escape(marca)}</div>"
            f"<div class='s'>{linea}</div></div><div>{derecha}</div></div>")


def soon(titulo: str, descripcion: str, incremento: str) -> None:
    header(titulo, descripcion)
    st.markdown(f"<div class='sp-card sp-soon'><div class='ic'>{icon(icono)}</div><h3>Próximamente</h3>"
                f"<p style='color:#B7B5C9'>Esta sección llegará en el {incremento}.</p></div>", unsafe_allow_html=True)
