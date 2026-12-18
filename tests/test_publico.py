"""Público y tendencia olfativa: filtros combinados, clasificaciones desconocidas, validación de IA, huella de caché y compatibilidad."""
import json
from pathlib import Path

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from scentpilot import descubrimiento as dsc, herramientas as H, ia, personal, usuario
from tests.test_asesor import HOY, _cat, _d, _offers
from tests.test_descubrir import FUENTES, prov

APP = str(Path(__file__).resolve().parents[1] / "app.py")
CAT = pd.DataFrame([
    {"perfume": "M", "publico": "Masculino", "tendencia_olfativa": None},
    {"perfume": "F", "publico": "Femenino", "tendencia_olfativa": "Femenina"},
    {"perfume": "UM", "publico": "Unisex", "tendencia_olfativa": "Masculina"},
    {"perfume": "UF", "publico": "Unisex", "tendencia_olfativa": "Femenina"},
    {"perfume": "UE", "publico": "Unisex", "tendencia_olfativa": "Equilibrada"},
    {"perfume": "UN", "publico": "Unisex", "tendencia_olfativa": None},                  # unisex sin tendencia
    {"perfume": "UD", "publico": "Unisex", "tendencia_olfativa": "No determinada"},
    {"perfume": "S", "publico": None, "tendencia_olfativa": "Masculina"},               # sin público: nunca se infiere
])
ESPERADO = {"Cualquiera": 8, "Masculino": ["M"], "Femenino": ["F"], "Unisex": ["UM", "UF", "UE", "UN", "UD"],
            "Masculino + Unisex": ["M", "UM", "UF", "UE", "UN", "UD"], "Femenino + Unisex": ["F", "UM", "UF", "UE", "UN", "UD"],
            "Unisex con tendencia masculina": ["UM"], "Unisex con tendencia femenina": ["UF"], "Unisex equilibrado": ["UE"]}


@pytest.fixture
def real(monkeypatch):
    monkeypatch.setenv("SCENTPILOT_MODE", "AI_ENABLED")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "clave-falsa-de-prueba")
    ia.guardar_limites({"limite_solicitudes_dia": 50})


def test_filtros_combinados_y_tendencias_sin_inferir():
    assert set(ESPERADO) == set(usuario.PUBLICOS)
    for f, esp in ESPERADO.items():
        assert (len(usuario.filtrar(CAT, publico=f)) == esp) if isinstance(esp, int) else usuario.filtrar(CAT, publico=f)["perfume"].tolist() == esp, f
    assert usuario.coincide_publico("Unisex", "Masculina", "Masculino + Unisex") and not usuario.coincide_publico("Femenino", "Masculina", "Masculino + Unisex")
    assert "Tendencia: No determinada" in usuario.clasificacion_txt("Unisex", None) and "sin clasificar" in usuario.clasificacion_txt(None, "Masculina")


def test_registros_antiguos_sin_tendencia_conservan_su_clasificacion():
    ok, k = usuario.agregar_perfume("Viejo", "Casa", "EDP", [], pd.DataFrame({"marca": [], "perfume": [], "concentracion": []}))
    usuario._write(usuario.USER / "metadatos.json", {k: {"publico": "Unisex", "familia": "Amaderada"}})                # formato anterior: sin tendencia
    from scentpilot.state import get_all
    _, cat, _ = get_all()
    r = cat[cat["clave"] == k].iloc[0]
    assert r["publico"] == "Unisex" and r["tendencia_olfativa"] is None and r["familia"] == "Amaderada"
    assert k in usuario.filtrar(cat, publico="Masculino + Unisex")["clave"].tolist() and k not in usuario.filtrar(cat, publico="Unisex equilibrado")["clave"].tolist()
    usuario.guardar_meta(k, {"tendencia_olfativa": "Masculina"})                                                   # editar no toca lo demás
    _, cat, _ = get_all()
    r = cat[cat["clave"] == k].iloc[0]
    assert (r["publico"], r["tendencia_olfativa"], r["familia"]) == ("Unisex", "Masculina", "Amaderada")


def _ext(nombre, publico, tend, o_pub="oficial", o_ten="comunidad"):
    return {"nombre": nombre, "marca": "Casa X", "concentracion": "EDP", "motivo": "Encaja por su perfil.", "respaldo": ["https://resenas.example/nuevo"],
            "publico": publico, "origen_publico": o_pub, "tendencia_olfativa": tend, "origen_tendencia": o_ten}


