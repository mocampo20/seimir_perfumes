"""Importación de texto enriquecida: bloques «Campo: valor», conflictos, procedencia, preferencias, duplicados y cero gastos/IA."""
import hashlib
import json
from pathlib import Path

from streamlit.testing.v1 import AppTest

from scentpilot import importacion as imp, personal, usuario
from scentpilot.state import get_all

APP = str(Path(__file__).resolve().parents[1] / "app.py")
ESTANDAR = """LISTA PRINCIPAL

Marca: Casa Prueba
Nombre: Aroma Uno
CATEGORÍA: Nicho
concentración: Eau de Parfum
Público: Unisex
Tendencia olfativa: Masculina
Familia olfativa: Amaderada oriental
Acordes principales: ámbar; vainilla; madera
Notas de salida: Bergamota; Pimienta rosa
Notas de corazón: Rosa, Incienso
Notas de fondo: Pachulí
Duración: Larga
Proyección: Moderada
Temporadas: Otoño; Invierno
Ocasiones: Noche; Citas
Tamaño ml: 100
Favorito: Sí
Valoración: 4
Recompra: Sí
Fuentes: Ficha | https://casa.example/uno; https://reseñas.example/uno

Casa Simple – Aroma Simple
"""
INSPIRACION = """INSPIRACIÓN

Marca: Aromante
Nombre: Instinto Salvaje
Inspirado en: Sauvage
Público: Masculino
Fuentes: https://aromante.example/instinto

Aromante - Sin Datos
"""


def _run(filas, dec=None, sob=None):
    _, cat, _ = get_all()
    return imp.ejecutar(filas, cat, personal.cargar(), dec, sobrescribir=sob)


def _meta():
    return usuario._read(usuario.USER / "metadatos.json", {})


def test_formato_simple_sigue_igual_y_bloques_se_mezclan_con_encabezados():
    f = imp.parsear_texto(ESTANDAR + "\n" + INSPIRACION)
    assert [(x["clase"], x["marca"], x["nombre"]) for x in f] == [
        ("Principal", "Casa Prueba", "Aroma Uno"), ("Principal", "Casa Simple", "Aroma Simple"),
        ("Inspiración", "Aromante", "Instinto Salvaje"), ("Inspiración", "Aromante", "Sin Datos")]
    assert f[1]["campos"] == {} and f[1]["avisos"] == [] and f[3]["inspirado_en"] == ""                # simples y sin referencia: nada inventado
    assert f[2]["inspirado_en"] == "Sauvage" and f[2]["original"].startswith("Marca: Aromante")        # trazabilidad del texto original


def test_campos_listas_enumeraciones_y_fuentes_se_leen_sin_inventar():
    f = imp.parsear_texto(ESTANDAR)[0]
    assert f["conc"] == "EDP" and f["ml"] == 100 and f["tendencia"] == "Masculina"
    n = imp.normalizar(f["campos"])
    assert n["meta"]["categoria"] == "Nicho" and n["meta"]["publico"] == "Unisex" and n["meta"]["acordes"] == ["ámbar", "vainilla", "madera"]
    assert n["meta"]["notas_corazon"] == ["Rosa", "Incienso"] and n["meta"]["temporadas"] == ["Otoño", "Invierno"] and n["meta"]["duracion"] == "Larga"
    assert (n["fav"], n["val"], n["recompra"]) == (True, 4, True) and n["avisos"] == []
    assert n["fuentes"] == [{"titulo": "Ficha", "url": "https://casa.example/uno"}, {"titulo": None, "url": "https://reseñas.example/uno"}]
    # campos vacíos u omitidos = desconocidos; nunca preferencias negativas
    v = imp.normalizar(imp.parsear_texto("Marca: A\nNombre: B\nFavorito:\nRecompra:\nDuración:")[0]["campos"])
    assert v["meta"] == {} and v["fav"] is None and v["recompra"] is None and v["avisos"] == []


def test_campos_invalidos_se_senalan_sin_rechazar_el_perfume():
    f = imp.parsear_texto("Marca: A\nNombre: B\nConcentración: Superfuerte\nPúblico: Todos\nTemporadas: Verano; Eterna\nValoración: 9\n"
                          "Favorito: quizá\nTamaño ml: grande\nFuentes: no-es-url\nColor: azul")[0]
    ev = imp.evaluar([f], get_all()[1], personal.cargar())[0]
    av = " ".join(ev["avisos"])
    for esperado in ("Concentración", "Público", "Eterna", "Valoración", "Favorito", "Tamaño ml", "no es una URL", "Campo desconocido «Color»"):
        assert esperado in av, esperado
    assert ev["importable"] and ev["meta"]["temporadas"] == ["Verano"] and "publico" not in ev["meta"] and ev["fuentes"] == []


