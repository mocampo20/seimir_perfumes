"""Descubrir perfumes: tres modos, búsqueda web obligatoria en el descubrimiento externo, exclusiones y fuentes (respuestas simuladas)."""
import json

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from scentpilot import descubrimiento as dsc, ia, personal, usuario

from pathlib import Path   # noqa: E402

PAGINA = str(Path(__file__).resolve().parents[1] / "views" / "descubrir.py")
FUENTES = [{"titulo": "Reseña olfativa", "url": "https://resenas.example/nuevo", "consultado": "2026-12-13"},
           {"titulo": "Casa", "url": "https://casa.example/otro", "consultado": "2026-12-13"}]
RESP = {"externas": [
    {"nombre": "Nuevo Aroma", "marca": "Casa X", "concentracion": "Eau de Parfum", "motivo": "Cítrico con madera. Cuesta $1,200 MXN en oferta.",
     "respaldo": ["https://resenas.example/nuevo"]},
    {"nombre": "Bleu de Chanel Parfum", "marca": "Chanel", "concentracion": "Parfum", "motivo": "Ya existe", "respaldo": ["https://casa.example/otro"]},
    {"nombre": "Sin Fuente", "marca": "Casa Y", "concentracion": None, "motivo": "x", "respaldo": ["https://inventada.example"]},
    {"nombre": "Nuevo Aroma", "marca": "Casa X", "concentracion": "EDT", "motivo": "duplicado", "respaldo": ["https://resenas.example/nuevo"]}],
    "advertencias": []}
CAT = pd.DataFrame([{"marca": "Chanel", "perfume": "Bleu de Chanel"}, {"marca": "Afnan", "perfume": "9PM"}])


@pytest.fixture
def real(monkeypatch):
    monkeypatch.setenv("SCENTPILOT_MODE", "AI_ENABLED")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "clave-falsa-de-prueba")
    ia.guardar_limites({"limite_solicitudes_dia": 50})


def prov(texto, fuentes, n, busquedas=2):
    def f(cfg, system, user, max_salida, busqueda):
        n.append({"busqueda": busqueda, "system": system, "user": json.loads(user)})
        return ia.Respuesta(json.dumps(texto), 1000, 500, busquedas, fuentes, cfg.modelo)
    return f


def test_externos_exigen_busqueda_y_no_caen_a_catalogo(real):
    n = []
    with pytest.raises(ia.ErrorIA) as e:                                         # el modelo respondió sin buscar ni citar fuentes
        ia.descubrir_externos({"p": 1}, [], set(), llamar=prov(RESP, [], n, busquedas=0))
    assert e.value.codigo == "sin_busqueda" and n[0]["busqueda"] is True and ia.resumen_uso()["total"] == 1   # el intento sí se contó
    assert ia.descubrir_externos({"p": 1}, [], set(), solo_cache=True) is None   # y no se guardó nada


def test_externos_filtran_registrados_duplicados_sin_fuente_y_comercial(real):
    n = []
    r = ia.descubrir_externos({"p": 1}, dsc.lista_excluidos(CAT), dsc.identidades_registradas(CAT), llamar=prov(RESP, FUENTES, n))
    assert r.origen == "ia" and [x["nombre"] for x in r.datos["externas"]] == ["Nuevo Aroma"]
    x = r.datos["externas"][0]
    assert x["concentracion"] == "EDP" and x["fuentes"][0]["url"] == "https://resenas.example/nuevo" and x["fuentes"][0]["consultado"] == "2026-12-13"
    assert x["motivo"] == "Cítrico con madera."                                  # sin precios ni ofertas
    assert r.datos["descartados"] == {"ya_registrados": 1, "sin_fuente": 1, "duplicados": 1, "otro_publico": 0, "sin_publico": 0}
    assert "Bleu de Chanel" in n[0]["user"]["ya_registrados"]["Chanel"] and "nunca busques ni menciones precios" in n[0]["system"]
    # misma consulta: sale de la caché sin gastar; forzar vuelve a consultar
    assert ia.descubrir_externos({"p": 1}, [], set(), solo_cache=True).origen == "cache"
    assert ia.descubrir_externos({"p": 1}, [], set(), llamar=prov(RESP, FUENTES, n)).origen == "cache" and len(n) == 1
    ia.descubrir_externos({"p": 1}, [], set(), forzar=True, llamar=prov(RESP, FUENTES, n))
    assert len(n) == 2


