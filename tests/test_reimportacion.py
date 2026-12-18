"""Corrección de la importación por texto, colección + deseos independientes y reinicio único (carpetas temporales, datos sintéticos)."""
import hashlib
import importlib.util
import json
from collections import Counter
from datetime import date
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from scentpilot import importacion as imp, personal, usuario
from scentpilot.state import get_all

RAIZ = Path(__file__).resolve().parents[1]
INSPIRACION = """INSPIRACIÓN

Perfumara - Lattafa Khamrah

Perfumara – Louis Vuitton Afternoon Swim
Perfumara - Bharara King
Perfumara - Prada Luna Rossa Ocean
Perfumara - Prada Luna Rossa Carbon
Perfumara - Abercrombie & Fitch Fierce

Aromante - Dominio Supremo (Stronger with You)
Aromante - Instinto Salvaje (Sauvage)
Aromante - Esencia Divina (Erba Pura)
Aromante - Glorioso Layton (Layton)
Aromante - Rey Oscuro (Le Male Le Parfum)
Aromante - Jardín Celestial (Paradise Garden)
Aromante - Abundancia Infinita (L’Immensité)
Aromante - Sueño Lúcido (Imagination)

Fraiche - Santal 33
"""
PRINCIPAL = "LISTA PRINCIPAL\n" + "\n".join(f"{i}. Casa{i % 7} – Perfume Único {i}" for i in range(1, 66)) + "\n"


def _script():
    sp = importlib.util.spec_from_file_location("reinicio", RAIZ / "scripts" / "reinicio_importacion.py")
    m = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(m)
    return m


def _ejecutar(filas, dec=None):
    _, cat, _ = get_all()
    return imp.ejecutar(filas, cat, personal.cargar(), dec)


def test_lee_ambos_encabezados_separadores_y_las_15_inspiraciones():
    f = imp.parsear_texto(PRINCIPAL + "\n" + INSPIRACION)
    assert len(f) == 80 and Counter(x["clase"] for x in f) == {"Principal": 65, "Inspiración": 15}
    insp = [x for x in f if x["clase"] == "Inspiración"]
    assert Counter(x["marca"] for x in insp) == {"Perfumara": 6, "Aromante": 8, "Fraiche": 1}
    assert all(x["marca"] and x["nombre"] for x in f)                                              # ninguna queda sin casa
    por = {x["nombre"]: x for x in insp}
    assert por["Dominio Supremo"]["inspirado_en"] == "Stronger with You" and por["Abundancia Infinita"]["inspirado_en"] == "L’Immensité"
    assert por["Jardín Celestial"]["inspirado_en"] == "Paradise Garden" and por["Sueño Lúcido"]["entrada"].endswith("(Imagination)")      # original conservado
    assert por["Santal 33"]["inspirado_en"] == "" and por["Lattafa Khamrah"]["marca"] == "Perfumara"                                         # referencia desconocida: vacía
    assert por["Louis Vuitton Afternoon Swim"]["marca"] == "Perfumara" and por["Abercrombie & Fitch Fierce"]["marca"] == "Perfumara"
    g = imp.parsear_texto("lista principal:\nMercedes-Benz – Club Black\n\nInspiración\nAromante-Sin espacios\nAromante — Raya (Ref)")
    assert [(x["clase"], x["marca"], x["nombre"]) for x in g] == [("Principal", "Mercedes-Benz", "Club Black"), ("Inspiración", "Aromante-Sin espacios", ""),
                                                                    ("Inspiración", "Aromante", "Raya")][:1] + [("Inspiración", "", "Aromante-Sin espacios"), ("Inspiración", "Aromante", "Raya")]
    assert g[2]["inspirado_en"] == "Ref" and g[1]["marca"] == ""                                    # guion pegado no es separador: no se inventa la casa


def test_identidades_separadas_sin_heredar_nada_y_cero_gastos_ni_ia():
    _, cat, _ = get_all()
    filas = imp.parsear_texto("Lattafa – Khamrah\n" + INSPIRACION)
    assert imp.evaluar(filas, cat, personal.cargar())[0]["codigo"] == "posible"       # el catálogo ya trae variantes de Khamrah: se pregunta, no se fusiona
    dec = {0: "nuevo"}
    ev = imp.evaluar(filas, cat, personal.cargar(), dec)
    assert all(r["importable"] for r in ev) and len({r["clave"] for r in ev}) == 16
    assert next(r for r in ev if r["marca"] == "Perfumara" and r["nombre"] == "Lattafa Khamrah")["clave"] != next(r for r in ev if r["marca"] == "Lattafa")["clave"]
    res = _ejecutar(filas, dec)
    d = personal.cargar()
    assert res["botellas"] == 16 and len(d["coleccion"]) == 16 and d["compras"] == [] and personal.total_compras(d) == 0
    assert all(b["tipo"] == "Ya lo tenía" and not b["compra_id"] and b["ml"] is None and b["fecha"] is None for b in d["coleccion"])
    meta = usuario._read(usuario.USER / "metadatos.json", {})
    k = "Perfumara | Lattafa Khamrah | "
    assert meta[k] == {"clasificacion": "Inspiración", "inspirado_en": None}                       # sin notas, precios ni datos del original
    assert meta["Aromante | Instinto Salvaje | "]["inspirado_en"] == "Sauvage"
    assert not (usuario.USER / "ia_uso.json").exists() and not (usuario.USER / "ia_cache.json").exists()   # cero consumo de IA


