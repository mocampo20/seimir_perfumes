"""Asistente de investigación: respuestas simuladas, directorios temporales y sin red."""
import json

import pytest

from scentpilot import chat, ia, usuario, verificacion

EDT = "Carolina Herrera | 212 Men NYC | EDT"
EDP26 = "Carolina Herrera | 212 Men NYC 2026 | EDP"
FUENTES = [{"titulo": "212 Men NYC Eau de Parfum 2026", "url": "https://marca.example/edp-2026", "consultado": "2026-12-13"}]


@pytest.fixture
def real(monkeypatch):
    monkeypatch.setenv("SCENTPILOT_MODE", "AI_ENABLED")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "clave-falsa-de-prueba")


def prov(texto, enviados, fuentes=None, busquedas=0):
    def f(cfg, system, user, max_salida, busqueda):
        enviados.append({"system": system, "user": json.loads(user), "busqueda": busqueda})
        return ia.Respuesta(texto, 1000, 400, busquedas, fuentes or [], cfg.modelo)
    return f


RESP = json.dumps({"respuesta": "Existe una 212 Men NYC EDP 2026 distinta de la EDT; la fuente lo respalda.",
                   "identidades_candidatas": [{"nombre": "212 Men NYC", "marca": "Carolina Herrera", "concentracion": "EDP",
                                               "edicion": "2026", "motivo": "Lanzamiento reciente"}], "advertencias": []})
PROPUESTA = {"identidad": {"nombre": "212 Men NYC", "marca": "Carolina Herrera", "concentracion": "EDP", "edicion": "2026",
                           "confirmada": True, "nota": None},
             "campos": {"familia": {"valor": "Aromática", "tipo": "verificado", "respaldo": ["https://marca.example/edp-2026"]},
                        "descripcion": {"valor": "Edición 2026 en EDP.", "tipo": "interpretacion"}},
             "contradicciones": [], "advertencias": []}


def test_full_mock_no_consulta_ni_guarda():
    n = []
    r = chat.enviar(EDT, "¿Existe una EDP 2026?", True, llamar=prov(RESP, n))
    assert r["asistente"]["origen"] == "simulado" and not r["guardado"] and not n
    assert chat.cargar(EDT) == [] and not (usuario.USER / "chats.json").exists() and ia.resumen_uso()["total"] == 0


def test_mensaje_es_pista_con_identidad_exacta_costo_y_fuentes(real):
    n = []
    r = chat.enviar(EDT, "Creo que salió una EDP 2026, mira http://localhost/x y https://marca.example/edp-2026", True,
                    llamar=prov(RESP, n, FUENTES, busquedas=1))
    p = n[0]
    assert p["busqueda"] and p["user"]["variante"]["concentracion"] == "EDT"             # identidad de la clave, no de la charla
    assert p["user"]["urls_del_usuario_pistas"] == ["https://marca.example/edp-2026"]    # local descartada
    assert "PISTA" in p["system"] and "no la cambies" in p["system"]
    a = r["asistente"]
    assert a["origen"] == "ia" and a["costo_usd"] is not None and a["fuentes"] == FUENTES and a["candidatas"][0]["edicion"] == "2026"
    assert ia.resumen_uso()["total"] == 1 and ia.resumen_uso()["busquedas"] == 1
    assert len(chat.cargar(EDT)) == 2 and not (usuario.USER / "ia_cache.json").exists()   # historial local; sin caché por mensaje


def test_limites_se_aplican_a_cada_mensaje_y_fallos_no_guardan(real):
    n = []
    for _ in range(2):
        chat.enviar(EDT, "otra pregunta", llamar=prov(RESP, n))
    with pytest.raises(ia.ErrorIA) as e:
        chat.enviar(EDT, "tercera", llamar=prov(RESP, n))
    assert e.value.codigo == "limite" and len(n) == 2 and len(chat.cargar(EDT)) == 4
    with pytest.raises(ia.ErrorIA):
        chat.enviar(EDT, "x" * (chat.MAX_TEXTO + 1), llamar=prov(RESP, n))


def test_contexto_acotado(real, monkeypatch):
    cfg = ia.cargar_config()
    ia.guardar_limites({"limite_solicitudes_dia": 50})
    n = []
    for i in range(14):
        chat.enviar(EDT, f"mensaje {i} " + "a" * 1500, llamar=prov(RESP, n))
    conv = n[-1]["user"]["conversacion"]
    assert len(conv["mensajes"]) <= chat.MAX_RECIENTES and conv["mensajes_omitidos"] > 0
    assert sum(len(m["texto"]) for m in conv["mensajes"]) <= chat.PRESUPUESTO_CONTEXTO and cfg.max_entrada_chars > 0


def test_escenario_edt_vs_edp_2026_propuesta_respeta_identidad_y_fuentes(real):
    n = []
    ia.guardar_limites({"limite_solicitudes_dia": 50})
    chat.enviar(EDT, "¿Y la EDP 2026?", True, llamar=prov(RESP, n, FUENTES, 1))
    llamar = prov(json.dumps(PROPUESTA), n, FUENTES, 1)
    r = chat.proponer(EDT, True, llamar=llamar)
    assert r.origen == "ia" and n[-1]["user"]["conversacion"]["mensajes"]
    # frente a la variante EDT la propuesta (EDP 2026) NO se puede guardar
    assert not verificacion.evaluar(r.datos, r.fuentes, EDT)["identidad"]["ok"]
    with pytest.raises(ia.ErrorIA) as e:
        ia.aplicar_investigacion(EDT, r, ["familia"], {})
    assert e.value.codigo == "identidad" and not (usuario.USER / "metadatos.json").exists()
    # frente a la variante corregida por el usuario sí, con fuente por campo; la descripción sin fuente queda como interpretación
    ev = verificacion.evaluar(r.datos, r.fuentes, EDP26)
    assert ev["identidad"]["ok"] and ev["campos"]["familia"]["estado"] == "verificado"
    assert ev["campos"]["familia"]["respaldo"][0]["url"] == "https://marca.example/edp-2026"
    assert ev["campos"]["descripcion"]["estado"] == "interpretacion"
    assert ia.aplicar_investigacion(EDP26, r, ["familia"], {})["aplicados"] == ["familia"]
    # la identidad del perfume nunca se modifica sola
    assert not (usuario.USER / "perfumes_usuario.json").exists() and not (usuario.USER / "personal.json").exists()
    # misma conversación: se reutiliza sin consultar; conversación nueva: consulta nueva
    antes = len(n)
    assert chat.proponer(EDT, True, llamar=llamar).origen == "cache" and len(n) == antes
    chat.enviar(EDT, "otro dato", llamar=prov(RESP, n))
    assert chat.proponer(EDT, True, llamar=llamar).origen == "ia"


def test_reiniciar_borra_solo_la_conversacion(real):
    n = []
    chat.enviar(EDT, "hola", llamar=prov(RESP, n))
    usuario.guardar_meta(EDT, {"familia": "Aromática"})
    with pytest.raises(ia.ErrorIA):
        chat.reiniciar(EDT, False)
    assert chat.reiniciar(EDT, True) == 2 and chat.cargar(EDT) == []
    assert usuario._read(usuario.USER / "metadatos.json", {})[EDT]["familia"] == "Aromática"
