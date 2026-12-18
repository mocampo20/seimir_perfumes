"""Descubrir con una colección del tamaño real (80 perfumes, 103 deseos): la consulta debe caber en el límite configurado en los tres modos."""
import json
from pathlib import Path

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from scentpilot import descubrimiento as dsc, ia, personal, usuario
from scentpilot.state import get_all

PAGINA = str(Path(__file__).resolve().parents[1] / "views" / "descubrir.py")
FUENTES = [{"titulo": "Reseña", "url": "https://resenas.example/nuevo", "consultado": "2026-12-13"}]
RESP = {"externas": [{"nombre": "Nuevo Aroma", "marca": "Casa X", "concentracion": "EDP", "motivo": "Cítrico con madera.",
                      "respaldo": ["https://resenas.example/nuevo"], "publico": "Unisex", "origen_publico": "oficial"}], "advertencias": []}


@pytest.fixture
def real(monkeypatch):
    monkeypatch.setenv("SCENTPILOT_MODE", "AI_ENABLED")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "clave-falsa-de-prueba")
    ia.guardar_limites({"limite_solicitudes_dia": 50})


def escala(favoritos: bool = False):
    """80 perfumes propios con metadatos olfativos, 103 deseos y un catálogo de ~300 variantes (sintético, carpeta temporal)."""
    cat = get_all()[1]
    for i in range(80):
        ok, k = usuario.agregar_perfume(f"Aroma Sintético Número {i}", f"Casa Larga Sintética {i % 9}", "EDP", [100], cat)
        usuario.guardar_meta(k, {"familia": "Amaderada oriental especiada", "acordes": ["ámbar", "vainilla", "cuero", "madera", "especias"],
                                 "notas_salida": ["bergamota", "pimienta"], "notas_corazon": ["rosa", "incienso"], "notas_fondo": ["pachulí"],
                                 "categoria": "Nicho", "descripcion": "Texto largo " * 30})
        personal.agregar_botella(k, "Ya lo tenía", 100, None, "", f"b{i}")
        if favoritos and i < 6:
            personal.toggle_favorito(k)
    for k in list(get_all()[1]["clave"])[:103]:
        personal.agregar_deseo(k)


def _captura(monkeypatch, n):
    def f(cfg, system, user, max_salida, busqueda):
        n.append({"system": system, "user": user, "busqueda": busqueda})
        return ia.Respuesta(json.dumps(RESP if busqueda else {"recomendaciones": [], "advertencias": []}), 100, 100, 1 if busqueda else 0,
                            FUENTES if busqueda else [], cfg.modelo)
    monkeypatch.setattr(ia, "llamar_anthropic", f)


@pytest.mark.parametrize("modo", ["nuevos", "catalogo", "deseos"])
def test_la_consulta_real_de_cada_modo_cabe_en_el_limite(real, monkeypatch, modo):
    escala()
    n = []
    _captura(monkeypatch, n)
    at = AppTest.from_file(PAGINA, default_timeout=120).run()
    at.radio(key="ds_modo").set_value(modo).run()
    etiqueta = "Descubrir perfumes nuevos" if modo == "nuevos" else "Obtener recomendaciones"
    [b for b in at.button if b.label == etiqueta][0].click().run()
    assert not at.exception and not [e for e in at.error if "demasiado grande" in e.value], [e.value for e in at.error]
    assert len(n) == 1                                                                     # la consulta llegó al proveedor (una sola, sin reintentos)
    tam = len(n[0]["system"]) + len(n[0]["user"])
    print(f"[{modo}] tamaño de la consulta: {tam} de {ia.cargar_config().max_entrada_chars}")
    assert tam <= ia.cargar_config().max_entrada_chars


def test_sin_favoritos_ni_valoraciones_no_se_envia_detalle_de_preferencias(real, monkeypatch):
    escala()
    n = []
    _captura(monkeypatch, n)
    at = AppTest.from_file(PAGINA, default_timeout=120).run()
    at.radio(key="ds_modo").set_value("nuevos").run()
    [b for b in at.button if b.label == "Descubrir perfumes nuevos"][0].click().run()
    u = json.loads(n[0]["user"])
    assert u["contexto"]["preferencias"] == {} and "Texto largo" not in n[0]["user"] and "notas_fondo" not in n[0]["user"]   # sin fichas completas
    assert u["contexto"]["perfumes_que_posee"].get("destacados") == []
    assert "compra" not in n[0]["user"].lower() and "distribuidor" not in n[0]["user"].lower()


def test_exclusion_completa_en_python_aunque_la_lista_enviada_se_recorte(real):
    cat = get_all()[1]
    reg = dsc.identidades_registradas(cat)
    k = cat.iloc[len(cat) - 1]
    asunto = {"nombre": k["perfume"], "marca": k["marca"], "concentracion": None, "motivo": "x", "respaldo": ["https://resenas.example/nuevo"]}
    ok, desc = dsc.filtrar_externas([asunto], FUENTES, reg)
    assert ok == [] and desc["ya_registrados"] == 1                                         # un perfume del catálogo nunca se presenta como nuevo
    ia.guardar_limites({"max_entrada_chars": 6000})
    n = []
    ex = [f"Casa {i} – Aroma {i}" for i in range(2000)]
    ia.descubrir_externos({"filtros": {}}, ex, reg, llamar=lambda cfg, s, u, m, b: (n.append(u), ia.Respuesta(json.dumps({"externas": [asunto], "advertencias": []}), 1, 1, 1, FUENTES, cfg.modelo))[1])
    enviado = json.loads(n[0])
    assert len(n[0]) + 3000 <= 6000 + 3000 and enviado["ya_registrados_parcial"] is True and len(n) == 1
