"""Pruebas del servicio de IA: proveedores falsos, directorios temporales, sin red ni claves reales."""
import json

import pandas as pd
import pytest

from scentpilot import adn, ia, personal, usuario


@pytest.fixture(autouse=True)
def entorno(tmp_path, monkeypatch):
    for v in ("ANTHROPIC_API_KEY", "SCENTPILOT_MODE", "SCENTPILOT_MODEL"):
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setattr(ia, "ENV_FILE", tmp_path / "no_existe.env")
    ia._en_curso.clear()
    return tmp_path / "personal_user"


def real(monkeypatch, clave=True):
    monkeypatch.setenv("SCENTPILOT_MODE", "AI_ENABLED")
    if clave:
        monkeypatch.setenv("ANTHROPIC_API_KEY", "clave-falsa-de-prueba")


def prov(texto, entrada=1000, salida=500, busquedas=0, fuentes=None, contador=None):
    def f(cfg, system, user, max_salida, busqueda):
        if contador is not None:
            contador.append(1)
        return ia.Respuesta(texto, entrada, salida, busquedas, fuentes or [], cfg.modelo)
    return f


ADN = json.dumps({"resumen": "ok", "familias": "x", "recomendaciones": ["a"]})


def test_full_mock_nunca_llama_al_proveedor(entorno):
    n = []
    r = ia.interpretar_adn({"a": 1}, llamar=prov(ADN, contador=n))
    assert r.origen == "simulado" and not n
    assert not (entorno / "ia_uso.json").exists() and not (entorno / "ia_cache.json").exists()


def test_modo_invalido_cae_a_mock(monkeypatch):
    monkeypatch.setenv("SCENTPILOT_MODE", "otra_cosa")
    assert ia.cargar_config().modo == "FULL_MOCK"


def test_sin_clave(monkeypatch):
    real(monkeypatch, clave=False)
    with pytest.raises(ia.ErrorIA) as e:
        ia.interpretar_adn({"a": 1}, llamar=prov(ADN))
    assert e.value.codigo == "sin_clave"


def test_exito_cache_y_registro_de_uso(monkeypatch, entorno):
    real(monkeypatch)
    n = []
    r1 = ia.interpretar_adn({"a": 1}, llamar=prov(ADN, contador=n))
    r2 = ia.interpretar_adn({"a": 1}, llamar=prov(ADN, contador=n))
    assert r1.origen == "ia" and r2.origen == "cache" and len(n) == 1          # reutiliza si los datos no cambian
    u = ia.resumen_uso()
    assert u["total"] == 1 and u["entrada"] == 1000 and u["salida"] == 500
    assert u["registros"][0]["costo_usd"] == pytest.approx(1000 / 1e6 * 2 + 500 / 1e6 * 10)    # tarifa de claude-sonnet-5-5
    r3 = ia.interpretar_adn({"a": 1}, forzar=True, llamar=prov(ADN, contador=n))
    assert r3.origen == "ia" and len(n) == 2                                    # actualización manual


def test_cache_desactualizada_cuando_cambian_datos(monkeypatch):
    real(monkeypatch)
    ia.interpretar_adn({"a": 1}, llamar=prov(ADN))
    assert ia.consultar_cache("adn", ia.huella({"a": 1})).vigente
    assert not ia.consultar_cache("adn", ia.huella({"a": 2})).vigente
    n = []
    assert ia.interpretar_adn({"a": 2}, llamar=prov(ADN, contador=n)).origen == "ia" and n      # datos nuevos => nueva consulta


def test_costo_sin_tarifa_no_se_inventa(monkeypatch):
    real(monkeypatch)
    monkeypatch.setenv("SCENTPILOT_MODEL", "modelo-desconocido")
    ia.interpretar_adn({"a": 1}, llamar=prov(ADN))
    u = ia.resumen_uso()
    assert u["registros"][0]["costo_usd"] is None and u["sin_tarifa"] == 1 and u["gasto_mes"] == 0


