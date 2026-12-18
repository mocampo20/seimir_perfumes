"""Asesor conversacional: respuestas en prosa (nunca JSON crudo), tarjetas, cobertura de la colección y presupuesto de contexto."""
import json
from pathlib import Path

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from scentpilot import asesor, herramientas as H, ia, personal, usuario
from scentpilot.state import get_all
from tests.test_asesor import HOY, Prov, fin, real, uso  # noqa: F401

APP = str(Path(__file__).resolve().parents[1] / "app.py")
JSON_ANTIGUO = """```json
{
  "recomendacion": {"opcion_principal": "Le Male Elixir (Jean Paul Gaultier, Parfum, 100 ml)",
                    "alternativas": ["Le Beau Narcisse (EDP): ambarada", "Impact: más fresca"]},
  "razonamiento": "Es una sugerencia general basada en la familia olfativa, no en tus gustos.",
  "datos_en_los_que_se_apoya": ["Tu colección (80 perfumes)."],
  "limitaciones": ["No conozco el clima de hoy."],
  "preguntas_para_afinar": ["¿Para qué ocasión es?"],
  "sugerencia_para_la_app": "Marca tus favoritos."
}
```"""


def test_presentar_convierte_json_guardado_en_prosa_sin_nombres_tecnicos():
    t = asesor.presentar(JSON_ANTIGUO)
    for tecnico in ("{", "}", "```", "opcion_principal", "razonamiento", "datos_en_los_que_se_apoya", "_"):
        assert tecnico not in t, tecnico
    assert "**Mi sugerencia principal:** Le Male Elixir" in t and "- Le Beau Narcisse (EDP): ambarada" in t and "**Para afinar mi recomendación**" in t
    assert asesor.presentar("Hola, **prueba**.") == "Hola, **prueba**." and asesor.presentar('{"resumen": "Hola", "otro_dato": ["a", "b"]}').startswith("Hola")
    assert asesor.presentar("```json\n{roto\n```") == "{roto"                                # JSON inválido: se quita la valla, nada se inventa
    assert asesor.presentar("") == ""


def test_el_asesor_ya_no_hereda_la_orden_de_responder_en_json():
    assert "SOLO con un objeto JSON" in ia.SISTEMA and "SOLO con un objeto JSON" not in asesor.SISTEMA_ASESOR      # el resto de la IA sigue igual
    s = asesor.SISTEMA_ASESOR
    assert "NO respondes con JSON" in s and "No supongas clima" in s and "nunca afirmes que analizaste toda la colección" in s


def _coleccion_de_80():
    cat = get_all()[1]
    for i in range(80):
        ok, k = usuario.agregar_perfume(f"Aroma Largo Sintético {i}", f"Casa {i % 7}", "EDP", [100], cat)
        usuario.guardar_meta(k, {"familia": "Amaderada" if i % 2 else "Cítrica", "acordes": ["ámbar", "cuero", "madera", "vainilla"]} if i % 5 else {})
        personal.agregar_botella(k, "Ya lo tenía", 100, None, "", f"b{i}")
    return get_all()[1]


