"""Perfil olfativo calculado en Python (sin IA): composición de la colección, preferencias declaradas y cobertura.

- Poseer un perfume NO implica que guste: la composición (colección) se separa de las preferencias
  (favoritos y valoraciones).
- No se inventan porcentajes ni puntajes: solo conteos y proporciones sobre los datos que existen,
  siempre junto con la cobertura de datos.
"""
from __future__ import annotations

from collections import Counter

import pandas as pd

from .usuario import norm

MIN_DATOS = 3                       # perfumes con datos olfativos necesarios para hablar de un perfil
GUSTA = 4                           # valoración mínima para considerar que gusta
NO_GUSTA = 2                        # valoración máxima para considerar que no gusta
# Vocabulario de referencia para detectar perfiles ausentes: (nombre, fragmentos normalizados que lo identifican)
FAMILIAS_REF = [("Cítrica", ("citric",)), ("Floral", ("floral",)), ("Amaderada", ("amader",)),
                ("Ámbar / Oriental", ("ambar", "orient")), ("Aromática", ("aromatic",)), ("Gourmand", ("gourmand",)),
                ("Acuática", ("acuat",)), ("Especiada", ("especi",)), ("Cuero", ("cuero",)), ("Verde", ("verde",))]


def _info(catalog: pd.DataFrame) -> dict:
    out = {}
    for r in catalog.itertuples():
        notas = [*r.notas_salida, *r.notas_corazon, *r.notas_fondo]
        out[r.clave] = {"clave": r.clave, "nombre": r.perfume, "marca": r.marca, "categoria": r.categoria,
                        "familia": r.familia or None, "acordes": list(r.acordes), "notas": notas,
                        "clasificacion": "Inspiración" if getattr(r, "clasificacion", None) == "Inspiración" else "Principal"}
    return out


def _contar(listas) -> list[tuple[str, int]]:
    """Cuenta etiquetas ignorando mayúsculas/acentos; conserva la primera escritura."""
    c, nombre = Counter(), {}
    for l in listas:
        for x in dict.fromkeys(l):
            c[norm(x)] += 1
            nombre.setdefault(norm(x), x)
    return [(nombre[k], n) for k, n in c.most_common()]