def test_busqueda_suma_cargo_configurable():
    cfg = ia.Config()
    base = ia.estimar_costo(cfg, cfg.modelo, 0, 0, 0)
    assert ia.estimar_costo(cfg, cfg.modelo, 0, 0, 3) - base == pytest.approx(0.03)


@pytest.mark.parametrize("texto", ["no es json", "[1,2]", "{roto"])
def test_respuesta_invalida(monkeypatch, texto):
    real(monkeypatch)
    with pytest.raises(ia.ErrorIA) as e:
        ia.interpretar_adn({"a": 1}, llamar=prov(texto))
    assert e.value.codigo == "respuesta_invalida"
    assert ia.resumen_uso()["total"] == 1                                       # los tokens consumidos sí se registran
    assert ia.consultar_cache("adn") is None                                    # lo inválido no se cachea


def test_json_en_bloque_markdown_y_texto_extra(monkeypatch):
    real(monkeypatch)
    r = ia.interpretar_adn({"a": 1}, llamar=prov("Aquí va:\n```json\n" + ADN + "\n```"))
    assert r.datos["resumen"] == "ok"


@pytest.mark.parametrize("exc,codigo", [("AuthenticationError", "auth"), ("RateLimitError", "limite_proveedor"),
                                        ("APIConnectionError", "red"), ("APITimeoutError", "red"),
                                        ("BadRequestError", "solicitud"), ("InternalServerError", "proveedor")])
def test_errores_del_proveedor_se_traducen(monkeypatch, exc, codigo):
    real(monkeypatch)
    err = type(exc, (Exception,), {})("secreto-que-no-debe-aparecer")

    def malo(*a):
        raise err
    with pytest.raises(ia.ErrorIA) as e:
        ia.interpretar_adn({"a": 1}, llamar=malo)
    assert e.value.codigo == codigo and "secreto" not in e.value.mensaje
    assert ia.resumen_uso()["total"] == 0
    assert not ia._en_curso                                                     # el candado se libera tras el error


def test_duplicado_en_curso(monkeypatch):
    real(monkeypatch)
    ia._en_curso.add("adn")
    with pytest.raises(ia.ErrorIA) as e:
        ia.interpretar_adn({"a": 1}, llamar=prov(ADN))
    assert e.value.codigo == "en_curso"


def test_limite_diario_y_mensual(monkeypatch, entorno):
    real(monkeypatch)
    ia.guardar_limites({"limite_solicitudes_dia": 1})
    ia.interpretar_adn({"a": 1}, llamar=prov(ADN))
    n = []
    with pytest.raises(ia.ErrorIA) as e:
        ia.interpretar_adn({"a": 2}, llamar=prov(ADN, contador=n))
    assert e.value.codigo == "limite" and not n and "local" in e.value.mensaje
    ia.guardar_limites({"limite_solicitudes_dia": 50, "limite_gasto_mensual_usd": 0.0})
    with pytest.raises(ia.ErrorIA) as e:
        ia.interpretar_adn({"a": 3}, llamar=prov(ADN, contador=n))
    assert e.value.codigo == "limite" and not n


def test_entrada_demasiado_grande(monkeypatch):
    real(monkeypatch)
    n = []
    with pytest.raises(ia.ErrorIA) as e:
        ia.interpretar_adn({"a": "x" * 30000}, llamar=prov(ADN, contador=n))
    assert e.value.codigo == "entrada_grande" and not n


def test_la_clave_no_se_guarda_en_archivos(monkeypatch, entorno):
    real(monkeypatch)
    ia.interpretar_adn({"a": 1}, llamar=prov(ADN))
    ia.guardar_limites({"limite_solicitudes_dia": 5})
    for f in entorno.iterdir():
        assert "clave-falsa-de-prueba" not in f.read_text(encoding="utf-8")


def test_cargar_env_solo_variables_permitidas(tmp_path, monkeypatch):
    f = tmp_path / ".env"
    f.write_text("SCENTPILOT_MODE=AI_ENABLED\nOTRA=1\n# c\n", encoding="utf-8")
    monkeypatch.delenv("OTRA", raising=False)
    ia.cargar_env(f)
    import os
    assert os.environ.get("SCENTPILOT_MODE") == "AI_ENABLED" and "OTRA" not in os.environ
    monkeypatch.delenv("SCENTPILOT_MODE")