def test_busca_en_toda_la_coleccion_con_filas_compactas_y_declara_lo_recortado():
    cat = _coleccion_de_80()
    ctx = H.Contexto(cat, pd.DataFrame(), personal.cargar(), {}, {}, HOY)
    r, err = H.ejecutar("obtener_coleccion", {"familia": "Cítrica", "limite": 40}, ctx, max_chars=asesor.MAX_RESULTADO)
    assert not err and r["perfumes_unicos"] == 80 and r["coincidencias"] == 32 and r["mostrados"] == 32 and r["hay_mas"] is False    # filtra sobre las 80
    assert r["coleccion_completa"]["con_familia"] == 64 and all(p["familia"] == "Cítrica" for p in r["perfumes"])
    p1, _ = H.ejecutar("obtener_coleccion", {"limite": 25}, ctx, max_chars=asesor.MAX_RESULTADO)
    p4, _ = H.ejecutar("obtener_coleccion", {"limite": 25, "desplazamiento": 75}, ctx)
    assert p1["hay_mas"] and p1["mostrados"] == 25 and p4["mostrados"] == 5 and not p4["hay_mas"]                     # paginación completa
    assert len(json.dumps(p1, ensure_ascii=False)) < 6000
    # un resultado que no cabe se recorta por filas completas y lo declara (JSON siempre válido)
    g, err = H.ejecutar("obtener_coleccion", {"limite": 40}, ctx, max_chars=3000)
    assert not err and "truncado" not in g and g["resultado_recortado"]["mostrados"] == g["mostrados"] < 40 and g["hay_mas"]
    assert len(json.dumps(g, ensure_ascii=False)) <= 3000
    assert H.ejecutar("buscar_catalogo", {"estado": "lo_tengo", "limite": 3, "desplazamiento": 2}, ctx)[0]["mostrados"] == 3


def test_el_mensaje_registra_la_cobertura_parcial_sin_nuevas_solicitudes(real):
    cat = _coleccion_de_80()
    ctx = H.Contexto(cat, pd.DataFrame(), personal.cargar(), {}, {}, HOY)
    cid = asesor.nueva_conversacion()
    prov = Prov(uso("obtener_coleccion", {"limite": 10}), fin("Revisé solo una parte de tu colección: **Casa 1 – Aroma Largo Sintético 1**."))
    r = asesor.responder(cid, "¿Qué uso hoy?", ctx, proveedor=prov)
    h = r["asistente"]["herramientas"][0]
    assert h["parcial"] == "10 de 80" and len(prov.llamadas) == 2 and r["asistente"]["llamadas"] == 2                    # sin consultas extra para compensar


def test_pagina_muestra_prosa_tarjetas_y_detalles_sin_json_ni_api(tmp_path):
    cat = get_all()[1]
    k = cat.iloc[0]
    claves = [k["clave"]]
    personal.agregar_botella(k["clave"], "Ya lo tenía", 100, None, "", "b1")
    personal.agregar_deseo(k["clave"])                                                                              # tiene y desea recomprar: ambos estados
    msg = {"id": "m2", "rol": "asistente", "origen": "ia", "fecha": "2026-12-13T10:00:00", "modelo": "claude-sonnet-5-5", "costo_usd": 0.01, "llamadas": 2,
           "herramientas": [{"nombre": "obtener_coleccion", "args": {}, "error": False, "parcial": "25 de 80"}], "claves": claves,
           "texto": json.dumps({"recomendacion": {"opcion_principal": f"{k['perfume']} ({k['marca']})", "alternativas": []}, "razonamiento": "Va bien."}, ensure_ascii=False)}
    d = {"activa": "c1", "conversaciones": [{"id": "c1", "titulo": "Prueba", "creada": "2026-12-13T09:00:00", "mensajes": [
        {"id": "m1", "rol": "usuario", "texto": "¿Qué uso?", "fecha": "2026-12-13T09:59:00"}, msg]}]}
    personal.escribir_json(usuario.USER / "asesor.json", d)
    at = AppTest.from_file(APP, default_timeout=90).run()
    at.switch_page("views/asesor.py").run()
    assert not at.exception
    md = " ".join(m.value for m in at.markdown)
    assert "opcion_principal" not in md and "```" not in md and "Mi sugerencia principal" in md                        # prosa, no JSON
    assert "Lo tengo" in md and "En deseos" in md                                                                    # tarjeta con ambos estados
    assert any(b.label == "Ver ficha" for b in at.button) and any("Detalles de esta respuesta" in e.label for e in at.expander)
    assert any("solo se revisó una parte" in c.value and "25 de 80" in c.value for c in at.caption)                   # no finge cobertura total
    assert json.loads((usuario.USER / "asesor.json").read_text(encoding="utf-8"))["conversaciones"][0]["mensajes"][1]["texto"].startswith("{")   # el original se conserva
