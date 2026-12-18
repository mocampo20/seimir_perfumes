"""Importación masiva de la colección: coincidencias, duplicados, identidades sin resolver, inspiración y cero gastos (carpetas temporales)."""
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from scentpilot import importacion as imp, ia, personal, usuario

APP = str(Path(__file__).resolve().parents[1] / "app.py")
from scentpilot.state import get_all

PAGINA = str(Path(__file__).resolve().parents[1] / "views" / "coleccion.py")


def contexto():
    _, cat, _ = get_all()
    return cat, personal.cargar()


def estados(filas, cat=None, d=None, dec=None):
    c, p = contexto()
    return imp.evaluar(filas, cat if cat is not None else c, d if d is not None else p, dec)


def test_lectura_de_la_lista_no_inventa_nada():
    f = imp.parsear_texto("# Principal\n1. Versace – Eros Eau de Toilette\n2. Rum Melancolía Pour Homme\n3. Chanel – Parfum\n"
                          "# Inspiración\n1. Khamrah\n2) Fierce\n")
    assert [(x["marca"], x["nombre"], x["conc"], x["clase"]) for x in f] == [
        ("Versace", "Eros", "EDT", "Principal"), ("", "Rum Melancolía Pour Homme", "", "Principal"), ("Chanel", "Parfum", "", "Principal"),
        ("", "Khamrah", "", "Inspiración"), ("", "Fierce", "", "Inspiración")]
    assert imp.parsear_csv("casa;perfume;concentración;ml;cantidad;clasificación\nLattafa;Asad;Eau de Parfum;100;2;Principal\n")[0] == {
        "entrada": "Lattafa – Asad", "marca": "Lattafa", "nombre": "Asad", "conc": "EDP", "ml": 100, "cantidad": 2, "clase": "Principal", "inspirado_en": "", "tendencia": "", "campos": {}, "avisos": [], "original": "Lattafa – Asad"}


def test_identidades_sin_resolver_quedan_pendientes_y_las_exactas_se_reutilizan():
    cat, _ = contexto()
    k = cat[cat["concentracion"] == "EDP"].iloc[0]
    ev = estados([imp.fila("a", "", "Rum Melancolía Pour Homme"), imp.fila("b", k["marca"], k["perfume"], "EDP"),
                  imp.fila("c", "Casa Nueva", "Aroma Nuevo"), imp.fila("d", "", "Khamrah", clase="Inspiración")])
    assert [r["codigo"] for r in ev] == ["pendiente", "existente", "nuevo", "pendiente"]
    assert ev[1]["clave"] == k["clave"] and not ev[1]["nuevo"] and "falta la casa" in ev[0]["estado"] and "no se asume la del original" in ev[3]["estado"]
    assert ev[2]["clave"] == "Casa Nueva | Aroma Nuevo | " and ev[2]["importable"]               # concentración desconocida se queda desconocida


def test_concentracion_distinta_no_se_fusiona_y_la_desconocida_se_confirma():
    cat, _ = contexto()
    k = cat[cat["concentracion"] == "EDP"].iloc[0]
    ev = estados([imp.fila("x", k["marca"], k["perfume"], "EDT"), imp.fila("y", k["marca"], k["perfume"])])
    assert ev[0]["codigo"] == "nuevo" and ev[0]["clave"].endswith("| EDT") and "otra concentración" in ev[0]["estado"]
    assert ev[1]["codigo"] == "posible" and not ev[1]["importable"] and ev[1]["candidatos"][0][0] == k["clave"]
    elegido = estados([imp.fila("y", k["marca"], k["perfume"])], dec={0: f"clave:{k['clave']}"})[0]
    assert elegido["codigo"] == "existente" and elegido["importable"]
    assert estados([imp.fila("y", k["marca"], k["perfume"], "EDT")], dec={0: f"clave:{k['clave']}"})[0]["clave"] != k["clave"]   # no fuerza otra concentración


def test_chanel_parfum_es_posible_coincidencia_con_bleu_ya_poseido():
    cat, _ = contexto()
    ok, k = usuario.agregar_perfume("Bleu de Chanel", "Chanel", "Parfum", [], cat)
    assert ok
    personal.agregar_botella(k)
    cat, d = contexto()
    ev = estados([imp.fila("Chanel – Parfum", "Chanel", "Parfum")], cat, d)[0]
    assert ev["codigo"] == "posible" and not ev["importable"] and ev["candidatos"][0][0] == k
    assert estados([imp.fila("Chanel – Parfum", "Chanel", "Parfum")], cat, d, {0: f"clave:{k}"})[0]["codigo"] == "en_coleccion"   # no duplica la botella