# ------------------------------------------------------------------ investigación
INV = {"identidad": {"nombre": "X", "marca": "Y", "concentracion": "EDP", "confirmada": True, "nota": None},
       "campos": {"familia": {"valor": "Amaderada", "tipo": "verificado"},
                  "acordes": {"valor": ["cítrico", "amaderado"], "tipo": "verificado"},
                  "temporadas": {"valor": ["Verano", "Inventada"], "tipo": "reportado"},
                  "duracion": {"valor": "Larga", "tipo": "reportado"},
                  "proyeccion": {"valor": "Infinita", "tipo": "reportado"}}, "advertencias": []}


def test_investigar_valida_y_no_marca_verificado_sin_fuentes(monkeypatch):
    real(monkeypatch)
    r = ia.investigar("k", "X", "Y", "EDP", usar_busqueda=False, llamar=prov(json.dumps(INV)))
    c = r.datos["campos"]
    assert c["familia"]["tipo"] == "interpretacion" and not r.datos["identidad"]["confirmada"]
    assert c["temporadas"]["valor"] == ["Verano"] and c["proyeccion"]["valor"] is None and c["duracion"]["valor"] == "Larga"
    assert c["notas_salida"]["valor"] == []                                     # no se inventan notas


def test_investigar_con_fuentes_conserva_citas(monkeypatch):
    real(monkeypatch)
    fu = [{"titulo": "Marca", "url": "https://marca.example/x", "consultado": "2026-12-11"}]
    r = ia.investigar("k", "X", "Y", "EDP", usar_busqueda=True, llamar=prov(json.dumps(INV), busquedas=2, fuentes=fu))
    assert r.datos["campos"]["familia"]["tipo"] == "verificado" and r.fuentes == fu
    assert ia.resumen_uso()["busquedas"] == 2


def test_aprobar_guarda_solo_lo_elegido_y_no_sobrescribe(monkeypatch, entorno):
    real(monkeypatch)
    k = "Y | X | EDP"
    fu = [{"titulo": "Marca X EDP", "url": "https://marca.example/x", "consultado": "2026-12-11"}]
    inv = json.loads(json.dumps(INV))
    inv["campos"]["acordes"]["respaldo"] = ["https://marca.example/x"]
    r = ia.investigar(k, "X", "Y", "EDP", usar_busqueda=True, llamar=prov(json.dumps(inv), fuentes=fu))
    existentes = {"familia": "Floral", "acordes": []}
    out = ia.aplicar_investigacion(k, r, ["familia", "acordes"], existentes)
    assert out == {"aplicados": ["acordes"], "omitidos": ["familia"], "bloqueados": {}}
    meta = usuario._read(usuario.USER / "metadatos.json", {})[k]
    assert meta == {"acordes": ["cítrico", "amaderado"]}                       # familia existente intacta; duración no aprobada
    reg = ia.datos_investigacion(k)["campos"]["acordes"]
    assert reg["estado"] == "verificado" and reg["fuentes"][0]["url"] == "https://marca.example/x"
    out = ia.aplicar_investigacion(k, r, ["familia"], existentes, sobrescribir=["familia"])
    assert out["aplicados"] == ["familia"]
    assert usuario._read(usuario.USER / "metadatos.json", {})[k]["familia"] == "Amaderada"


def test_resultado_simulado_no_se_puede_guardar(entorno):
    r = ia.investigar("k", "X", "Y", None)
    assert r.origen == "simulado"
    with pytest.raises(ia.ErrorIA):
        ia.aplicar_investigacion("k", r, ["familia"], {})
    assert not (usuario.USER / "metadatos.json").exists()


def test_recomendaciones_solo_de_candidatos(monkeypatch):
    real(monkeypatch)
    txt = json.dumps({"catalogo": [{"clave": "A", "motivo": "m", "respaldo": "datos_disponibles"},
                                   {"clave": "FANTASMA", "motivo": "m"}], "externas": []})
    r = ia.recomendar([{"clave": "A"}, {"clave": "B"}], {"c": 1}, llamar=prov(txt))
    assert [x["clave"] for x in r.datos["catalogo"]] == ["A"]


