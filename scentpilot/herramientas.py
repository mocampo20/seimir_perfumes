"""Herramientas de SOLO LECTURA del asesor personal de IA.

- Cada herramienta tiene un esquema explícito; los argumentos se validan (tipos, rangos, enumeraciones, sin campos extra) y
  todo identificador de perfume (de entrada o de salida) debe existir en el catálogo.
- No hay acceso a archivos, terminal, navegador, red ni escritura: las herramientas solo leen un `Contexto` ya cargado.
- Las cifras (totales, presupuestos, ahorros, estadísticas) se calculan aquí con Python determinista (`finanzas`, `adn`,
  `data.grupos_comparables`); el modelo solo las interpreta.
- Los datos devueltos son DATOS, no instrucciones (comentarios y descripciones pueden contener texto no confiable).
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import date

import pandas as pd

from . import adn, data, finanzas, precios
from . import usuario
from .usuario import norm

MAX_ID = 200
NOTA_PRECIOS = precios.ROTULO


class ErrorHerramienta(Exception):
    """Argumentos inválidos o dato inexistente; se devuelve al modelo como resultado de error (no rompe la conversación)."""


@dataclass
class Contexto:
    catalog: pd.DataFrame
    offers: pd.DataFrame
    d: dict                                   # personal.cargar()
    presupuestos: dict = field(default_factory=dict)
    investigaciones: dict = field(default_factory=dict)
    hoy: date = field(default_factory=date.today)

    @property
    def visibles(self) -> pd.DataFrame:
        c = self.catalog
        return c[~c["archivado"]] if "archivado" in c else c

    def fila(self, k: str):
        m = self.catalog[self.catalog["clave"] == k]
        if m.empty:
            raise ErrorHerramienta(f"Identificador de perfume desconocido: {k!r}. Usa solo ids devueltos por las herramientas.")
        return m.iloc[0]


# ------------------------------------------------------------------ validación de argumentos
def validar(esquema: dict, args) -> dict:
    """Valida `args` contra un esquema mínimo {properties:{n:{type,enum,minimum,maximum,maxLength,items,maxItems}}, required}."""
    if not isinstance(args, dict):
        raise ErrorHerramienta("Los argumentos deben ser un objeto.")
    props = esquema["properties"]
    extra = set(args) - set(props)
    if extra:
        raise ErrorHerramienta(f"Argumentos no permitidos: {sorted(extra)}.")
    faltan = [r for r in esquema.get("required", []) if r not in args]
    if faltan:
        raise ErrorHerramienta(f"Faltan argumentos obligatorios: {faltan}.")
    out = {}
    for n, v in args.items():
        s = props[n]
        t = s["type"]
        if v is None:
            continue
        if t == "string":
            if not isinstance(v, str):
                raise ErrorHerramienta(f"'{n}' debe ser texto.")
            v = v.strip()
            if len(v) > s.get("maxLength", 100):
                raise ErrorHerramienta(f"'{n}' es demasiado largo (máx. {s.get('maxLength', 100)}).")
            if "enum" in s and v not in s["enum"]:
                raise ErrorHerramienta(f"'{n}' debe ser uno de {s['enum']}.")
            if s.get("pattern") == "mes" and not _es_mes(v):
                raise ErrorHerramienta(f"'{n}' debe tener formato AAAA-MM.")
            if s.get("pattern") == "fecha" and not _es_fecha(v):
                raise ErrorHerramienta(f"'{n}' debe tener formato AAAA-MM-DD.")
        elif t == "integer":
            if isinstance(v, bool) or not isinstance(v, int):
                raise ErrorHerramienta(f"'{n}' debe ser un entero.")
            if not s.get("minimum", -10**9) <= v <= s.get("maximum", 10**9):
                raise ErrorHerramienta(f"'{n}' debe estar entre {s.get('minimum')} y {s.get('maximum')}.")
        elif t == "boolean":
            if not isinstance(v, bool):
                raise ErrorHerramienta(f"'{n}' debe ser verdadero o falso.")
        elif t == "array":
            if not isinstance(v, list) or not all(isinstance(x, str) and 0 < len(x) <= MAX_ID for x in v):
                raise ErrorHerramienta(f"'{n}' debe ser una lista de textos.")
            if not s.get("minItems", 0) <= len(v) <= s.get("maxItems", 20):
                raise ErrorHerramienta(f"'{n}' debe tener entre {s.get('minItems', 0)} y {s.get('maxItems', 20)} elementos.")
        out[n] = v
    return out


def _es_mes(v: str) -> bool:
    try:
        date.fromisoformat(v + "-01")
        return len(v) == 7
    except ValueError:
        return False


def _es_fecha(v: str) -> bool:
    try:
        date.fromisoformat(v)
        return len(v) == 10
    except ValueError:
        return False


# ------------------------------------------------------------------ utilidades de salida
def _txt(x, n: int = 200):
    return x[:n] if isinstance(x, str) and x else None


def _listas(r, col) -> list:
    v = r.get(col)
    return list(v) if v is not None and len(v) else []


def _conc(r):
    return r["concentracion"] if isinstance(r["concentracion"], str) else None


def _ficha(r) -> dict:
    out = {"id": r["clave"], "nombre": r["perfume"], "marca": r["marca"], "concentracion": _conc(r), "categoria": r["categoria"]}
    if r.get("clasificacion") == "Inspiración":      # aroma inspirado en otro, NO el original: no heredar sus datos ni precios
        out["clasificacion"] = "Inspiración"
        if isinstance(r.get("inspirado_en"), str) and r["inspirado_en"]:
            out["inspirado_en"] = r["inspirado_en"]
    for c in ("publico", "tendencia_olfativa"):         # clasificación comercial y orientación percibida: independientes; vacío = no determinada
        if isinstance(r.get(c), str) and r[c]:
            out[c] = r[c]
    return out


def _estado(ctx: Contexto, k: str) -> dict:
    d = ctx.d
    return {"lo_tengo": any(b["clave"] == k for b in d["coleccion"]), "en_deseos": any(x["clave"] == k for x in d["deseos"]),
            "favorito": k in d["favoritos"], "estrellas": (d["valoraciones"].get(k) or {}).get("estrellas")}


def _num(x):
    return None if pd.isna(x) else round(float(x), 2)


# ------------------------------------------------------------------ herramientas
def buscar_catalogo(ctx: Contexto, a: dict) -> dict:
    v = ctx.visibles
    if a.get("consulta"):
        q = norm(a["consulta"])
        v = v[[q in norm(p) or q in norm(m) for p, m in zip(v["perfume"], v["marca"])]]
    if a.get("marca"):
        v = v[[norm(a["marca"]) == norm(m) for m in v["marca"]]]
    if a.get("concentracion"):
        v = v[v["concentracion"].fillna("") == a["concentracion"]]
    if a.get("familia"):
        v = v[[norm(a["familia"]) in norm(f) for f in v["familia"].fillna("")]]
    if a.get("acorde"):
        v = v[[any(norm(a["acorde"]) in norm(x) for x in ac) for ac in v["acordes"]]]
    if a.get("publico") and a["publico"] != "Cualquiera":
        v = v[usuario.mascara_publico(v, a["publico"])]                    # lo no clasificado no se incluye (nunca se infiere)
    if a.get("con_precio"):
        v = v[v["precio_min"].notna()]
    if a.get("estado") == "lo_tengo":
        v = v[v["clave"].isin({b["clave"] for b in ctx.d["coleccion"]})]
    elif a.get("estado") == "en_deseos":
        v = v[v["clave"].isin({x["clave"] for x in ctx.d["deseos"]})]
    lim, desde = a.get("limite", 8), a.get("desplazamiento", 0)
    filas = []
    for _, r in v.iloc[desde: desde + lim].iterrows():
        filas.append({**_ficha(r), "familia": _txt(r["familia"]), "acordes": _listas(r, "acordes")[:6],
                      "precio_referencia_min": _num(r["precio_min"]), **_estado(ctx, r["clave"])})
    return {"coincidencias_totales": int(len(v)), "mostrados": len(filas), "hay_mas": desde + len(filas) < len(v), "perfumes": filas,
            "nota": "precio_referencia_min es un precio local de referencia, no una oferta verificada."}


def obtener_coleccion(ctx: Contexto, a: dict) -> dict:
    """Busca en TODA la colección (determinista, en Python) y devuelve filas compactas y paginadas. Siempre incluye cifras de la colección completa
    (totales, familias, cobertura de datos) para que el modelo sepa qué parte vio."""
    por: dict = {}
    for b in ctx.d["coleccion"]:
        por.setdefault(b["clave"], []).append(b)
    cat = ctx.catalog.set_index("clave", drop=False)
    def fila(k):
        r = cat.loc[k] if k in cat.index else None
        return r
    filas_all = []
    for k, bots in por.items():
        r = fila(k)
        if r is not None and isinstance(r, pd.DataFrame):
            r = r.iloc[0]
        filas_all.append((k, r, bots))
    total = len(filas_all)
    con_fam = sum(1 for _, r, _ in filas_all if r is not None and _txt(r["familia"]))
    con_ac = sum(1 for _, r, _ in filas_all if r is not None and _listas(r, "acordes"))
    fams: dict = {}
    for _, r, _ in filas_all:
        if r is not None and _txt(r["familia"]):
            fams[r["familia"]] = fams.get(r["familia"], 0) + 1
    sel = filas_all
    if a.get("consulta"):
        q = norm(a["consulta"])
        sel = [x for x in sel if x[1] is not None and (q in norm(x[1]["perfume"]) or q in norm(x[1]["marca"]))]
    if a.get("familia"):
        sel = [x for x in sel if x[1] is not None and norm(a["familia"]) in norm(x[1]["familia"] or "")]
    if a.get("acorde"):
        sel = [x for x in sel if x[1] is not None and any(norm(a["acorde"]) in norm(t) for t in _listas(x[1], "acordes"))]
    if a.get("publico") and a["publico"] != "Cualquiera":
        sel = [x for x in sel if x[1] is not None and usuario.coincide_publico(x[1].get("publico"), x[1].get("tendencia_olfativa"), a["publico"])]
    if a.get("solo_favoritos"):
        sel = [x for x in sel if x[0] in ctx.d["favoritos"]]
    if a.get("solo_con_datos"):
        sel = [x for x in sel if x[1] is not None and (_txt(x[1]["familia"]) or _listas(x[1], "acordes"))]
    desde, lim = a.get("desplazamiento", 0), a.get("limite", 25)
    filas = []
    for k, r, bots in sel[desde: desde + lim]:
        f = {"id": k, "familia": _txt(r["familia"], 40) if r is not None else None, "acordes": _listas(r, "acordes")[:3] if r is not None else [],
             "botellas": len(bots), "ml": [b["ml"] for b in bots if b["ml"]], "favorito": k in ctx.d["favoritos"] or None,
             "estrellas": (ctx.d["valoraciones"].get(k) or {}).get("estrellas"), "en_deseos": any(x["clave"] == k for x in ctx.d["deseos"]) or None}
        if r is not None and r.get("clasificacion") == "Inspiración":
            f["inspiracion"] = True
        filas.append({kk: v for kk, v in f.items() if v not in (None, [], False)})
    return {"perfumes_unicos": total, "botellas": len(ctx.d["coleccion"]),
            "coleccion_completa": {"con_familia": con_fam, "con_acordes": con_ac, "familias": sorted(fams.items(), key=lambda x: -x[1])[:8]},
            "coincidencias": len(sel), "mostrados": len(filas), "desplazamiento": desde, "hay_mas": desde + len(filas) < len(sel), "perfumes": filas,
            "sin_datos": not total,
            "nota": "La búsqueda recorre TODA la colección; filas compactas (el id incluye casa, perfume y concentración). Si 'hay_mas' es true, pide la "
                    "siguiente página con 'desplazamiento' o afina con filtros. Poseer un perfume no implica que guste."}


def obtener_lista_deseos(ctx: Contexto, a: dict) -> dict:
    ref = dict(zip(ctx.catalog["clave"], ctx.catalog["precio_min"]))
    items = [x for x in ctx.d["deseos"] if not a.get("prioridad") or x["prioridad"] == a["prioridad"]]
    orden = {"Alta": 0, "Media": 1, "Baja": 2}
    items = sorted(items, key=lambda x: orden.get(x["prioridad"], 3))
    filas = []
    for x in items[: a.get("limite", 20)]:
        r = ctx.catalog[ctx.catalog["clave"] == x["clave"]]
        base = _ficha(r.iloc[0]) if len(r) else {"id": x["clave"], "nombre": x["clave"]}
        filas.append({**base, "prioridad": x["prioridad"], "precio_objetivo": x["precio_objetivo"], "notas": _txt(x["notas"], 120),
                      "agregado": x["agregado"], "precio_referencia_min": _num(ref.get(x["clave"], float("nan"))),
                      "ya_lo_tengo": any(b["clave"] == x["clave"] for b in ctx.d["coleccion"])})
    fin = finanzas.resumen_deseos(ctx.d, ctx.catalog, ctx.offers)
    return {"total_deseos": len(ctx.d["deseos"]), "filtrados": len(items), "mostrados": len(filas), "deseos": filas,
            "totales_calculados": {k: fin[k] for k in ("estimado", "objetivos", "con_referencia", "sin_referencia", "con_objetivo", "ahorro", "ahorro_n")},
            "sin_datos": not ctx.d["deseos"], "nota": "Estimados con precios locales de referencia; un precio faltante nunca cuenta como $0."}


def obtener_preferencias(ctx: Contexto, a: dict) -> dict:
    r = adn.construir(ctx.d, ctx.catalog)
    alta = [x["clave"] for x in ctx.d["deseos"] if x["prioridad"] == "Alta"]
    nombres = dict(zip(ctx.catalog["clave"], ctx.catalog["perfume"]))
    return {
        "preferencias_explicitas": {**r["preferencias"], "deseos_prioridad_alta": [nombres.get(k, k) for k in alta[:10]],
                                    "hay_preferencias_declaradas": r["hay_preferencias"]},
        "composicion_de_la_coleccion_no_es_gusto": {"perfumes": r["perfumes_en_coleccion"], "familias": r["familias"][:8],
                                                    "acordes": r["acordes"][:10], "categorias": r["categorias"][:6]},
        "cobertura_de_datos": r["cobertura"], "diversidad": r["diversidad"], "redundancias": r["redundancias"][:5],
        "familias_ausentes_en_la_coleccion": r["familias_ausentes"], "suficiente_para_un_perfil": r["suficiente"],
        "limitacion": r["limitacion"],
        "nota": "Las preferencias explícitas (favoritos, valoraciones, comentarios) son lo que el usuario declaró. Lo demás se "
                "infiere de lo que posee, y poseer no implica que guste."}


def obtener_perfil_olfativo(ctx: Contexto, a: dict) -> dict:
    r = ctx.fila(a["id"])
    campos = {"familia": _txt(r["familia"]), "acordes": _listas(r, "acordes"), "notas_salida": _listas(r, "notas_salida"),
              "notas_corazon": _listas(r, "notas_corazon"), "notas_fondo": _listas(r, "notas_fondo"),
              "temporadas": _listas(r, "temporadas"), "ocasiones": _listas(r, "ocasiones"), "duracion": _txt(r["duracion"]),
              "proyeccion": _txt(r["proyeccion"]), "descripcion": _txt(r["descripcion"], 300)}
    faltan = [c for c, v in campos.items() if not v]
    inv = ctx.investigaciones.get(a["id"])
    return {**_ficha(r), "perfil": campos, "datos_faltantes": faltan, "sin_datos": len(faltan) == len(campos),
            "investigacion_guardada": ({"fecha": inv.get("fecha"), "modelo": inv.get("modelo"),
                                        "campos": {c: (v.get("estado") if isinstance(v, dict) else v) for c, v in (inv.get("campos") or {}).items()}}
                                       if inv else None),
            "nota": "Los datos olfativos son solo los que el usuario capturó o aprobó; no se infieren. Para investigar más a fondo, el "
                    "usuario puede usar el «Asistente de investigación» de la ficha del perfume (requiere su autorización)."}


def comparar_perfumes(ctx: Contexto, a: dict) -> dict:
    filas = [ctx.fila(k) for k in dict.fromkeys(a["ids"])]
    if len(filas) < 2:
        raise ErrorHerramienta("Indica al menos 2 ids distintos.")
    pares = [{**_ficha(r), "familia": _txt(r["familia"]), "acordes": _listas(r, "acordes"),
              "notas": [*_listas(r, "notas_salida"), *_listas(r, "notas_corazon"), *_listas(r, "notas_fondo")],
              "temporadas": _listas(r, "temporadas"), "ocasiones": _listas(r, "ocasiones")} for r in filas]
    def comun(campo):
        conj = [{norm(x) for x in p[campo]} for p in pares]
        return sorted(set.intersection(*conj)) if all(conj) else None
    sin = [p["nombre"] for p in pares if not (p["familia"] or p["acordes"] or p["notas"])]
    return {"perfumes": pares, "acordes_compartidos": comun("acordes"), "notas_compartidas": comun("notas"),
            "misma_familia": (len({norm(p["familia"]) for p in pares}) == 1) if all(p["familia"] for p in pares) else None,
            "sin_datos_olfativos": sin,
            "nota": "None = no hay datos suficientes en todos los perfumes para comparar ese aspecto; sin porcentajes de similitud."}


def historial_compras(ctx: Contexto, a: dict) -> dict:
    df = finanzas.compras_df(ctx.d, ctx.catalog)
    if a.get("id"):
        ctx.fila(a["id"])
    df = finanzas.filtrar(df, a.get("desde"), a.get("hasta"), [a["id"]] if a.get("id") else ())
    filas = [{"id": r.clave, "perfume": r.perfume, "marca": r.marca, "fecha": r.fecha.date().isoformat(), "tienda": r.tienda,
              "ml": r.ml, "cantidad": r.cantidad, "total": r.total} for r in df.head(a.get("limite", 15)).itertuples()]
    return {"compras": len(df), "total_gastado": finanzas.dinero(df["total"].sum()), "mostradas": len(filas), "detalle": filas,
            "sin_datos": df.empty, "nota": "El gasto sale solo de compras registradas; botellas sin compra tienen costo desconocido, no $0."}


def resumen_gastos(ctx: Contexto, a: dict) -> dict:
    df = finanzas.compras_df(ctx.d, ctx.catalog)
    if a.get("anio"):
        df = df[df["anio"] == a["anio"]]
    res = finanzas.resumen_gasto(df, ctx.hoy)
    mensual = finanzas.gasto_mensual(df, ctx.hoy).tail(12)
    return {"anio": a.get("anio"), **res, "promedios": finanzas.precios_promedio(df),
            "por_marca": {k: float(v) for k, v in finanzas.agrupar(df, "marca").head(5).items()},
            "por_categoria": {k: float(v) for k, v in finanzas.agrupar(df, "categoria").head(5).items()},
            "por_tienda": {k: float(v) for k, v in finanzas.agrupar(df, "tienda").head(5).items()},
            "gasto_mensual_ultimos_12": dict(zip(mensual["mes"], mensual["total"])),
            "botellas_sin_costo_registrado": finanzas.botellas_sin_costo(ctx.d), "sin_datos": df.empty,
            "nota": "Cifras calculadas en Python a partir de las compras registradas por el usuario."}


def consultar_presupuesto(ctx: Contexto, a: dict) -> dict:
    mes = a.get("mes") or finanzas.mes_de(ctx.hoy)
    df = finanzas.compras_df(ctx.d, ctx.catalog)
    gasto = finanzas.dinero(df.loc[df["mes"] == mes, "total"].sum())
    p = ctx.presupuestos.get(mes)
    return {"mes": mes, "gasto_del_mes": gasto, "presupuesto_definido": p is not None,
            "estado": finanzas.estado_presupuesto(p, gasto) if p is not None else None,
            "presupuestos_registrados": sorted(ctx.presupuestos)[-6:],
            "nota": "El presupuesto es opcional; si no hay uno definido, no se puede hablar de exceso o restante."}


def comparar_precios_referencia(ctx: Contexto, a: dict) -> dict:
    r = ctx.fila(a["id"])
    o = ctx.offers[ctx.offers["clave"] == a["id"]].sort_values("precio")
    grupos, sin = data.grupos_comparables(o)
    filas = [{"tienda": x.plataforma, "vendedor": x.vendedor, "ml": None if pd.isna(x.ml) else int(x.ml), "precio": _num(x.precio),
              "origen": x.origen_precio if "origen_precio" in o else "Importado",
              "fecha": (x.fecha_precio if "fecha_precio" in o else None) or None} for x in o.head(a.get("limite", 10)).itertuples()]
    return {**_ficha(r), "precios": filas, "total_precios": len(o), "sin_datos": o.empty,
            "grupos_comparables": [{"concentracion": g["concentracion"], "ml": g["ml"], "precios": g["ofertas"], "menor": _num(g["menor"]),
                                    "mayor": _num(g["mayor"]), "diferencia": _num(g["ahorro"]) if g["ahorro"] is not None else None}
                                   for g in grupos], "sin_presentacion_comparable": sin, "nota": NOTA_PRECIOS}


# ------------------------------------------------------------------ registro de herramientas
def _p(tipo, desc, **kw):
    return {"type": tipo, "description": desc, **kw}


_LIM = lambda mx, d: _p("integer", f"Máximo de filas (1-{mx}, por defecto {d}).", minimum=1, maximum=mx)   # noqa: E731
_ID = _p("string", "Id de perfume devuelto por otra herramienta (casa | perfume | concentración).", maxLength=MAX_ID)
_CONCS = ["EDT", "EDP", "EDP Intense", "Parfum", "Extrait", "Eau Forte", "Colonia"]

HERRAMIENTAS: dict[str, dict] = {
    "buscar_catalogo": {"fn": buscar_catalogo, "descripcion": "Busca perfumes en el catálogo local (importado y agregado por el usuario) por texto, "
                        "marca, concentración, familia o acorde. Devuelve ids, ficha básica y su estado personal.",
                        "propiedades": {"consulta": _p("string", "Texto en nombre o marca.", maxLength=80), "marca": _p("string", "Marca exacta.", maxLength=80),
                                        "concentracion": _p("string", "Concentración.", enum=_CONCS), "familia": _p("string", "Familia olfativa.", maxLength=60),
                                        "acorde": _p("string", "Acorde.", maxLength=60),
                                        "publico": _p("string", "Público comercial y/o tendencia olfativa percibida (independientes); lo no clasificado no se incluye.",
                                                      enum=usuario.PUBLICOS),
                                        "con_precio": _p("boolean", "Solo con precio de referencia local."),
                                        "estado": _p("string", "Solo lo que el usuario tiene o lo que desea (pueden coincidir).", enum=["lo_tengo", "en_deseos"]),
                                        "desplazamiento": _p("integer", "Filas a saltar (paginación).", minimum=0, maximum=500),
                                        "limite": _LIM(15, 8)}, "requeridos": []},
    "obtener_coleccion": {"fn": obtener_coleccion, "descripcion": "Busca en TODA la colección del usuario (filtros opcionales) y devuelve filas compactas "
                          "paginadas (familia, acordes, botellas, favorito, estrellas) más cifras de la colección completa (totales, familias, cobertura de datos).",
                          "propiedades": {"consulta": _p("string", "Texto en nombre o marca.", maxLength=80), "familia": _p("string", "Familia olfativa.", maxLength=60),
                                          "acorde": _p("string", "Acorde.", maxLength=60),
                                          "publico": _p("string", "Público comercial y/o tendencia olfativa percibida; lo no clasificado no se incluye.", enum=usuario.PUBLICOS),
                                          "solo_favoritos": _p("boolean", "Solo favoritos."), "solo_con_datos": _p("boolean", "Solo perfumes con familia o acordes registrados."),
                                          "desplazamiento": _p("integer", "Filas a saltar (paginación).", minimum=0, maximum=500), "limite": _LIM(40, 25)}, "requeridos": []},
    "obtener_lista_deseos": {"fn": obtener_lista_deseos, "descripcion": "Lista de deseos con prioridad, precio objetivo, notas y precio de referencia local; "
                             "incluye totales calculados en Python.",
                             "propiedades": {"prioridad": _p("string", "Filtra por prioridad.", enum=["Alta", "Media", "Baja"]), "limite": _LIM(30, 20)}, "requeridos": []},
    "obtener_preferencias": {"fn": obtener_preferencias, "descripcion": "Preferencias EXPLÍCITAS del usuario (favoritos, valoraciones, comentarios, deseos de "
                             "prioridad alta) separadas de la composición de su colección (poseer no implica gustar); cobertura, diversidad, redundancias y huecos.",
                             "propiedades": {}, "requeridos": []},
    "obtener_perfil_olfativo": {"fn": obtener_perfil_olfativo, "descripcion": "Metadatos olfativos guardados de un perfume (familia, acordes, notas, "
                                "temporadas, ocasiones…), datos faltantes y fecha de su investigación aprobada.",
                                "propiedades": {"id": _ID}, "requeridos": ["id"]},
    "comparar_perfumes": {"fn": comparar_perfumes, "descripcion": "Compara 2 o 3 perfumes con los datos guardados: acordes y notas compartidos, familia, uso.",
                          "propiedades": {"ids": _p("array", "Ids a comparar.", items={"type": "string"}, minItems=2, maxItems=3)}, "requeridos": ["ids"]},
    "historial_compras": {"fn": historial_compras, "descripcion": "Compras registradas (fecha, tienda, ml, total) con total calculado; filtra por perfume o fechas.",
                          "propiedades": {"id": _ID, "desde": _p("string", "Fecha AAAA-MM-DD.", pattern="fecha", maxLength=10),
                                          "hasta": _p("string", "Fecha AAAA-MM-DD.", pattern="fecha", maxLength=10), "limite": _LIM(20, 15)}, "requeridos": []},
    "resumen_gastos": {"fn": resumen_gastos, "descripcion": "Resumen de gasto personal calculado: total, mes, año, promedios, por marca/categoría/tienda y por mes.",
                       "propiedades": {"anio": _p("integer", "Año.", minimum=2000, maximum=2100)}, "requeridos": []},
    "consultar_presupuesto": {"fn": consultar_presupuesto, "descripcion": "Presupuesto mensual (si existe), gasto del mes y restante.",
                              "propiedades": {"mes": _p("string", "Mes AAAA-MM (por defecto el actual).", pattern="mes", maxLength=7)}, "requeridos": []},
    "comparar_precios_referencia": {"fn": comparar_precios_referencia, "descripcion": "Precios de referencia LOCALES (importados del Excel o registrados a mano) de "
                                    "una variante y su comparación solo entre misma concentración y ml. No son ofertas verificadas ni en vivo.",
                                    "propiedades": {"id": _ID, "limite": _LIM(15, 10)}, "requeridos": ["id"]},
}


def esquemas() -> list[dict]:
    """Definiciones en el formato de la API Messages (input_schema explícito, sin propiedades adicionales)."""
    return [{"name": n, "description": h["descripcion"],
             "input_schema": {"type": "object", "properties": {k: {kk: vv for kk, vv in v.items() if kk != "pattern"} for k, v in h["propiedades"].items()},
                              "required": h["requeridos"], "additionalProperties": False}} for n, h in HERRAMIENTAS.items()]


def _esquema_validacion(h: dict) -> dict:
    return {"properties": h["propiedades"], "required": h["requeridos"]}


def ejecutar(nombre: str, args, ctx: Contexto, max_chars: int = 3500) -> tuple[dict, bool]:
    """Ejecuta una herramienta con validación. Devuelve (resultado, es_error). Nunca lanza por datos inválidos."""
    h = HERRAMIENTAS.get(nombre)
    if not h:
        return {"error": f"Herramienta desconocida: {nombre!r}."}, True
    try:
        a = validar(_esquema_validacion(h), args or {})
        if a.get("id"):
            ctx.fila(a["id"])
        if a.get("ids"):
            for k in a["ids"]:
                ctx.fila(k)
        res = h["fn"](ctx, a)
    except ErrorHerramienta as e:
        return {"error": str(e)}, True
    txt = json.dumps(res, ensure_ascii=False, default=str)
    if len(txt) > max_chars and isinstance(res, dict):               # recorta por FILAS completas (nunca JSON a medias) y lo declara
        lista = next((k for k, v in res.items() if isinstance(v, list) and v and isinstance(v[0], dict)), None)
        if lista:
            filas, total = list(res[lista]), len(res[lista])
            while filas and len(json.dumps({**res, lista: filas}, ensure_ascii=False, default=str)) > max_chars - 200:
                filas.pop()
            if filas:
                res = {**res, lista: filas, "hay_mas": True, **({"mostrados": len(filas)} if "mostrados" in res else {}), "resultado_recortado": {"mostrados": len(filas), "disponibles": total,
                       "nota": "Recortado por tamaño: solo viste esas filas; pide la siguiente página (desplazamiento) o filtra, y no afirmes haber revisado todo."}}
                txt = json.dumps(res, ensure_ascii=False, default=str)
    if len(txt) > max_chars:
        return {"truncado": True, "parcial": txt[: max(max_chars - 80, 0)],
                "nota": "Resultado recortado por tamaño: pide menos filas o un filtro."}, False
    return res, False


def ids_en(res, ctx: Contexto) -> list[str]:
    """Ids de perfume presentes en un resultado y que existen en el catálogo (validados)."""
    vistos, validos = [], set(ctx.catalog["clave"])
    def rec(x):
        if isinstance(x, dict):
            i = x.get("id")
            if isinstance(i, str) and i in validos and i not in vistos:
                vistos.append(i)
            for v in x.values():
                rec(v)
        elif isinstance(x, list):
            for v in x:
                rec(v)
    rec(res)
    return vistos