def test_reimportar_no_duplica_y_conserva_deseos():
    _, cat, _ = get_all()
    k = cat.iloc[0]["clave"]
    personal.agregar_deseo(k, "Alta")
    filas = [imp.fila("x", cat.iloc[0]["marca"], cat.iloc[0]["perfume"], cat.iloc[0]["concentracion"] if isinstance(cat.iloc[0]["concentracion"], str) else "")]
    ev = imp.evaluar(filas, cat, personal.cargar())[0]
    assert ev["importable"] and "lista de deseos" in ev["estado"]
    assert _ejecutar(filas)["botellas"] == 1
    again = imp.evaluar(filas, cat, personal.cargar())[0]
    assert again["codigo"] == "en_coleccion" and not again["importable"] and "recompra" in again["estado"]
    assert _ejecutar(filas)["botellas"] == 0 and len(personal.botellas(personal.cargar(), k)) == 1
    assert personal.deseo(personal.cargar(), k)["prioridad"] == "Alta"                             # importar no quita el deseo


def test_errata_de_chanel_se_marca_y_confirmada_no_duplica_nada():
    _, cat, _ = get_all()
    ok, bleu = usuario.agregar_perfume("Bleu de Chanel", "Chanel", "Parfum", [], cat)
    personal.agregar_botella(bleu)
    _, cat, _ = get_all()
    fila = imp.fila("Chanel – BLeu de Channel Parfum", "Chanel", "BLeu de Channel Parfum")
    ev = imp.evaluar([fila], cat, personal.cargar())[0]
    assert ev["codigo"] == "posible" and not ev["importable"] and bleu in [k for k, _ in ev["candidatos"]]
    ok_, err = usuario.agregar_perfume("BLeu de Channel Parfum", "Chanel", None, [], cat)          # el registro con errata de la importación anterior ya existe
    _, cat, _ = get_all()
    ev = imp.evaluar([fila], cat, personal.cargar())[0]
    assert ev["codigo"] == "posible" and {bleu, err} <= {k for k, _ in ev["candidatos"]}           # se pregunta aunque exista tal cual
    conf = imp.evaluar([fila], cat, personal.cargar(), {0: f"clave:{bleu}"})[0]
    assert conf["codigo"] == "en_coleccion" and not conf["importable"]
    n_cat, n_bot = len(cat), len(personal.cargar()["coleccion"])
    assert _ejecutar([fila], {0: f"clave:{bleu}"})["botellas"] == 0
    _, cat2, _ = get_all()
    assert len(cat2) == n_cat and len(personal.cargar()["coleccion"]) == n_bot                    # ni catálogo ni botellas nuevas


def test_coleccion_y_deseos_son_independientes_y_la_compra_real_cumple_el_deseo():
    _, cat, _ = get_all()
    k = cat.iloc[1]["clave"]
    assert personal.agregar_botella(k, "Ya lo tenía", None, None, "", "b1") and personal.agregar_deseo(k)
    d = personal.cargar()
    assert personal.estado(d, k)["botellas"] == 1 and personal.estado(d, k)["deseo"]               # ambas a la vez
    assert len([c for c in cat["clave"] if c == k]) == 1                                           # una sola identidad de catálogo
    ok, _ = personal.registrar_costo("b1", date(2026, 1, 5), "Tienda", 100, 900.0)
    assert ok and personal.deseo(personal.cargar(), k)                                             # costo histórico: la recompra sigue
    assert personal.quitar_deseo(k) and len(personal.botellas(personal.cargar(), k)) == 1          # quitar deseo no quita botellas
    personal.agregar_deseo(k)
    assert personal.quitar_botella("b1") and personal.deseo(personal.cargar(), k)                  # quitar botella no quita el deseo
    personal.agregar_botella(k, "Ya lo tenía", None, None, "", "b2")
    ok, _ = personal.registrar_compra(k, date(2026, 2, 1), "Tienda", 100, 1, 1200.0)               # compra real nueva: suma botella, gasto y cumple el deseo
    d = personal.cargar()
    assert ok and personal.estado(d, k)["botellas"] == 2 and personal.total_compras(d) == 2100.0 and not personal.deseo(d, k)


