"""Comparación LOCAL de 2 o 3 perfumes: solo metadatos registrados, cálculo determinista en Python (sin IA, sin red, sin porcentajes)."""
from __future__ import annotations

from .usuario import norm

LISTAS = [("acordes", "acordes"), ("notas_salida", "notas de salida"), ("notas_corazon", "notas de corazón"),
          ("notas_fondo", "notas de fondo"), ("temporadas", "temporadas"), ("ocasiones", "ocasiones")]
ESCALAS = [("tendencia_olfativa", "tendencia olfativa"), ("duracion", "duración"), ("proyeccion", "proyección"), ("familia", "familia olfativa"), ("publico", "público")]


def _lista(v) -> list[str]:
    try:
        return [str(x) for x in list(v) if str(x).strip()]
    except TypeError:
        return []


def _texto(v) -> str | None:
    return v.strip() if isinstance(v, str) and v.strip() and v.strip() != "No disponible" else None


def _interseccion(listas: list[list[str]]) -> list[str]:
    if not listas or any(not l for l in listas):
        return []
    comunes = {norm(x) for x in listas[0]}
    for l in listas[1:]:
        comunes &= {norm(x) for x in l}
    return [x for x in listas[0] if norm(x) in comunes]


def comparar_local(rows) -> dict:
    """rows: filas del catálogo (DataFrame con columna `clave`). Devuelve compartidos, diferencias, faltantes y lecturas factuales."""
    perfumes = [{"clave": r["clave"], "nombre": r["perfume"], "marca": r["marca"],
                 **{c: _lista(r.get(c)) for c, _ in LISTAS}, **{c: _texto(r.get(c)) for c, _ in ESCALAS}}
                for _, r in rows.iterrows()]
    etiqueta = {p["clave"]: f"{p['nombre']} ({p['marca']})" for p in perfumes}
    compartido = {c: _interseccion([p[c] for p in perfumes]) for c, _ in LISTAS}
    diferencias, faltantes = [], {p["clave"]: [] for p in perfumes}
    for c, nombre in ESCALAS:
        vals = {p["clave"]: p[c] for p in perfumes}
        for k, v in vals.items():
            if not v:
                faltantes[k].append(nombre)
        con = {k: v for k, v in vals.items() if v}
        if len(set(con.values())) > 1:
            diferencias.append(f"{nombre.capitalize()}: " + "; ".join(f"{etiqueta[k]} → {v}" for k, v in con.items()))
    for c, nombre in LISTAS:
        for p in perfumes:
            if not p[c]:
                faltantes[p["clave"]].append(nombre)
        propios = {p["clave"]: [x for x in p[c] if norm(x) not in {norm(y) for y in compartido[c]}] for p in perfumes if p[c]}
        if len(propios) > 1 and any(propios.values()) and c in ("acordes", "notas_salida", "notas_corazon", "notas_fondo"):
            diferencias.append(f"Solo en uno ({nombre}): " + "; ".join(f"{etiqueta[k]} → {', '.join(v)}" for k, v in propios.items() if v))
    lecturas = []
    n_ac, n_no = len(compartido["acordes"]), sum(len(compartido[c]) for c in ("notas_salida", "notas_corazon", "notas_fondo"))
    fam = {p["familia"] for p in perfumes if p["familia"]}
    completos = sum(1 for p in perfumes if p["acordes"] or p["notas_salida"] or p["notas_corazon"] or p["notas_fondo"])
    if completos < len(perfumes):
        lecturas.append("No hay datos olfativos de todos los perfumes: no se puede evaluar redundancia con fiabilidad.")
    elif len(fam) == 1 and (n_ac >= 2 or n_no >= 3):
        lecturas.append(f"Posible redundancia: misma familia ({next(iter(fam))}) y {n_ac} acorde(s) y {n_no} nota(s) en común.")
    elif n_ac or n_no:
        lecturas.append(f"Comparten {n_ac} acorde(s) y {n_no} nota(s), sin ser claramente redundantes.")
    else:
        lecturas.append("No comparten acordes ni notas registradas: perfiles distintos según los datos disponibles.")
    if compartido["temporadas"] != [] or compartido["ocasiones"] != []:
        pass
    union_t = sorted({t for p in perfumes for t in p["temporadas"]})
    union_o = sorted({t for p in perfumes for t in p["ocasiones"]})
    if union_t or union_o:
        lecturas.append("Juntos cubren " + ("temporadas: " + ", ".join(union_t) if union_t else "") + ("; " if union_t and union_o else "")
                        + ("ocasiones: " + ", ".join(union_o) if union_o else "") + ".")
    return {"perfumes": perfumes, "compartido": compartido, "diferencias": diferencias, "faltantes": faltantes,
            "lecturas": lecturas, "etiquetas": etiqueta}


