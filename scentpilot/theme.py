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
             "Lujo exclusivo": "#2DD4BF", "Comercial y accesible": "#60A5FA",
             "Independiente y artesanal": "#F59E0B", "Inspiración": "#F472B6", "Sin clasificar": "#6B7090"}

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
.sp-kpi{min-width:0}.sp-kpi .l{font-size:.78rem;color:#B7B5C9}
.sp-kpi .v{font-size:clamp(1.15rem,1.7vw,1.55rem);font-weight:650;line-height:1.15;overflow-wrap:anywhere}
.sp-kpi .v small{font-size:.7rem;color:#B7B5C9;font-weight:500}
.sp-badge{display:inline-block;font-size:.66rem;padding:2px 9px;border-radius:99px;font-weight:600;letter-spacing:.03em;vertical-align:middle}
.sp-imp{background:rgba(45,212,191,.12);color:#5eead4;border:1px solid rgba(45,212,191,.35)}
.sp-sim{background:rgba(212,180,131,.10);color:#D4B483;border:1px dashed rgba(212,180,131,.55)}
.sp-ia{background:rgba(139,92,246,.16);color:#C4A7FF;border:1px solid rgba(196,167,255,.45)}
.sp-old{background:rgba(240,138,138,.10);color:#F08A8A;border:1px solid rgba(240,138,138,.45)}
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
.sp-vacio{text-align:center;padding:14px 12px;border:1px dashed #34394F;border-radius:12px}
.sp-vacio h4{margin:4px 0 2px;font-size:.98rem}.sp-vacio p{margin:0;font-size:.82rem;color:#B7B5C9}
div[data-testid="stMetric"]{background:#1B2032;border:1px solid #34394F;border-radius:14px;padding:12px 16px}
div[data-testid="stMetricValue"],div[data-testid="stMetricValue"]>div,div[data-testid="stMetricValue"] p{overflow:visible!important;
 text-overflow:clip!important;white-space:normal!important;overflow-wrap:anywhere;line-height:1.2;font-size:clamp(1.1rem,1.9vw,1.75rem)}
div[data-testid="stMetricLabel"] p,div[data-testid="stMetricLabel"]>div{white-space:normal!important;overflow:visible!important;text-overflow:clip!important}
div[data-baseweb="select"] [class*="ValueContainer"] div{white-space:normal;text-overflow:clip}
div[data-testid="stChatMessage"] p{line-height:1.5;margin:.2rem 0 .5rem}div[data-testid="stChatMessage"] li{margin:.15rem 0}
div[data-testid="stChatMessage"] strong{color:#D4B483}div[data-testid="stChatMessage"] h1,div[data-testid="stChatMessage"] h2,
div[data-testid="stChatMessage"] h3,div[data-testid="stChatMessage"] h4{font-size:1rem;margin:.5rem 0 .25rem;color:#C4A7FF}
.stButton>button,.stLinkButton>a{border-radius:10px}
.sp-conf{display:inline-block;font-size:.7rem;padding:1px 9px;border-radius:999px;border:1px solid;margin-right:6px}
.sp-conf.ok{color:#7FD1A8;border-color:#7FD1A866}.sp-conf.no{color:#E8847A;border-color:#E8847A66}.sp-conf.ev{color:#A99BFF;border-color:#A99BFF66}
.sp-tag{display:inline-block;font-size:.78rem;padding:3px 11px;margin:0 6px 6px 0;border-radius:99px;
 background:rgba(139,92,246,.16);border:1px solid rgba(196,167,255,.35);color:#C4A7FF}
.sp-tag.g{background:rgba(212,180,131,.10);border-color:rgba(212,180,131,.4);color:#D4B483}
.sp-na{color:#8a8ca5;font-style:italic}
.sp-lbl{color:#B7B5C9;font-size:.72rem;text-transform:uppercase;letter-spacing:.08em;margin:10px 0 4px}
.sp-hero-img{width:100%;border-radius:18px;border:1px solid #34394F;display:block}
.sp-cmp{width:100%;border-collapse:collapse;font-size:.86rem}
.sp-cmp th,.sp-cmp td{border-bottom:1px solid #34394F;padding:10px 12px;text-align:left;vertical-align:top}
.sp-tag{display:inline-block;font-size:.66rem;padding:0 7px;margin-left:6px;border-radius:999px;border:1px solid;white-space:nowrap;vertical-align:middle}
.sp-tag.registrado{color:#D4B483;border-color:#D4B48366}.sp-tag.verificado{color:#7FD1A8;border-color:#7FD1A866}
.sp-tag.reportado{color:#A99BFF;border-color:#A99BFF66}.sp-tag.provisional{color:#E8B86D;border-color:#E8B86D66;border-style:dashed}
.sp-cmp .ia{display:block;margin-top:4px;font-size:.78rem;color:#A99BFF}
.sp-cmp th{color:#D4B483;font-weight:600;width:170px}.sp-cmp img{width:90px;border-radius:12px}
.sp-st{display:inline-flex;align-items:center;gap:5px;font-size:.7rem;padding:2px 9px;margin:6px 6px 0 0;border-radius:99px;
 font-weight:600;border:1px solid}
.sp-st.own{color:#2DD4BF;border-color:rgba(45,212,191,.45);background:rgba(45,212,191,.10)}
.sp-st.wish{color:#C4A7FF;border-color:rgba(196,167,255,.45);background:rgba(139,92,246,.14)}
.sp-st.fav{color:#D4B483;border-color:rgba(212,180,131,.5);background:rgba(212,180,131,.10)}
.sp-stars{color:#D4B483;letter-spacing:2px;font-size:.9rem}.sp-stars s{color:#4a4f68;text-decoration:none}
.sp-perf .est{min-height:30px}
.sp-pri{font-size:.66rem;font-weight:700;padding:1px 8px;border-radius:99px;border:1px solid}
.sp-pri.Alta{color:#F08A8A;border-color:rgba(240,138,138,.5)}.sp-pri.Media{color:#D4B483;border-color:rgba(212,180,131,.5)}
.sp-pri.Baja{color:#2DD4BF;border-color:rgba(45,212,191,.5)}
.sp-line{color:#B7B5C9;font-size:.76rem;line-height:1.5}.sp-line b{color:#F2F0FA}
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
    if kind in ("mock", "ia", "cache", "old"):
        txt = {"mock": "SIMULADO", "ia": "GENERADO POR IA", "cache": "EN CACHÉ", "old": "DESACTUALIZADO"}[kind]
        cls = {"mock": "sp-sim", "ia": "sp-ia", "cache": "sp-imp", "old": "sp-old"}[kind]
        return f"<span class='sp-badge {cls}'>{txt}</span>"
    return "<span class='sp-badge sp-sim'>DEMO</span>"


def card_title(texto: str, kind: str | None = None) -> str:
    b = badge(kind) if kind else ""
    return f"<div class='sp-title'><span>{html.escape(texto)}</span>{b}</div>"


_ICONS = {  # iconos lineales monocromáticos (SVG inline)
    "frasco": "<rect x='8' y='3' width='8' height='4' rx='1'/><rect x='5' y='8' width='14' height='13' rx='3'/>",
    "corazon": "<path d='M12 20s-7-4.4-7-10a4 4 0 0 1 7-2.5A4 4 0 0 1 19 10c0 5.600-7 10-7 10z'/>",
    "cartera": "<rect x='3' y='6' width='18' height='13' rx='3'/><path d='M3 10h18M16 14h2'/>",
    "tendencia": "<path d='M4 17l5-5 4 4 7-8M15 8h5v5'/>",
    "estrella": "<path d='M12 3.500l2.600 5.400 5.900.8-4.300 4.100 1 5.800L12 16.800 6.800 19.600l1-5.800L3.500 9.700l5.900-.8z'/>",
    "marcador": "<path d='M7 4h10v16l-5-3.500L7 20z'/>",
}


def icon(nombre: str, size: int = 22) -> str:
    return (f"<svg width='{size}' height='{size}' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='1.7' "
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


def estrellas(n) -> str:
    n = int(n or 0)
    return f"<span class='sp-stars'>{'★' * n}<s>{'★' * (5 - n)}</s></span>"


def estado_chips(est: dict) -> str:
    """Estado personal: turquesa = en colección, violeta = en deseos, dorado = favorito."""
    out = ""
    if est["botellas"]:
        out += f"<span class='sp-st own'>{icon('frasco', 12)}Lo tengo" + (f" · {est['botellas']}" if est['botellas'] > 1 else "") + "</span>"
    if est["deseo"]:
        out += f"<span class='sp-st wish'>{icon('marcador', 12)}En deseos</span>"
    if est["favorito"]:
        out += f"<span class='sp-st fav'>{icon('estrella', 12)}Favorito</span>"
    if est["estrellas"]:
        out += f" {estrellas(est['estrellas'])}"
    return out or "<span class='sp-na' style='font-size:.72rem'>Sin estado personal</span>"


def perfume_card(r, precio_txt: str | None = None, img: str | None = None, estado: str = "") -> str:
    color = CAT_COLOR.get(r["categoria"], "#7C7A99")
    if precio_txt is None:
        precio_txt = (f"Desde ${r['precio_min']:,.2f} MXN" if r["ofertas"] else "Sin precio registrado")
    ofertas = (f"{int(r['ofertas'])} oferta{'s' if r['ofertas'] != 1 else ''} registrada{'s' if r['ofertas'] != 1 else ''}"
               if r["ofertas"] else "Sin ofertas registradas")
    conc = "Concentración no disponible" if pd.isna(r["concentracion"]) else str(r["concentracion"])
    pres = r["presentaciones"] or "Tamaño no disponible"
    return (f"<div class='sp-perf'><img src=\"{img or placeholder(r['perfume'], r['marca'])}\" alt=''>"
            f"<div class='b'><div class='n'>{html.escape(r['perfume'])}</div><div class='m'>{html.escape(r['marca'])}"
            f" · {html.escape(conc)}</div><div class='m'>{html.escape(pres)} · {ofertas}</div>"
            f"<span class='sp-chip' style='color:{color};border-color:{color}66'>{html.escape(r['categoria'])}</span>"
            f"<div class='p'>{precio_txt}</div><div class='m'>Precio de referencia</div>"
            + (f"<div class='est'>{estado}</div>" if estado else "") + "</div></div>")


def row_item(perfume: str, marca: str, linea: str, derecha: str = "") -> str:
    return (f"<div class='sp-row'><img src=\"{placeholder(perfume, marca)}\" alt=''><div style='flex:1'>"
            f"<div class='t'>{html.escape(perfume)}</div><div class='s'>{html.escape(marca)}</div>"
            f"<div class='s'>{linea}</div></div><div>{derecha}</div></div>")


def soon(titulo: str, descripcion: str, incremento: str) -> None:
    header(titulo, descripcion)
    st.markdown(f"<div class='sp-card sp-soon'><div class='ic' style='color:#D4B483'>{icon('frasco', 44)}</div><h3>Próximamente</h3>"
                f"<p style='color:#B7B5C9'>Esta sección llegará en el {incremento}.</p></div>", unsafe_allow_html=True)


def tags(valores, clase: str = "") -> str:
    """Lista -> etiquetas; vacío -> 'No disponible'."""
    if not valores:
        return "<span class='sp-na'>No disponible</span>"
    return "".join(f"<span class='sp-tag {clase}'>{html.escape(str(v))}</span>" for v in valores)


def dato(v) -> str:
    """Valor escalar o lista -> texto HTML seguro; vacío -> 'No disponible'."""
    if isinstance(v, (list, tuple)):
        v = ", ".join(map(str, v))
    if v is None or (not isinstance(v, str) and pd.isna(v)) or v == "":
        return "<span class='sp-na'>No disponible</span>"
    return html.escape(str(v))


def tarjeta(r, img: str | None, cuerpo: str) -> str:
    """Tarjeta personal (colección / deseos): imagen, nombre, casa y un cuerpo HTML ya escapado."""
    color = CAT_COLOR.get(r["categoria"], "#7C7A99")
    conc = "Concentración no disponible" if pd.isna(r["concentracion"]) else str(r["concentracion"])
    return (f"<div class='sp-perf'><img src=\"{img or placeholder(r['perfume'], r['marca'])}\" alt=''>"
            f"<div class='b'><div class='n'>{html.escape(r['perfume'])}</div><div class='m'>{html.escape(r['marca'])}"
            f" · {html.escape(conc)}</div>"
            f"<span class='sp-chip' style='color:{color};border-color:{color}66'>{html.escape(r['categoria'])}</span>"
            f"{cuerpo}</div></div>")


def vacio(titulo: str, texto: str) -> None:
    """Estado vacío compacto (sin tarjeta propia: se puede usar dentro de un contenedor con borde)."""
    st.markdown(f"<div class='sp-vacio'><div style='color:#D4B483'>{icon('frasco', 26)}</div>"
                f"<h4>{html.escape(titulo)}</h4><p>{html.escape(texto)}</p></div>", unsafe_allow_html=True)