def test_la_ia_ve_lo_que_posee_y_desea_recomprar():
    _, cat, _ = get_all()
    k = cat.iloc[2]["clave"]
    personal.agregar_botella(k)
    personal.agregar_deseo(k)
    at = AppTest.from_file(str(RAIZ / "app.py"), default_timeout=90).run()
    at.switch_page("views/descubrir.py").run()
    at.radio(key="ds_modo").set_value("deseos").run()
    assert not at.exception and any("1** candidatos de tu lista de deseos" in m.value and "recomprar" in m.value for m in at.markdown)
    from scentpilot import ia
    assert "ya_lo_tengo" in ia._REGLAS_DESCUBRIR and "recompra" in ia._REGLAS_DESCUBRIR


def _datos_previos():
    """Importación sintética + botellas independientes + datos ajenos que no deben tocarse."""
    _ejecutar(imp.parsear_texto("Casa A – Uno\nCasa A – Dos\nCasa B – Tres\nCasa B – Cuatro"))
    _, cat, _ = get_all()
    personal.agregar_botella("Bleu | Propio | Parfum", "Ya lo tenía", 100, None, "mío", "propio-1")
    d = personal.cargar()
    imp_ids = [b["id"] for b in d["coleccion"] if b["id"].startswith("imp-")]
    personal.registrar_costo(imp_ids[0], date(2026, 3, 1), "Tienda", 50, 700.0)                     # con compra: no se puede quitar sin perder información
    personal.editar_botella(imp_ids[1], 100, None, "editada por mí")                                # editada tras importar
    k = d["coleccion"][3]["clave"]
    personal.agregar_deseo(k)
    personal.toggle_favorito(k)
    personal.valorar(k, 5, "excelente")
    for n in ("ia_uso.json", "ia_cache.json", "distribuidores.json", "presupuestos.json"):
        (usuario.USER / n).write_text(json.dumps({"dato": n}), encoding="utf-8")
    return imp_ids, k


def test_reinicio_unico_quita_solo_lo_seguro_con_respaldo_y_confirmacion_exacta():
    m = _script()
    imp_ids, k = _datos_previos()
    base = usuario.USER
    antes = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in base.glob("*.json")}
    a = m.analizar(base)
    assert len(a["elegibles"]) == 2 and len(a["conservadas"]) == 3 and a["total"] == 5            # 2 limpias; 1 con compra, 1 editada, 1 propia
    assert {b["motivo"].split(" ")[0] for b in a["conservadas"]} == {"tiene", "fue", "registrada"}
    assert {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in base.glob("*.json")} == antes   # el informe no escribe
    with pytest.raises(m.ErrorReinicio):
        m.ejecutar(base, 99)                                                                       # la confirmación debe coincidir exactamente
    assert personal.cargar()["coleccion"] and len(personal.cargar()["coleccion"]) == 5
    r = m.ejecutar(base, 2)
    d = personal.cargar()
    assert r["quitadas"] == 2 and len(d["coleccion"]) == 3 and "propio-1" in {b["id"] for b in d["coleccion"]}
    assert imp_ids[0] in {b["id"] for b in d["coleccion"]} and imp_ids[1] in {b["id"] for b in d["coleccion"]}
    assert d["compras"] and personal.deseo(d, k) and k in d["favoritos"] and d["valoraciones"][k]["estrellas"] == 5
    for n, h in antes.items():                                                                     # todo lo demás idéntico
        if n != "personal.json":
            assert hashlib.sha256((base / n).read_bytes()).hexdigest() == h, n
    resp = r["respaldo"]
    assert json.loads((resp / "personal.json").read_text(encoding="utf-8"))["coleccion"].__len__() == 5       # el respaldo conserva el estado previo y es legible
    assert hashlib.sha256((resp / "ia_uso.json").read_bytes()).hexdigest() == antes["ia_uso.json"]
    assert m.ejecutar(base, 0)["quitadas"] == 0                                                    # repetirlo no hace nada
    with pytest.raises(m.ErrorReinicio):
        m.analizar(base / "no_existe")                                                             # sin registro no se adivina


def test_editar_informacion_permite_corregir_la_clasificacion_de_inspiracion():
    """Defecto detectado en la revisión final: sin esta opción una inspiración importada como Principal no se podía corregir desde la app."""
    _run = _ejecutar(imp.parsear_texto("Aromante - Instinto Salvaje"))
    assert _run["botellas"] == 1 and usuario._read(usuario.USER / "metadatos.json", {}).get("Aromante | Instinto Salvaje | ") is None   # entró como Principal
    k = "Aromante | Instinto Salvaje | "
    at = AppTest.from_file(str(RAIZ / "app.py"), default_timeout=90).run()
    at.session_state["perfume_sel"] = k
    at.switch_page("views/catalogo.py").run()
    assert not at.exception
    at.selectbox(key=f"ed_{k}_clase").set_value("Inspiración")
    at.text_input(key=f"ed_{k}_insp").set_value("Sauvage")
    [b for b in at.button if b.label == "Guardar cambios"][0].click().run()
    m = usuario._read(usuario.USER / "metadatos.json", {})[k]
    assert m["clasificacion"] == "Inspiración" and m["inspirado_en"] == "Sauvage" and not at.exception