# ------------------------------------------------------------------ tabla enriquecida con lo investigado por la IA (sin gasto: usa el resultado ya devuelto/en caché)
CAMPOS_TABLA = ["publico", "tendencia_olfativa", "familia", "acordes", "notas_salida", "notas_corazon", "notas_fondo", "duracion", "proyeccion", "temporadas", "ocasiones"]
ORIGENES = {"registrado": "Registrado", "verificado": "Verificado", "reportado": "Reportado", "provisional": "Provisional",
            "no_disponible": "No disponible"}


def _valor_registrado(r, campo):
    v = r.get(campo)
    if campo in ("familia", "duracion", "proyeccion", "publico", "tendencia_olfativa"):
        return _texto(v)
    return _lista(v) or None


def _igual(a, b) -> bool:
    f = lambda v: sorted(norm(x) for x in v) if isinstance(v, list) else [norm(v)]          # noqa: E731
    return f(a) == f(b)


def tabla_enriquecida(rows, res) -> dict:
    """Celdas por (clave, campo) con su procedencia. Lo REGISTRADO siempre manda y nunca se reemplaza; lo investigado solo completa lo que falta:
    - verificado: respaldado por fuentes consultadas y con identidad exacta confirmada;
    - reportado: opinión de usuarios (identidad confirmada);
    - provisional: interpretación sin fuente que la respalde (identidad confirmada);
    - no disponible: sin dato, contradictorio o de una identidad NO confirmada (esto último va aparte, en `provisionales`).
    Devuelve {'celdas', 'provisionales', 'sin_confirmar'}."""
    from . import ia
    perf = ia.perfiles_verificados(res) if res is not None and res.origen != "simulado" else {}
    celdas, provisionales, sin_confirmar = {}, {}, []
    for _, r in rows.iterrows():
        k = r["clave"]
        p = perf.get(k)
        if p is not None and not p["ok"]:
            sin_confirmar.append(k)
        for c in CAMPOS_TABLA:
            reg = _valor_registrado(r, c)
            inv = (p or {}).get("campos", {}).get(c)
            val = inv["valor"] if inv and inv["valor"] else None
            if p is not None and not p["ok"] and val:
                provisionales.setdefault(k, {})[c] = {"valor": val, "estado": inv["estado"]}
                val = None                                            # una identidad sin confirmar jamás llega a la tabla como dato
            ia_ok = bool(val) and inv["estado"] != "contradictorio" and p is not None and p["ok"]
            if reg:
                extra = ({"valor": val, "estado": inv["estado"]} if ia_ok and not _igual(reg, val) else None)
                celdas[(k, c)] = {"valor": reg, "origen": "registrado", "fuentes": [], "ia": extra}
            elif ia_ok:
                est = inv["estado"]
                origen = "verificado" if est == "verificado" else "reportado" if est == "reportado" else "provisional"
                celdas[(k, c)] = {"valor": val, "origen": origen, "fuentes": inv["respaldo"], "ia": None}
            else:
                celdas[(k, c)] = {"valor": None, "origen": "no_disponible", "fuentes": [], "ia": None}
    return {"celdas": celdas, "provisionales": provisionales, "sin_confirmar": sin_confirmar}