def construir(d: dict, catalog: pd.DataFrame) -> dict:
    info = _info(catalog)
    poseidos = list(dict.fromkeys(b["clave"] for b in d["coleccion"]))
    def ficha(k):
        base = info.get(k) or {"clave": k, "nombre": k, "marca": "", "categoria": "Sin clasificar", "familia": None,
                               "acordes": [], "notas": [], "clasificacion": "Principal"}
        v = d["valoraciones"].get(k, {})
        return {**base, "favorito": k in d["favoritos"], "estrellas": v.get("estrellas"), "comentario": v.get("comentario") or None,
                "botellas": sum(1 for b in d["coleccion"] if b["clave"] == k)}
    fichas = [ficha(k) for k in poseidos]
    tiene = lambda f: bool(f["familia"] or f["acordes"] or f["notas"])          # noqa: E731
    con_datos = [f for f in fichas if tiene(f)]
    # preferencias declaradas: favoritos y valoraciones (independientes de la posesión)
    gustan = [ficha(k) for k in dict.fromkeys([*d["favoritos"], *[k for k, v in d["valoraciones"].items()
                                                                  if (v.get("estrellas") or 0) >= GUSTA]])]
    no_gustan = [ficha(k) for k, v in d["valoraciones"].items() if v.get("estrellas") and v["estrellas"] <= NO_GUSTA]
    suf = len(con_datos) >= MIN_DATOS
    familias = _contar([[f["familia"]] for f in con_datos if f["familia"]])
    acordes = _contar([f["acordes"] for f in con_datos if f["acordes"]])
    # redundancias: dos perfumes de la colección que comparten 2 o más acordes
    redund = []
    for i, a in enumerate(con_datos):
        for b in con_datos[i + 1:]:
            comun = sorted({norm(x) for x in a["acordes"]} & {norm(x) for x in b["acordes"]})
            if len(comun) >= 2:
                redund.append({"a": a["nombre"], "b": b["nombre"], "acordes_compartidos": comun})
    presentes = " ".join(norm(f["familia"]) for f in con_datos if f["familia"])
    faltan = ([n for n, frag in FAMILIAS_REF if not any(x in presentes for x in frag)]
              if suf and any(f["familia"] for f in con_datos) else None)
    resumen = {
        "perfumes_en_coleccion": len(fichas),
        "perfumes_de_inspiracion": sum(1 for f in fichas if f["clasificacion"] == "Inspiración"),
        "cobertura": {"con_familia": sum(1 for f in fichas if f["familia"]), "con_acordes": sum(1 for f in fichas if f["acordes"]),
                      "con_notas": sum(1 for f in fichas if f["notas"]), "con_algun_dato": len(con_datos)},
        "categorias": _contar([[f["categoria"]] for f in fichas]),
        "familias": familias, "acordes": acordes[:15],
        "diversidad": {"familias_distintas": len(familias), "acordes_distintos": len(acordes),
                       "categorias_distintas": len({f["categoria"] for f in fichas})},
        "redundancias": redund[:10], "familias_ausentes": faltan,
        "preferencias": {"favoritos": [f["nombre"] for f in gustan if f["favorito"]],
                         "valorados_alto": [f["nombre"] for f in gustan if (f["estrellas"] or 0) >= GUSTA],
                         "valorados_bajo": [f["nombre"] for f in no_gustan],
                         "acordes_en_gustados": _contar([f["acordes"] for f in gustan if f["acordes"]])[:10],
                         "familias_en_gustados": _contar([[f["familia"]] for f in gustan if f["familia"]]),
                         "comentarios": [{"perfume": f["nombre"], "comentario": f["comentario"]} for f in gustan + no_gustan if f["comentario"]][:8]},
        "suficiente": suf,
        "limitacion": None if suf else (f"Solo {len(con_datos)} de {len(fichas)} perfumes de tu colección tienen información "
                                         f"olfativa (familia, acordes o notas). Se necesitan al menos {MIN_DATOS} para describir un perfil."),
    }
    resumen["hay_preferencias"] = bool(resumen["preferencias"]["favoritos"] or resumen["preferencias"]["valorados_alto"]
                                       or resumen["preferencias"]["valorados_bajo"])
    resumen["perfumes"] = [{k: f[k] for k in ("clave", "nombre", "marca", "categoria", "familia", "acordes", "favorito", "estrellas", "clasificacion")}
                           for f in fichas]
    return resumen


def resumen_compacto(d: dict, catalog: pd.DataFrame, maximo: int = 12) -> dict:
    """Colección MUY compacta para el descubrimiento: totales, composición (familias/acordes principales) y solo los favoritos/valorados
    (hasta `maximo`). Sin la lista completa ni notas, comentarios, compras o precios; poseer no implica que guste."""
    r = construir(d, catalog)
    dest = [{"nombre": p["nombre"], "marca": p["marca"], "familia": p["familia"], "acordes": (p["acordes"] or [])[:4], "estrellas": p["estrellas"],
             "favorito": p["favorito"]} for p in r["perfumes"] if p["favorito"] or p["estrellas"]][:maximo]
    return {"perfumes_unicos": len(r["perfumes"]), "familias": r["familias"][:6], "acordes": r["acordes"][:8], "destacados": dest,
            "nota": "Resumen de la composición de la colección (poseer no implica que guste); no es la lista completa."}


def payload_ia(resumen: dict) -> dict:
    """Versión compacta que se envía a la IA (sin claves internas innecesarias)."""
    r = {k: v for k, v in resumen.items() if k not in ("perfumes", "suficiente", "limitacion", "hay_preferencias")}
    r["perfumes"] = [{k: p[k] for k in ("nombre", "marca", "categoria", "familia", "acordes", "favorito", "estrellas", "clasificacion")}
                     for p in resumen["perfumes"]]
    r["nota"] = ("Cifras calculadas en Python. 'preferencias' son favoritos y valoraciones; 'perfumes' es solo lo que posee. "
                 "Poseer un perfume no implica que guste.")
    return r


def resumen_coleccion(d: dict, catalog: pd.DataFrame) -> dict:
    """Colección compacta para preguntas de la IA (¿complementa? ¿se parece?)."""
    r = construir(d, catalog)
    return {"perfumes": [{k: p[k] for k in ("clave", "nombre", "marca", "categoria", "familia", "acordes", "favorito", "estrellas", "clasificacion")}
                         for p in r["perfumes"]], "familias": r["familias"], "acordes": r["acordes"][:10]}