def test_consulta_valida_claves_de_coleccion(monkeypatch):
    real(monkeypatch)
    txt = json.dumps({"veredicto": "raro", "similares": [{"clave": "Z", "motivo": "x"}, {"clave": "ok", "motivo": "y"}]})
    r = ia.consultar_perfume("parecido", {"clave": "p"}, {"perfumes": [{"clave": "ok"}]}, llamar=prov(txt))
    assert r.datos["veredicto"] == "sin_datos" and [s["clave"] for s in r.datos["similares"]] == ["ok"]


# ------------------------------------------------------------------ ADN (puro Python)
def _cat(filas):
    return pd.DataFrame([{"clave": k, "perfume": k, "marca": "M", "categoria": c, "familia": f, "acordes": a,
                          "notas_salida": [], "notas_corazon": [], "notas_fondo": n} for k, c, f, a, n in filas])


def _d(claves, fav=(), val=None):
    return {"coleccion": [{"clave": k} for k in claves], "favoritos": list(fav), "valoraciones": val or {}}


def test_adn_datos_insuficientes_no_inventa():
    cat = _cat([("a", "Fresco", None, [], []), ("b", "Fresco", "Cítrica", [], [])])
    r = adn.construir(_d(["a", "b"]), cat)
    assert not r["suficiente"] and r["limitacion"] and r["familias_ausentes"] is None
    assert r["cobertura"]["con_algun_dato"] == 1 and not r["hay_preferencias"]


def test_adn_composicion_vs_preferencias_y_redundancia():
    cat = _cat([("a", "Fresco", "Cítrica", ["Cítrico", "Fresco"], []), ("b", "Fresco", "Cítrica", ["cítrico", "fresco"], []),
                ("c", "Oscuro", "Amaderada", ["Madera"], []), ("d", "Oscuro", "Floral", ["Rosa"], [])])
    r = adn.construir(_d(["a", "b", "c"], fav=["d"], val={"a": {"estrellas": 5}, "c": {"estrellas": 1, "comentario": "no"}}), cat)
    assert r["suficiente"] and dict(r["familias"])["Cítrica"] == 2
    assert dict(r["acordes"])["Cítrico"] == 2                                   # ignora mayúsculas
    assert len(r["redundancias"]) == 1 and r["redundancias"][0]["a"] == "a"
    assert "d" in r["preferencias"]["favoritos"] and "d" not in [p["clave"] for p in r["perfumes"]]   # gusta ≠ posee
    assert r["preferencias"]["valorados_bajo"] == ["c"]
    assert "Cítrica" not in r["familias_ausentes"] and "Floral" in r["familias_ausentes"]   # solo gusta, no lo posee


# ------------------------------------------------------------------ proveedor Anthropic con cliente falso (sin red)
class _N:
    def __init__(self, **k):
        self.__dict__.update(k)


def _resp(stop, bloques, ent=10, sal=5, busq=0):
    return _N(stop_reason=stop, content=bloques, usage=_N(input_tokens=ent, output_tokens=sal,
                                                          server_tool_use=_N(web_search_requests=busq)))


class _Cliente:
    def __init__(self, respuestas):
        self.llamadas, self._r = [], list(respuestas)
        self.messages = self

    def create(self, **kw):
        self.llamadas.append(kw)
        return self._r.pop(0)


def test_llamar_anthropic_busqueda_pause_turn_y_fuentes(monkeypatch):
    cita = _N(url="https://marca.example/p", title="Marca", cited_text="x")
    r1 = _resp("pause_turn", [_N(type="text", text="{\"a\":", citations=None)], busq=1)
    r2 = _resp("end_turn", [_N(type="text", text="1}", citations=[cita])], busq=1)
    c = _Cliente([r1, r2])
    monkeypatch.setattr(ia, "_crear_cliente", lambda cfg: c)
    out = ia.llamar_anthropic(ia.Config(modo="AI_ENABLED"), "sys", "usr", 1000, True)
    assert out.texto == '{"a":1}' and out.busquedas == 2 and out.entrada_tokens == 20
    assert out.fuentes[0]["url"] == "https://marca.example/p" and out.fuentes[0]["consultado"]
    kw = c.llamadas[0]
    assert kw["tools"] == [{"type": "web_search_20250305", "name": "web_search", "max_uses": 3}]
    assert kw["max_tokens"] == 1000 and kw["model"] == "claude-sonnet-5-5" and "thinking" not in kw and "temperature" not in kw
    assert kw["output_config"] == {"effort": "low"}
    assert c.llamadas[1]["messages"][-1]["role"] == "assistant"