def test_importar_crea_botellas_sin_compras_ni_gastos_con_respaldo_y_sin_duplicar(tmp_path):
    cat, d = contexto()
    personal.agregar_deseo("Alguien | Deseo | EDP", "Alta")
    antes = personal.cargar()
    filas = [imp.fila("Casa A – Uno", "Casa A", "Uno"), imp.fila("Casa A – Uno", "Casa A", "Uno"), imp.fila("Casa B – Dos", "Casa B", "Dos", "EDP", 100, 2)]
    ev = estados(filas)
    assert [r["codigo"] for r in ev] == ["nuevo", "duplicado", "nuevo"]
    r = imp.ejecutar(filas, cat, d)
    assert r["botellas"] == 3 and r["nuevos"] == 2 and r["pendientes"] == 1 and r["respaldo"].exists() and (r["respaldo"] / "personal.json").exists()
    p = personal.cargar()
    assert p["compras"] == antes["compras"] == [] and p["deseos"] == antes["deseos"] and len(p["coleccion"]) == 3
    assert all(b["tipo"] == "Ya lo tenía" and b["compra_id"] is None and b["fecha"] is None for b in p["coleccion"])
    assert sorted(b["ml"] or 0 for b in p["coleccion"]) == [0, 100, 100]
    cat2, d2 = contexto()
    assert {"Casa A | Uno | ", "Casa B | Dos | EDP"} <= set(cat2["clave"])
    assert [x["codigo"] for x in imp.evaluar(filas, cat2, d2)] == ["en_coleccion", "en_coleccion", "en_coleccion"]    # repetir no duplica
    assert imp.ejecutar(filas, cat2, d2)["botellas"] == 0 and len(personal.cargar()["coleccion"]) == 3
    assert imp.leer_pendientes()[0]["entrada"] == "Casa A – Uno"                                                       # el duplicado quedó pendiente


def test_inspiracion_es_independiente_y_no_hereda_nada_del_original():
    cat, d = contexto()
    ok, orig = usuario.agregar_perfume("Santal 33", "Le Labo", "EDP", [], cat)
    usuario.guardar_meta(orig, {"familia": "Amaderada", "acordes": ["Sándalo"]})
    cat, d = contexto()
    filas = [imp.fila("Santal 33", "", "Santal 33", clase="Inspiración"),                                  # sin casa real: pendiente
             imp.fila("Santal 33", "Clon SA", "Santal 33", "EDP", clase="Inspiración", inspirado_en="Santal 33"),
             imp.fila("x", "Le Labo", "Santal 33", "EDP", clase="Inspiración")]                            # misma identidad que el original: conflicto
    ev = imp.evaluar(filas, cat, d)
    assert [r["codigo"] for r in ev] == ["pendiente", "nuevo", "pendiente"] and "ya existe en el catálogo como original" in ev[2]["estado"]
    r = imp.ejecutar(filas, cat, d)
    assert r["nuevos"] == 1 and r["pendientes"] == 2
    cat, d = contexto()
    fila_ = cat[cat["clave"] == "Clon SA | Santal 33 | EDP"].iloc[0]
    assert fila_["clasificacion"] == "Inspiración" and fila_["inspirado_en"] == "Santal 33" and fila_["marca"] == "Clon SA"
    assert not fila_["acordes"] and not fila_["familia"] and fila_["precio_min"] != fila_["precio_min"]       # sin datos ni precios del original
    assert cat[cat["clave"] == orig].iloc[0]["clasificacion"] is None and cat[cat["clave"] == orig].iloc[0]["familia"] == "Amaderada"


def test_importar_no_usa_ia(monkeypatch):
    monkeypatch.setattr(ia, "llamar_anthropic", lambda *a, **k: pytest.fail("la importación no debe llamar a la IA"))
    cat, d = contexto()
    imp.ejecutar([imp.fila("Casa Z – Cero", "Casa Z", "Cero")], cat, d)
    assert not (Path(usuario.USER) / "ia_uso.json").exists()


def test_pagina_importar_con_confirmacion_y_filtro_de_inspiracion():
    at = AppTest.from_file(APP, default_timeout=90).run()
    at.switch_page("views/coleccion.py").run()
    assert not at.exception
    at.radio(key="imp_modo").set_value("Pegar texto").run()
    at.text_area(key="imp_txt").set_value("Casa UI – Uno\nCasa UI – Dos\n# Inspiración\nKhamrah").run()
    [b for b in at.button if b.label == "Preparar vista previa"][0].click().run()
    assert not at.exception and any(m.label == "Se importarán" and m.value == "2" for m in at.metric)
    run = [b for b in at.button if b.label.startswith("Importar 2 entrada")][0]
    assert run.disabled                                                                # exige confirmación explícita
    assert not personal.cargar()["coleccion"]
    at.checkbox(key="imp_ok").set_value(True).run()
    [b for b in at.button if b.label.startswith("Importar 2 entrada")][0].click().run()
    assert not at.exception
    p = personal.cargar()
    assert len(p["coleccion"]) == 2 and not p["compras"]
    assert imp.leer_pendientes()[0]["clase"] == "Inspiración"
    at.selectbox(key="col_cl").set_value("Inspiración").run()
    assert not at.exception