def test_recomendar_catalogo_y_deseos_no_usan_la_web_ni_favorecen_metadatos(real):
    n = []
    txt = {"catalogo": [{"clave": "A", "motivo": "m", "respaldo": "criterios_generales"}], "advertencias": []}
    ia.recomendar([{"clave": "A"}], {"c": 1}, "deseos", llamar=prov(txt, [], n, 0))
    ia.recomendar([{"clave": "A"}], {"c": 1}, "catalogo", llamar=prov(txt, [], n, 0))
    assert all(x["busqueda"] is False for x in n)
    assert "No favorezcas un perfume solo porque tenga más datos" in n[0]["system"] and "LISTA DE DESEOS" in n[0]["system"]


def test_muestra_equilibrada_reparte_por_marca_y_no_por_metadatos():
    c = pd.DataFrame([{"clave": f"{m}|{i}", "marca": m, "perfume": str(i)} for m in "ABC" for i in range(10)])
    s = dsc.muestra_equilibrada(c, 9, "x")
    assert len(s) == 9 and s["marca"].value_counts().to_dict() == {"A": 3, "B": 3, "C": 3}
    assert dsc.muestra_equilibrada(c, 9, "x")["clave"].tolist() == s["clave"].tolist()               # reproducible
    assert dsc.muestra_equilibrada(c, 9, "otra")["clave"].tolist() != s["clave"].tolist()


def test_pagina_modos_y_mensajes(real, monkeypatch):
    n = []

    def f(cfg, system, user, max_salida, busqueda):
        n.append(busqueda)
        return ia.Respuesta(json.dumps(RESP), 100, 100, 1, FUENTES, cfg.modelo)

    monkeypatch.setattr(ia, "llamar_anthropic", f)
    at = AppTest.from_file(PAGINA, default_timeout=90).run()
    assert not at.exception and not n                                              # navegar no consulta
    at.radio(key="ds_modo").set_value("nuevos").run()
    assert not at.exception and not n and any(b.label == "Descubrir perfumes nuevos" for b in at.button)
    [b for b in at.button if b.label == "Descubrir perfumes nuevos"][0].click().run()
    assert not at.exception and n == [True]
    assert any("Nuevo Aroma" in m.value for m in at.markdown)
    assert [c for c in at.checkbox if c.key == "ds_ok_0"] and all(b.disabled for b in at.button if b.label == "Agregar al catálogo")   # exige confirmar
    at.run()
    assert n == [True]                                                             # re-ejecutar no vuelve a consultar


def test_modo_simulado_no_sustituye_por_catalogo(monkeypatch):
    at = AppTest.from_file(PAGINA, default_timeout=90).run()
    at.radio(key="ds_modo").set_value("nuevos").run()
    assert not at.exception and any("requiere la IA real" in w.value for w in at.warning)
    assert all(b.disabled for b in at.button if b.label == "Descubrir perfumes nuevos")
    assert not any(b.label.startswith("Agregar a deseos") for b in at.button)


# ------------------------------------------------------------------ público objetivo
def test_filtro_publico_en_catalogo_y_externos(real):
    c = pd.DataFrame([{"perfume": "A", "marca": "M", "publico": "Masculino"}, {"perfume": "B", "marca": "M", "publico": None},
                      {"perfume": "C", "marca": "M", "publico": "Unisex"}])
    assert usuario.filtrar(c, publico="Masculino")["perfume"].tolist() == ["A"]                  # sin clasificar queda fuera
    assert len(usuario.filtrar(c)) == 3 and usuario.PUBLICOS[0] == "Cualquiera"
    items = [{"nombre": "N1", "marca": "Z", "concentracion": None, "motivo": "ok.", "respaldo": ["https://resenas.example/nuevo"], "publico": p}
             for p in ("Masculino", "Femenino", None)]
    for i, x in enumerate(items):
        x["nombre"] = f"N{i}"
    ok, desc = dsc.filtrar_externas(items, FUENTES, set(), "Masculino")
    assert [x["nombre"] for x in ok] == ["N0"] and ok[0]["publico"] == "Masculino" and desc["otro_publico"] == 1 and desc["sin_publico"] == 1
    todos, _ = dsc.filtrar_externas(items, FUENTES, set())
    assert len(todos) == 3 and todos[2]["publico"] is None                                        # nunca se inventa


