"""Interacciones reales con AppTest sobre datos personales temporales (conftest nunca deja tocar data/user).

Los diálogos de Streamlit (st.dialog) se abren con un clic y AppTest no puede conservarlos entre reruns,
así que los formularios de adentro se ejercitan con un guion mínimo que los dibuja directamente.
Que cada diálogo se abra, se centre y se cierre solo se puede comprobar en el navegador.
"""
import json
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from scentpilot import personal as p

APP = str(Path(__file__).resolve().parent.parent / "app.py")
K = "Afnan | 9PM Night Out | Extrait"


@pytest.fixture
def app():
    def abrir(pagina=None):
        at = AppTest.from_file(APP, default_timeout=60).run()
        if pagina:
            at.switch_page(pagina).run()
        assert not at.exception
        return at
    return abrir


def _btn(at, etiqueta):
    return next(b for b in at.button if b.label == etiqueta)


def _campos(at, etiqueta):
    return [x for grupo in (at.text_input, at.number_input) for x in grupo if x.label == etiqueta]


def _kpi(at, etiqueta):
    return next(m for m in at.markdown if etiqueta in m.value).value


def _perfumes(tmp_path):
    f = tmp_path / "personal_user" / "perfumes_usuario.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else []


def _panel():
    """Contenido de los diálogos de «Agregar a mi colección» (selector + formularios), sin el diálogo."""
    from scentpilot import ui_personal as ui
    from scentpilot.state import get_all
    _, cat, _ = get_all()
    sel = ui.elegir_perfume(cat, "col")
    if sel["clave"]:
        ui.form_botella(sel["row"], f"cb_{sel['clave']}", sel["fin"])
        ui.form_compra(sel["row"], f"cc_{sel['clave']}", sel["fin"])


def _panel_at():
    return AppTest.from_function(_panel, default_timeout=60).run()


def _nuevo(at, nombre, marca):
    at.radio[0].set_value("Registrar perfume nuevo").run()
    next(t for t in at.text_input if t.label == "Nombre *").input(nombre)
    next(t for t in at.text_input if t.label == "Marca *").input(marca)
    at.run()


def test_dashboard_import_updates_counts_and_is_one_time(app, tmp_path):
    at = app()
    assert _btn(at, "Importar mi lista de deseos").disabled          # exige confirmación
    at.checkbox(key="di_conf").check().run()
    _btn(at, "Importar mi lista de deseos").click().run()
    assert not at.exception
    d = p.cargar()
    assert len(d["deseos"]) == 103 and d["compras"] == [] and d["coleccion"] == [] and d["favoritos"] == []
    assert not [b for b in at.button if b.label == "Importar mi lista de deseos"]
    assert "103" in _kpi(at, "En lista de deseos")


def test_wishlist_add_then_purchase_from_collection_flow(app, tmp_path):
    at = app("views/deseos.py")
    next(x for x in at.selectbox if x.key.startswith("deseo_sel_")).select(K).run()
    _btn(at, "Agregar a mi lista de deseos").click().run()
    assert [x["clave"] for x in p.cargar()["deseos"]] == [K]
    for etiqueta in ["Editar", "Registrar compra"]:                   # los diálogos de la tarjeta abren sin errores
        _btn(at, etiqueta).click().run()
        assert not at.exception, etiqueta

    at = _panel_at()                                                  # perfume del catálogo; la compra retira el deseo
    next(x for x in at.selectbox if x.key.startswith("col_sel_")).select(K).run()
    _campos(at, "Tienda")[0].input("Liverpool")
    _campos(at, "Tamaño (ml)")[0].set_value(100)                      # el tamaño ya no viene prellenado
    _campos(at, "Total pagado (MXN)")[0].set_value(1500.50)
    _btn(at, "Registrar compra").click().run()
    d = p.cargar()
    assert len(d["compras"]) == 1 and p.total_compras(d) == 1500.50 and not d["deseos"] and len(p.botellas(d, K)) == 1


def test_register_new_fragrances_directly(app, tmp_path):
    at = _panel_at()
    _nuevo(at, "Mi Perfume", "Casa Demo")                             # «Ya lo tenía»: sin gasto
    _btn(at, "Agregar a mi colección").click().run()
    d = p.cargar()
    assert [x["perfume"] for x in _perfumes(tmp_path)] == ["Mi Perfume"] and len(d["coleccion"]) == 1 and d["compras"] == []

    at = _panel_at()                                                  # compra de un perfume nuevo
    _nuevo(at, "Otro Perfume", "Casa Demo")
    _campos(at, "Tienda")[0].input("Liverpool")
    _campos(at, "Tamaño (ml)")[0].set_value(100)
    _campos(at, "Total pagado (MXN)")[0].set_value(800.0)
    _btn(at, "Registrar compra").click().run()
    d = p.cargar()
    assert len(d["compras"]) == 1 and p.total_compras(d) == 800 and len(_perfumes(tmp_path)) == 2

    at = _panel_at()                                                  # duplicado: se reutiliza, no se crea otro
    _nuevo(at, "mi perfume", "CASA demo")
    _btn(at, "Agregar a mi colección").click().run()
    assert len(_perfumes(tmp_path)) == 2 and len(p.cargar()["coleccion"]) == 3

    at = app("views/deseos.py")                                       # deseo con perfume nuevo
    _nuevo(at, "Deseado Nuevo", "Marca X")
    _btn(at, "Agregar a mi lista de deseos").click().run()
    assert len(_perfumes(tmp_path)) == 3 and len(p.cargar()["deseos"]) == 1
    assert p.total_compras(p.cargar()) == 800                         # solo la compra explícita generó gasto