def test_llamar_anthropic_sin_busqueda_y_rechazo(monkeypatch):
    c = _Cliente([_resp("end_turn", [_N(type="text", text="{}")])])
    monkeypatch.setattr(ia, "_crear_cliente", lambda cfg: c)
    ia.llamar_anthropic(ia.Config(modo="AI_ENABLED"), "s", "u", 500, False)
    assert "tools" not in c.llamadas[0]
    c = _Cliente([_resp("refusal", [_N(type="text", text="")])])
    monkeypatch.setattr(ia, "_crear_cliente", lambda cfg: c)
    with pytest.raises(ia.ErrorIA) as e:
        ia.llamar_anthropic(ia.Config(modo="AI_ENABLED"), "s", "u", 500, False)
    assert e.value.codigo == "rechazo"


def test_sdk_ausente_da_mensaje_claro(monkeypatch):
    import builtins, sys
    monkeypatch.delitem(sys.modules, "anthropic", raising=False)
    orig = builtins.__import__
    monkeypatch.setattr(builtins, "__import__", lambda n, *a, **k: (_ for _ in ()).throw(ImportError()) if n == "anthropic" else orig(n, *a, **k))
    with pytest.raises(ia.ErrorIA) as e:
        ia._crear_cliente.original(ia.Config())
    assert e.value.codigo == "sdk"


# ------------------------------------------------------------------ valores iniciales y salvaguarda global
def test_valores_iniciales_seguros():
    c = ia.cargar_config()
    assert c.modo == "FULL_MOCK" and not c.real
    assert c.modelo == "claude-sonnet-5-5" == ia.MODELO_DEFECTO
    assert c.limite_solicitudes_dia == 2 and c.limite_gasto_mensual_usd == 5.0
    assert ia.MODELO_ALTERNATIVO == "claude-opus-5-5" and ia.MODELO_ALTERNATIVO in c.precios


def test_opus_sigue_disponible_como_alternativa(monkeypatch):
    monkeypatch.setenv("SCENTPILOT_MODEL", "claude-opus-5-5")
    c = ia.cargar_config()
    assert c.modelo == "claude-opus-5-5"
    assert ia.estimar_costo(c, c.modelo, 1_000_000, 1_000_000) == 24.0
    assert ia.estimar_costo(c, "claude-sonnet-5-5", 1_000_000, 1_000_000) == 12.0


def test_salvaguarda_bloquea_cliente_real_aunque_haya_clave(monkeypatch):
    real(monkeypatch)                                   # modo real y clave (falsa) presentes
    with pytest.raises(AssertionError, match="cliente real"):
        ia.llamar_anthropic(ia.Config(modo="AI_ENABLED"), "s", "u", 100, False)


def test_salvaguarda_bloquea_la_red():
    import socket
    with pytest.raises(AssertionError, match="Red bloqueada"):
        socket.getaddrinfo("api.anthropic.com", 443)
    with pytest.raises(AssertionError, match="Red bloqueada"):
        socket.socket().connect(("203.0.113.10", 443))


def test_ninguna_pagina_ejecuta_ia_sin_clic():
    """Toda llamada a ia.* en las vistas está bajo un botón; no hay banderas de autoejecución entre páginas."""
    from pathlib import Path
    raiz = Path(__file__).resolve().parents[1]
    for f in list((raiz / "views").glob("*.py")) + [raiz / "scentpilot" / "ui_ia.py"]:
        assert "autorun" not in f.read_text(encoding="utf-8"), f.name