def test_importa_metadatos_preferencias_y_procedencia_sin_gastos_ni_ia():
    res = _run(imp.parsear_texto(ESTANDAR + "\n" + INSPIRACION))
    assert res["botellas"] == 4 and res["metadatos"] == 2 and res["preferencias"] == 1
    d = personal.cargar()
    k = "Casa Prueba | Aroma Uno | EDP"
    assert d["compras"] == [] and personal.total_compras(d) == 0 and all(b["tipo"] == "Ya lo tenía" for b in d["coleccion"])
    assert k in d["favoritos"] and d["valoraciones"][k]["estrellas"] == 4 and personal.deseo(d, k)         # recompra: en colección Y en deseos
    assert personal.estado(d, "Casa Simple | Aroma Simple | ")["deseo"] is False                           # sin Recompra: no se crea deseo
    m = _meta()
    assert m[k]["publico"] == "Unisex" and m[k]["tendencia_olfativa"] == "Masculina" and m[k]["notas_fondo"] == ["Pachulí"]
    assert m["Aromante | Instinto Salvaje | "] == {"clasificacion": "Inspiración", "inspirado_en": "Sauvage", "publico": "Masculino"}
    assert m["Aromante | Sin Datos | "] == {"clasificacion": "Inspiración", "inspirado_en": None}          # referencia desconocida: no se inventa
    prov = json.loads((usuario.USER / "procedencia_importacion.json").read_text(encoding="utf-8"))
    assert prov[k]["estado"] == "importado, sin verificar" and len(prov[k]["fuentes"]) == 2 and "Casa Simple | Aroma Simple | " not in prov
    assert not (usuario.USER / "investigaciones.json").exists()                                           # nunca se marca como investigación verificada
    assert not (usuario.USER / "ia_uso.json").exists() and not (usuario.USER / "ia_cache.json").exists()


def test_conflictos_no_sobrescriben_sin_aprobacion_y_los_vacios_se_completan():
    _, cat, _ = get_all()
    r0 = cat[cat["familia"].isna() | (cat["familia"] == "")].iloc[0]
    ok, k = usuario.agregar_perfume("Existe", "Casa E", "EDP", [], cat)
    usuario.guardar_meta(k, {"publico": "Femenino", "familia": "Floral"})
    txt = "Marca: Casa E\nNombre: Existe\nConcentración: EDP\nPúblico: Unisex\nFamilia olfativa: Floral\nDuración: Larga\nValoración: 5"
    _, cat, _ = get_all()
    ev = imp.evaluar(imp.parsear_texto(txt), cat, personal.cargar())[0]
    assert ev["codigo"] == "existente" and [c["campo"] for c in ev["conflictos"]] == ["publico"] and "duracion" in ev["completa"]
    assert ev["conflictos"][0] == {"campo": "publico", "actual": "Femenino", "nuevo": "Unisex"}
    _run(imp.parsear_texto(txt))
    m = _meta()[k]
    assert m["publico"] == "Femenino" and m["duracion"] == "Larga" and m["familia"] == "Floral"            # conserva lo actual; completa lo vacío
    personal.valorar(k, 3, "mi nota")
    personal.quitar_botella(personal.cargar()["coleccion"][0]["id"])
    _run(imp.parsear_texto(txt))                                                                          # valoración distinta: es conflicto, se conserva
    assert personal.cargar()["valoraciones"][k] == {"estrellas": 3, "comentario": "mi nota"}
    personal.quitar_botella(personal.cargar()["coleccion"][0]["id"])
    _run(imp.parsear_texto(txt), sob={0: {"publico", "valoracion"}})                                      # aprobación explícita
    assert _meta()[k]["publico"] == "Unisex" and personal.cargar()["valoraciones"][k] == {"estrellas": 5, "comentario": "mi nota"}


def test_recompra_ausente_conserva_deseos_y_reimportar_no_duplica():
    _, cat, _ = get_all()
    k = cat.iloc[3]["clave"]
    personal.agregar_deseo(k, "Alta", 900)
    antes = hashlib.sha256((usuario.USER / "personal.json").read_bytes()).hexdigest()
    conc = cat.iloc[3]["concentracion"] if isinstance(cat.iloc[3]["concentracion"], str) else ""
    txt = f"Marca: {cat.iloc[3]['marca']}\nNombre: {cat.iloc[3]['perfume']}\nConcentración: {conc}\nFavorito: No\nRecompra:"
    assert _run(imp.parsear_texto(txt))["botellas"] == 1
    d = personal.cargar()
    assert personal.deseo(d, k)["prioridad"] == "Alta" and personal.deseo(d, k)["precio_objetivo"] == 900 and d["favoritos"] == []   # «No»/vacío: sin cambios
    assert _run(imp.parsear_texto(txt))["botellas"] == 0 and len(personal.botellas(personal.cargar(), k)) == 1
    nuevo = imp.parsear_texto(ESTANDAR)
    _run(nuevo)
    n = len(personal.cargar()["coleccion"])
    assert _run(nuevo)["botellas"] == 0 and len(personal.cargar()["coleccion"]) == n and antes != ""


def test_pagina_muestra_bloques_enriquecidos_sin_error():
    at = AppTest.from_file(APP, default_timeout=90).run()
    at.switch_page("views/coleccion.py").run()
    at.text_area(key="imp_txt").set_value(ESTANDAR + "\n" + INSPIRACION).run()
    [b for b in at.button if b.key == "imp_go_t"][0].click().run()
    assert not at.exception
    df = at.dataframe[-1].value
    assert len(df) == 4 and df.iloc[0]["Preferencias"] == "Favorito · 4★ · Recompra: también en deseos" and df.iloc[0]["Fuentes (sin verificar)"] == 2
    assert df.iloc[2]["Clasificación"] == "Inspiración" and df.iloc[0]["Texto original"].startswith("Marca: Casa Prueba")