def test_publico_en_la_huella_el_prompt_y_el_validador(real):
    n = []
    resp = {"externas": [{"nombre": "Nuevo", "marca": "Casa X", "concentracion": "EDP", "motivo": "Fresco.", "publico": "Raro",
                          "respaldo": ["https://resenas.example/nuevo"]}], "advertencias": []}
    for pub in ("Masculino", "Femenino"):
        ctx = {"p": 1, "filtros": {"publico": pub}}
        r = ia.descubrir_externos(ctx, [], set(), llamar=prov(resp, FUENTES, n))
        assert n[-1]["user"]["contexto"]["filtros"]["publico"] == pub and "filtros.publico" in n[-1]["system"]
    assert len(n) == 2                                                                            # otro público = otra huella = consulta nueva
    assert r.datos["externas"] == [] or r.datos["externas"][0]["publico"] is None                  # valor inválido no pasa; con filtro se descarta
    assert ia.descubrir_externos({"p": 1, "filtros": {"publico": "Masculino"}}, [], set(), solo_cache=True).origen == "cache"


# ------------------------------------------------------------------ contexto de pertenencia y textos completos
def test_terminar_natural():
    largo = "Es fresco y cítrico. " * 40
    t = ia.terminar_natural(largo, 100)
    assert len(t) <= 100 and t.endswith(".") and t == t.strip()
    assert ia.terminar_natural("Una frase completa.") == "Una frase completa."
    assert ia.terminar_natural("Primera oración completa. Segunda cortada a mita") == "Primera oración completa."   # texto viejo truncado
    assert ia.terminar_natural("palabra " * 80, 60).endswith("…") and ia.terminar_natural("   ") is None


def test_recomendaciones_largas_no_se_truncan_a_media_frase(real):
    motivo = ("Aporta frescura cítrica que equilibra tu colección. " * 12).strip()
    txt = {"catalogo": [{"clave": "A", "motivo": motivo, "respaldo": "datos_disponibles"}], "advertencias": ["Dato incompleto. " * 40]}
    r = ia.recomendar([{"clave": "A"}], {"c": 1}, llamar=prov(txt, [], [], 0))
    m = r.datos["catalogo"][0]["motivo"]
    assert len(m) <= 500 and m.endswith(".") and all(a.endswith(".") and len(a) <= 300 for a in r.datos["advertencias"])


def test_el_contexto_distingue_posesion_deseos_y_catalogo(real, monkeypatch):
    k_pos, k_des = "Chanel | Bleu de Chanel | Parfum", "Afnan | 9PM Night Out | Extrait"
    d = personal._nuevo()
    d["coleccion"].append({"id": "b1", "clave": k_pos, "tipo": "Compra", "ml": 100, "fecha": None, "notas": "", "compra_id": None})
    d["deseos"].append({"clave": k_des, "prioridad": "Alta", "precio_objetivo": None, "notas": "", "agregado": "2026-12-01"})
    personal.guardar(d)
    n = []

    def f(cfg, system, user, max_salida, busqueda):
        n.append({"system": system, "user": json.loads(user)})
        return ia.Respuesta(json.dumps({"catalogo": [], "advertencias": []}), 10, 10, 0, [], cfg.modelo)

    monkeypatch.setattr(ia, "llamar_anthropic", f)
    at = AppTest.from_file(PAGINA, default_timeout=90).run()
    at.radio(key="ds_modo").set_value("deseos").run()                       # candidatos = lista de deseos (determinista)
    [b for b in at.button if b.label == "Obtener recomendaciones"][0].click().run()
    assert not at.exception and len(n) == 1
    u = n[0]["user"]
    assert u["contexto"]["perfumes_que_posee"]["perfumes_unicos"] == 1 and "perfumes" not in u["contexto"]["perfumes_que_posee"]      # resumen, no fichas
    assert u["contexto"]["perfumes_en_lista_de_deseos"] == []                # en este modo los candidatos YA son la lista de deseos
    estados = {c["clave"]: c["estado"] for c in u["candidatos"]}
    assert estados == {k_des: "en_lista_de_deseos"}
    assert "coleccion" not in u["contexto"] and "SOLO lo descrito en 'perfumes_que_posee'" in n[0]["system"]


def test_pagina_publico_por_defecto_y_sin_inventar_clasificaciones():
    at = AppTest.from_file(PAGINA, default_timeout=90).run()
    assert at.selectbox(key="ds_pub").value == "Cualquiera" and at.selectbox(key="ds_pub").options == usuario.PUBLICOS and len(usuario.PUBLICOS) == 9
    at.selectbox(key="ds_pub").set_value("Masculino").run()
    assert not at.exception and not any(b.label == "Obtener recomendaciones" for b in at.button)    # el catálogo importado no trae público: nada se asume
    assert any("sin clasificación de público" in c.value for c in at.caption)