def _costo():
    from scentpilot import personal, ui_personal as ui
    b = personal.cargar()["coleccion"][0]
    ui.form_costo(b, f"co_{b['id']}")


def test_card_actions_bottle_cost_and_new_purchase(app, tmp_path):
    p.agregar_botella(K, "Ya lo tenía", 100)
    at = app("views/coleccion.py")                                    # los botones de la tarjeta existen y abren su diálogo
    for etiqueta in ["Registrar nueva compra", "Registrar costo de adquisición", "Editar botellas"]:
        _btn(at, etiqueta).click().run()
        assert not at.exception, etiqueta

    at = AppTest.from_function(_costo, default_timeout=60).run()      # costo de la botella existente
    _campos(at, "Tienda")[0].input("Amazon")
    _campos(at, "Total pagado (MXN)")[0].set_value(1100.0)
    _btn(at, "Registrar costo de adquisición").click().run()
    d = p.cargar()
    assert len(d["coleccion"]) == 1 and len(d["compras"]) == 1 and p.total_compras(d) == 1100   # sin botella extra

    at = app("views/coleccion.py")                                    # con compra vinculada ya no se ofrece el costo
    assert not [b for b in at.button if b.label == "Registrar costo de adquisición"]
    bid = d["coleccion"][0]["id"]
    assert not p.registrar_costo(bid, __import__("datetime").date(2026, 12, 1), "X", 100, 50)[0]   # sin gasto doble
    ok, _ = p.registrar_compra(K, __import__("datetime").date(2026, 12, 1), "Liverpool", 100, 1, 900)
    d = p.cargar()
    assert ok and len(d["coleccion"]) == 2 and len(d["compras"]) == 2 and p.total_compras(d) == 2000


# ------------------------------------------------------------------ Incremento 5: páginas de IA en FULL_MOCK
@pytest.fixture
def mock_env(monkeypatch):
    for v in ("ANTHROPIC_API_KEY", "SCENTPILOT_MODE", "SCENTPILOT_MODEL"):
        monkeypatch.delenv(v, raising=False)
    from scentpilot import ia
    monkeypatch.setattr(ia, "ENV_FILE", Path("no_existe.env"))


def _sembrar(n=3):
    """Colección mínima con datos olfativos propios en el directorio temporal."""
    from scentpilot import usuario
    for i in range(n):
        ok, k = usuario.agregar_perfume(f"Prueba {i}", "Marca X", "Eau de Parfum", [100], __import__("pandas").DataFrame(
            {"marca": [], "perfume": [], "concentracion": []}))
        usuario.guardar_meta(k, {"familia": "Cítrica", "acordes": ["Cítrico", "Fresco"]})
        p.agregar_botella(k, "Ya lo tenía")


def test_adn_vacio_y_con_datos_en_mock(app, mock_env, tmp_path):
    at = app("views/adn.py")
    assert any("Tu colección está vacía" in m.value for m in at.markdown)
    _sembrar(3)
    at = app("views/adn.py")
    assert any("Interpretar mi ADN con IA" == b.label for b in at.button)
    _btn(at, "Interpretar mi ADN con IA").click().run()
    assert not at.exception
    assert any("SIMULADO" in m.value for m in at.markdown)
    assert not (tmp_path / "personal_user" / "ia_cache.json").exists()          # lo simulado no se guarda ni se cachea


def test_adn_datos_insuficientes_no_ofrece_ia(app, mock_env):
    _sembrar(1)
    at = app("views/adn.py")
    assert not any(b.label == "Interpretar mi ADN con IA" for b in at.button)
    assert any("Se necesitan al menos" in i.value for i in at.info)


def test_configuracion_y_descubrir_cargan_en_mock(app, mock_env):
    at = app("views/configuracion.py")
    assert any("FULL_MOCK" in m.value for m in at.metric) or any(m.value == "FULL_MOCK" for m in at.metric)
    assert not any("sk-" in str(m.value) for m in at.metric)
    at = app("views/descubrir.py")
    assert not at.exception and any(b.label == "Obtener recomendaciones" for b in at.button)


def test_ia_no_se_invoca_al_navegar(app, mock_env, tmp_path, monkeypatch):
    from scentpilot import ia
    llamadas = []
    monkeypatch.setattr(ia, "llamar_anthropic", lambda *a, **k: llamadas.append(1))
    for pag in ("views/adn.py", "views/descubrir.py", "views/comparar_aromas.py", "views/configuracion.py", "views/deseos.py"):
        app(pag)
    assert not llamadas and not (tmp_path / "personal_user" / "ia_uso.json").exists()