def test_ia_rechaza_lo_que_no_cumple_o_no_esta_confirmado_y_rotula_el_origen(real):
    items = [_ext("Cumple", "Unisex", "Masculina"), _ext("OtraTendencia", "Unisex", "Femenina"), _ext("SoloMasculino", "Masculino", "Masculina"),
             _ext("SinOrigen", "Unisex", "Masculina", o_ten=None), _ext("SinTendencia", "Unisex", None, o_ten=None)]
    ok, desc = dsc.filtrar_externas(items, FUENTES, set(), "Unisex con tendencia masculina")
    assert [x["nombre"] for x in ok] == ["Cumple"] and ok[0]["origen_publico"] == "oficial" and ok[0]["origen_tendencia"] == "comunidad"
    assert desc["otro_publico"] == 2 and desc["sin_publico"] == 2                           # nada se asume sin dato confirmado
    ok2, _ = dsc.filtrar_externas(items, FUENTES, set(), "Masculino + Unisex")
    assert [x["nombre"] for x in ok2] == ["Cumple", "OtraTendencia", "SoloMasculino", "SinOrigen", "SinTendencia"]
    n = []
    resp = {"externas": [_ext("Cumple", "Unisex", "Masculina")], "advertencias": []}
    for f in ("Unisex con tendencia masculina", "Unisex con tendencia femenina"):
        r = ia.descubrir_externos({"p": 1, "filtros": {"publico": f}}, [], set(), llamar=prov(resp, FUENTES, n))
    assert len(n) == 2 and r.datos["externas"] == []                                       # otro criterio = otra huella = consulta nueva; el que no cumple se rechaza
    s = n[0]["system"]
    assert "NUNCA deduzcas la tendencia de una sola nota" in s and "porcentajes" in s and "'comunidad'" in s and "nunca busques ni menciones precios" in s
    assert ia.descubrir_externos({"p": 1, "filtros": {"publico": "Unisex con tendencia masculina"}}, [], set(), solo_cache=True).origen == "cache"


def test_investigacion_valida_enums_y_guarda_solo_lo_aprobado_con_identidad(real):
    datos = {"identidad": {"nombre": "Uno", "marca": "Casa", "concentracion": "EDP", "confirmada": True},
             "campos": {"publico": {"valor": "Unisex", "tipo": "verificado", "respaldo": ["https://casa.example/uno"]},
                        "tendencia_olfativa": {"valor": "Muy masculina", "tipo": "reportado"}}}
    v = ia._validar_investigacion(datos, True)
    assert v["campos"]["publico"]["valor"] == "Unisex" and v["campos"]["tendencia_olfativa"]["valor"] is None          # valor inválido no pasa
    datos["campos"]["tendencia_olfativa"]["valor"] = "Masculina"
    res = ia.Resultado(ia._validar_investigacion(datos, True), "ia", "2026-12-13", "m", FUENTES[:0] + [{"titulo": "Ficha", "url": "https://casa.example/uno", "consultado": "2026-12-13"}], True, None)
    ok, k = usuario.agregar_perfume("Uno", "Casa", "EDP", [], pd.DataFrame({"marca": [], "perfume": [], "concentracion": []}))
    r = ia.aplicar_investigacion(k, res, ["tendencia_olfativa"], {})                        # solo el campo aprobado
    assert r["aplicados"] == ["tendencia_olfativa"] and "publico" not in usuario._read(usuario.USER / "metadatos.json", {})[k]
    with pytest.raises(ia.ErrorIA):                                                         # otra variante: la identidad exacta no coincide, no se guarda nada
        ia.aplicar_investigacion("Otra | Cosa | EDP", res, ["publico"], {})


def test_asesor_y_ficha_distinguen_publico_y_tendencia():
    cat = _cat()
    cat["publico"] = ["Unisex", "Masculino", None]
    cat["tendencia_olfativa"] = ["Masculina", None, None]
    ctx = H.Contexto(cat, _offers(), _d(), {}, {}, HOY)
    r = H.buscar_catalogo(ctx, {"publico": "Unisex con tendencia masculina"})
    assert [p["nombre"] for p in r["perfumes"]] == ["212 Men NYC"] and r["perfumes"][0]["publico"] == "Unisex" and r["perfumes"][0]["tendencia_olfativa"] == "Masculina"
    assert H.buscar_catalogo(ctx, {"publico": "Masculino + Unisex"})["coincidencias_totales"] == 2
    res, error = H.ejecutar("buscar_catalogo", {"publico": "Hombres"}, ctx)                 # valores fuera de la lista se rechazan
    assert error and "publico" in res["error"]


def test_paginas_con_filtros_extendidos_cargan_en_los_tres_modos():
    at = AppTest.from_file(APP, default_timeout=90).run()
    for pag, key in (("views/catalogo.py", "f_pub"), ("views/deseos.py", "dw_pub"), ("views/coleccion.py", "col_pub")):
        at.switch_page(pag).run()
        for f in ("Masculino + Unisex", "Unisex con tendencia femenina"):
            try:
                at.selectbox(key=key).set_value(f).run()
            except KeyError:
                break                                                                   # lista de deseos / colección vacías en la carpeta temporal
            assert not at.exception, (pag, f)
    at.switch_page("views/descubrir.py").run()
    for modo in ("deseos", "catalogo", "nuevos"):
        at.radio(key="ds_modo").set_value(modo).run()
        at.selectbox(key="ds_pub").set_value("Unisex con tendencia masculina").run()
        assert not at.exception, modo
