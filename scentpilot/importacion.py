"""Importación masiva de la colección (texto o CSV): análisis, coincidencias con el catálogo y escritura con respaldo.

- Sin IA, sin red, sin enriquecimiento: solo lo que escribió el usuario. Lo desconocido (casa, concentración, ml, fecha, costo) queda desconocido.
- Las botellas se registran como «Ya lo tenía»: nunca se crean compras ni gastos.
- Una coincidencia exacta (casa + perfume + concentración) reutiliza el catálogo; lo dudoso queda marcado para confirmación manual.
  Nunca se fusionan concentraciones ni ediciones distintas.
- «Inspiración» es una clasificación independiente: no se mezcla con el original que la inspiró ni hereda sus datos o precios.
"""
from __future__ import annotations

import csv
import difflib
import hashlib
import io
import re
from datetime import datetime
from pathlib import Path

import pandas as pd

from . import identidad, personal, usuario
from .data import CATEGORIAS, clave as clave_de
from .formulario import DURACION, NA, OCASIONES, PROYECCION, TEMPORADAS
from .usuario import norm
from .verificacion import _nombre_base, conc_canonica

CLASES = ["Principal", "Inspiración"]
CONCS = ["", "EDP", "EDT", "Extrait", "Parfum", "EDP Intense", "Colonia"]
CARPETA = "importacion"
REGISTRO = "importaciones.json"
PENDIENTES = "pendientes.json"
PROCEDENCIA = "procedencia_importacion.json"
MAX_FILAS = 500
_SEP = re.compile(r"\s*[–—]\s*|\s+-\s+")                          # guion o raya (la raya puede ir sin espacios; el guion lleva espacios: «Mercedes-Benz»)
_PAREN = re.compile(r"\s*\(([^()]*)\)\s*$")                          # referencia opcional al final: «Dominio Supremo (Stronger with You)»
_ENCABEZADO = re.compile(r"^(lista|coleccion|seccion)?\s*(de\s+)?(principal|inspiracion(es)?)$")
_NUM = re.compile(r"^\s*\d+\s*[.)]\s*")
_CONC_FINAL = re.compile(r"\s+(eau de parfum|eau de toilette|extrait de parfum)\s*$", re.I)
_CONC_TXT = {"eau de parfum": "EDP", "eau de toilette": "EDT", "extrait de parfum": "Extrait"}


def fila(entrada: str, marca: str = "", nombre: str = "", conc: str = "", ml=None, cantidad: int = 1, clase: str = "Principal",
         inspirado_en: str = "", tendencia: str = "", campos: dict | None = None, avisos: list | None = None, original: str = "") -> dict:
    """`tendencia` (opcional): orientación olfativa percibida (Masculina/Femenina/Equilibrada); vacía = No determinada. Solo se guarda en perfumes NUEVOS."""
    return {"entrada": entrada, "marca": marca.strip(), "nombre": nombre.strip(), "conc": conc or "", "ml": ml, "cantidad": cantidad,
            "clase": clase if clase in CLASES else "Principal", "inspirado_en": inspirado_en.strip(),
            "tendencia": tendencia if tendencia in usuario.TENDENCIAS else "",
            # metadatos enriquecidos SIN procesar (texto tal cual; se validan en `normalizar`), avisos de lectura y texto original del bloque
            "campos": {k: str(v).strip() for k, v in (campos or {}).items() if v is not None and str(v).strip()},
            "avisos": list(avisos or []), "original": original or entrada}


# ------------------------------------------------------------------ lectura de la lista
def _separar(linea: str, clase: str) -> dict:
    """'Casa – Perfume' -> casa y perfume. Sin separador no se inventa la casa. Solo una concentración EXPLÍCITA al final se extrae."""
    partes = _SEP.split(linea, maxsplit=1)
    marca, nombre = (partes[0], partes[1]) if len(partes) == 2 and partes[0].strip() and partes[1].strip() else ("", linea)
    ref = ""
    if clase == "Inspiración" and (p := _PAREN.search(nombre)) and nombre[:p.start()].strip():
        ref, nombre = p.group(1).strip(), nombre[:p.start()]          # solo lo que el usuario escribió; sin paréntesis queda desconocida
    conc = ""
    m = _CONC_FINAL.search(nombre)
    if m and len(nombre) > m.end() - m.start():
        conc = _CONC_TXT[norm(m.group(1))]
        nombre = nombre[:m.start()]
    return fila(linea, marca, nombre, conc, clase=clase, inspirado_en=ref)


# ------------------------------------------------------------------ formato enriquecido (bloques «Campo: valor»)
# Nombre de campo (normalizado: sin acentos ni mayúsculas) -> clave interna. Solo «Marca» y «Nombre» son obligatorios.
CAMPOS_ALIAS = {"marca": "marca", "nombre": "nombre", "categoria": "categoria", "inspirado en": "inspirado_en", "concentracion": "conc",
                "publico": "publico", "tendencia olfativa": "tendencia", "familia olfativa": "familia", "acordes principales": "acordes",
                "notas de salida": "notas_salida", "notas de corazon": "notas_corazon", "notas de fondo": "notas_fondo", "duracion": "duracion",
                "proyeccion": "proyeccion", "temporadas": "temporadas", "ocasiones": "ocasiones", "tamano ml": "ml", "favorito": "favorito",
                "valoracion": "valoracion", "recompra": "recompra", "fuentes": "fuentes"}
CAMPOS_BRUTOS = ["categoria", "publico", "familia", "acordes", "notas_salida", "notas_corazon", "notas_fondo", "duracion", "proyeccion",
                 "temporadas", "ocasiones", "favorito", "valoracion", "recompra", "fuentes"]       # los demás tienen columna propia
ENUMS = {"categoria": [c for c in CATEGORIAS if c != "Sin clasificar"], "publico": usuario.PUBLICOS_REGISTRO,
         "duracion": [x for x in DURACION if x != NA], "proyeccion": [x for x in PROYECCION if x != NA]}
ENUMS_LISTA = {"temporadas": TEMPORADAS, "ocasiones": OCASIONES}
TEXTO_LISTA = {"acordes", "notas_salida", "notas_corazon", "notas_fondo"}
_CLAVE = re.compile(r"^([^:/\\]{2,40}?)\s*:\s*(.*)$")
_URL = re.compile(r"^https?://\S+$", re.I)
_ETIQ = {"categoria": "Categoría", "publico": "Público", "duracion": "Duración", "proyeccion": "Proyección"}
_SI, _NO = {"si", "yes", "true", "1", "x"}, {"no", "false", "0"}


def _valores(txt: str) -> list[str]:
    """Listas: separador «;» (si no hay «;», también se acepta la coma). Vacío -> lista vacía."""
    t = (txt or "").strip()
    return [p.strip() for p in (t.split(";") if ";" in t else t.split(",")) if p.strip()]


def _de(valor: str, opciones: list[str]) -> str | None:
    return next((o for o in opciones if norm(o) == norm(valor)), None)


def _bool(v: str):
    n = norm(v)
    return True if n in _SI else False if n in _NO else None


def normalizar(campos: dict) -> dict:
    """Valida el texto bruto de los campos enriquecidos con las enumeraciones de la app. Lo inválido se señala y se omite;
    lo vacío queda desconocido (nunca se interpreta como una preferencia negativa). Devuelve meta, favorito, valoración, recompra, fuentes y avisos."""
    meta, avisos, c = {}, [], campos or {}
    for k, ops in ENUMS.items():
        if c.get(k):
            if (v := _de(c[k], ops)):
                meta[k] = v
            else:
                avisos.append(f"{_ETIQ.get(k, k.capitalize())}: «{c[k]}» no es válido (usa {', '.join(ops)}).")
    for k, ops in ENUMS_LISTA.items():
        malos = []
        for x in _valores(c.get(k, "")):
            (meta.setdefault(k, []).append(_de(x, ops)) if _de(x, ops) else malos.append(x))
        if malos:
            avisos.append(f"{k.capitalize()}: «{'; '.join(malos)}» no es válido (usa {', '.join(ops)}).")
        if k in meta:
            meta[k] = list(dict.fromkeys(meta[k]))
    for k in TEXTO_LISTA:
        if (v := _valores(c.get(k, ""))):
            meta[k] = list(dict.fromkeys(x[:60] for x in v))[:20]
    if c.get("familia"):
        meta["familia"] = c["familia"][:80]
    fav = _bool(c["favorito"]) if c.get("favorito") else None
    rec = _bool(c["recompra"]) if c.get("recompra") else None
    for k, v in (("favorito", fav), ("recompra", rec)):
        if c.get(k) and v is None:
            avisos.append(f"{k.capitalize()}: «{c[k]}» no es válido (usa Sí o No).")
    val = None
    if c.get("valoracion"):
        m = re.match(r"^\s*([1-5])\s*(/\s*5|estrellas?|★)?\s*$", c["valoracion"], re.I)
        val = int(m.group(1)) if m else None
        if not m:
            avisos.append(f"Valoración: «{c['valoracion']}» no es válida (usa un número del 1 al 5).")
    fuentes = []
    for x in [p.strip() for p in (c.get("fuentes") or "").split(";") if p.strip()][:10]:
        titulo, _, url = x.rpartition("|")
        url = url.strip()
        if _URL.match(url):
            fuentes.append({"titulo": titulo.strip() or None, "url": url})
        else:
            avisos.append(f"Fuente «{x[:60]}» no es una URL http(s) válida.")
    return {"meta": meta, "fav": fav, "val": val, "recompra": rec, "fuentes": list({f["url"]: f for f in fuentes}.values()), "avisos": avisos}


def _fila_de_bloque(b: dict) -> dict:
    c, avisos = b["campos"], list(b["avisos"])
    conc = ""
    if c.get("conc"):
        conc = conc_canonica(c["conc"]) or ""
        if not conc:
            avisos.append(f"Concentración: «{c['conc']}» no se reconoce (usa EDT, EDP, EDP Intense, Parfum, Extrait, Colonia o Eau Forte).")
    ml = None
    if c.get("ml"):
        m = re.match(r"^\s*(\d{1,4})\s*(ml)?\s*$", c["ml"], re.I)
        ml = int(m.group(1)) if m and int(m.group(1)) > 0 else None
        if ml is None:
            avisos.append(f"Tamaño ml: «{c['ml']}» no es válido (un número entero).")
    ten = ""
    if c.get("tendencia"):
        ten = _de(c["tendencia"], usuario.TENDENCIAS) or ""
        if not ten and norm(c["tendencia"]) != "no determinada":
            avisos.append(f"Tendencia olfativa: «{c['tendencia']}» no es válida (usa {', '.join(usuario.TENDENCIAS)}).")
    if c.get("inspirado_en") and b["clase"] == "Principal":
        avisos.append("Tiene «Inspirado en» pero está en LISTA PRINCIPAL: cámbiala a Inspiración si es una inspiración.")
    marca, nombre = c.get("marca", ""), c.get("nombre", "")
    entrada = f"{marca} – {nombre}" if marca and nombre else (nombre or marca or b["lineas"][0])
    return fila(entrada, marca, nombre, conc, ml, 1, b["clase"], c.get("inspirado_en", ""), ten,
                {k: c[k] for k in CAMPOS_BRUTOS if c.get(k)}, avisos, "\n".join(b["lineas"]))


def parsear_texto(texto: str) -> list[dict]:
    """Una entrada por línea («Casa – Perfume»; numeración opcional). Encabezados «Principal»/«Inspiración» (con # opcional) cambian la clase."""
    clase, out, bloque = "Principal", [], None
    for linea in (texto or "").splitlines():
        t = linea.strip()
        if not t:                                                   # línea en blanco: termina el bloque estructurado
            if bloque:
                out.append(_fila_de_bloque(bloque))
                bloque = None
            continue
        enc = norm(t.lstrip("#").strip()).rstrip(":").strip()
        if t.startswith("#") or _ENCABEZADO.match(enc) or enc.startswith(("principal ", "inspiracion ", "coleccion principal", "coleccion de inspiracion")):
            if bloque:
                out.append(_fila_de_bloque(bloque))
                bloque = None
            if "inspiraci" in enc:
                clase = "Inspiración"
            elif "principal" in enc:
                clase = "Principal"
            continue
        km = _CLAVE.match(t)
        if km and norm(km.group(1)) in CAMPOS_ALIAS and not km.group(2).startswith("//"):
            if bloque is None:
                bloque = {"clase": clase, "campos": {}, "avisos": [], "lineas": [], "ultimo": None}
            k = CAMPOS_ALIAS[norm(km.group(1))]
            if k in bloque["campos"]:
                bloque["avisos"].append(f"El campo «{km.group(1)}» aparece dos veces: se usó el primero.")
            else:
                bloque["campos"][k] = km.group(2).strip()
            bloque["ultimo"] = k
            bloque["lineas"].append(t)
            continue
        if bloque:                                                  # dentro de un bloque: continuación (p. ej. más URLs) o campo desconocido
            bloque["lineas"].append(t)
            if km and not t.lower().startswith("http"):
                bloque["avisos"].append(f"Campo desconocido «{km.group(1)}»: se ignoró.")
            elif bloque["ultimo"] and bloque["ultimo"] not in ("marca", "nombre"):
                bloque["campos"][bloque["ultimo"]] = (bloque["campos"].get(bloque["ultimo"], "") + "; " + t).strip("; ")
            else:
                bloque["avisos"].append(f"Línea no reconocida: «{t[:50]}».")
            continue
        t = _NUM.sub("", t).strip()
        if t:
            out.append(_separar(t, clase))
    if bloque:
        out.append(_fila_de_bloque(bloque))
    if len(out) > MAX_FILAS:
        raise ValueError(f"La lista tiene {len(out)} entradas; el máximo por importación es {MAX_FILAS}.")
    return out


_ALIAS_COL = {"marca": "marca", "casa": "marca", "brand": "marca", "perfume": "nombre", "nombre": "nombre", "fragancia": "nombre",
              "concentracion": "conc", "ml": "ml", "tamano": "ml", "tamano ml": "ml", "cantidad": "cantidad", "botellas": "cantidad",
              "clasificacion": "clase", "tipo": "clase", "clase": "clase", "inspirado en": "inspirado_en", "inspiracion de": "inspirado_en", "tendencia": "tendencia", "tendencia olfativa": "tendencia",
              "referencia": "inspirado_en", **{n: k for n, k in CAMPOS_ALIAS.items() if k in CAMPOS_BRUTOS}}


def _entero(v, defecto):
    try:
        n = int(float(str(v).replace(",", ".").strip()))
        return n if n > 0 else defecto
    except ValueError:
        return defecto


def parsear_csv(texto: str) -> list[dict]:
    """CSV con encabezados (casa/marca, perfume, concentración, ml, cantidad, clasificación, inspirado en). Sin encabezados reconocibles se usa como texto."""
    texto = (texto or "").lstrip("\ufeff")
    muestra = texto[:2000]
    try:
        dialecto = csv.Sniffer().sniff(muestra, delimiters=",;\t")
    except csv.Error:
        dialecto = csv.excel
    lector = csv.DictReader(io.StringIO(texto), dialect=dialecto)
    cols = {c: _ALIAS_COL.get(norm(c)) for c in (lector.fieldnames or [])}
    if "nombre" not in cols.values():
        return parsear_texto(texto)
    out = []
    for r in lector:
        v = {cols[c]: (x or "").strip() for c, x in r.items() if c in cols and cols[c] and isinstance(x, str)}
        if not v.get("nombre"):
            continue
        clase = "Inspiración" if "inspiraci" in norm(v.get("clase")) else "Principal"
        conc = v.get("conc", "")
        conc = conc_canonica(conc) or ("" if not conc else conc)
        ml = _entero(v.get("ml"), None) if v.get("ml") else None
        entrada = " – ".join(x for x in (v.get("marca"), v["nombre"]) if x)
        out.append(fila(entrada, v.get("marca", ""), v["nombre"], conc, ml, _entero(v.get("cantidad"), 1), clase, v.get("inspirado_en", ""),
                       (v.get("tendencia", "") or "").capitalize(), {k: v[k] for k in CAMPOS_BRUTOS if v.get(k)}))
        if len(out) > MAX_FILAS:
            raise ValueError(f"El archivo tiene más de {MAX_FILAS} entradas; divídelo en partes.")
    return out


# ------------------------------------------------------------------ coincidencias
def _tokens(s) -> set[str]:
    return set(norm(s).replace("'", " ").split())


def _es_insp(r) -> bool:
    return r.get("clasificacion") == "Inspiración"


def _igual(serie: pd.Series, conc: str | None) -> pd.Series:
    """Misma concentración canónica; «desconocida» solo coincide con desconocida."""
    return serie.isna() if conc is None else serie == conc


def _etiqueta(r) -> str:
    return f"{r['perfume']} — {r['marca']} · {r['concentracion'] if isinstance(r['concentracion'], str) else 'concentración no disponible'}"


UMBRAL_PARECIDO = 0.9      # solo erratas claras («Channel» vs «Chanel»); nombres distintos pero cercanos no se marcan


def _parecidos(cat: pd.DataFrame, marca: str, base: str, conc: str | None, esp: bool, excluir: set) -> list:
    """Registros de la misma casa y clasificación cuyo nombre se parece muchísimo (posible errata). Nunca se fusionan solos."""
    out = []
    for _, r in cat[cat["_m"] == norm(marca)].iterrows():
        if r["clave"] in excluir or _es_insp(r) != esp or r["_base"] == base:
            continue
        if difflib.SequenceMatcher(None, base, r["_base"]).ratio() >= UMBRAL_PARECIDO and (conc is None or r["_conc"] in (None, conc)):
            out.append(r)
    return out


def _vacio(v) -> bool:
    return v is None or (isinstance(v, float) and v != v) or v in ("", [], "Sin clasificar", "No determinada")


def _igual_meta(a, b) -> bool:
    return {norm(x) for x in a} == {norm(x) for x in b} if isinstance(b, list) else norm(a) == norm(b)


def _comparar(r, meta: dict) -> tuple[list[str], list[dict]]:
    """Frente a un registro EXISTENTE: (campos vacíos que se completarían, conflictos con un valor distinto ya guardado)."""
    completa, conflictos = [], []
    for c, nuevo in meta.items():
        actual = r.get(c)
        if isinstance(actual, (list, tuple)) or hasattr(actual, "tolist"):
            actual = list(actual)
        if _vacio(actual):
            completa.append(c)
        elif not _igual_meta(actual, nuevo):
            conflictos.append({"campo": c, "actual": actual, "nuevo": nuevo})
    return completa, conflictos


def evaluar(filas: list[dict], catalog: pd.DataFrame, d: dict, decisiones: dict | None = None) -> list[dict]:
    """Estado de cada fila frente al catálogo y a la colección. `decisiones[i]`: 'nuevo' | 'pendiente' | 'clave:<K>' (elección manual)."""
    decisiones = decisiones or {}
    cat = catalog[~catalog["archivado"]] if "archivado" in catalog else catalog
    cat = cat.copy()
    if "clasificacion" not in cat:
        cat["clasificacion"] = None
    cat["_base"] = [_nombre_base(p) for p in cat["perfume"]]
    cat["_conc"] = [conc_canonica(c) if isinstance(c, str) else None for c in cat["concentracion"]]
    cat["_m"] = [norm(m) for m in cat["marca"]]
    poseidas = {b["clave"] for b in d["coleccion"]}
    deseadas = {x["clave"] for x in d["deseos"]}
    vistos: set = set()
    out = []
    for i, f in enumerate(filas):
        marca, nombre = f["marca"].strip(), f["nombre"].strip()
        conc = conc_canonica(f["conc"]) if f["conc"] else None
        nz = normalizar(f.get("campos"))
        meta = dict(nz["meta"])
        if f.get("tendencia"):
            meta["tendencia_olfativa"] = f["tendencia"]
        if f["clase"] == "Inspiración" and f.get("inspirado_en"):
            meta["inspirado_en"] = f["inspirado_en"]
        res = {**f, "i": i, "clave": None, "candidatos": [], "codigo": "pendiente", "importable": False, "nuevo": False, "estado": "",
               "meta": meta, "prefs": {"favorito": nz["fav"], "valoracion": nz["val"], "recompra": nz["recompra"]}, "fuentes": nz["fuentes"],
               "avisos": list(f.get("avisos") or []) + nz["avisos"], "completa": [], "conflictos": []}
        out.append(res)
        if not nombre:
            res["estado"] = "Pendiente: falta el nombre del perfume."
            continue
        if not marca:
            res["estado"] = ("Pendiente: falta la casa real de esta inspiración (no se asume la del original)." if f["clase"] == "Inspiración"
                             else "Pendiente: falta la casa del perfume (no se inventa).")
            continue
        mism = cat[(cat["_m"] == norm(marca)) & (cat["_base"] == _nombre_base(nombre))]
        exactas = mism[_igual(mism["_conc"], conc)]
        esp = f["clase"] == "Inspiración"
        # conflicto: misma identidad exacta que un perfume de la otra clasificación
        conflicto = exactas[pd.Series([_es_insp(r) != esp for _, r in exactas.iterrows()], index=exactas.index, dtype=bool)]
        if len(conflicto):
            res["estado"] = (f"Pendiente: ya existe en el catálogo como {'original' if esp else 'inspiración'} con la misma identidad "
                             f"({_etiqueta(conflicto.iloc[0])}). Cambia la casa o el nombre si es otro perfume.")
            continue
        mismos = mism[pd.Series([_es_insp(r) == esp for _, r in mism.iterrows()], index=mism.index, dtype=bool)]
        exactas = mismos[_igual(mismos["_conc"], conc)]
        cand = list(exactas["clave"]) if len(exactas) else []
        variantes = mismos[~_igual(mismos["_conc"], conc)]
        dec = decisiones.get(i)
        parecidos = _parecidos(cat, marca, _nombre_base(nombre), conc, esp, set(cand))
        if cand and parecidos:                                    # existe tal cual, pero se parece a otro registro: lo decide el usuario
            res["candidatos"] = [(r["clave"], _etiqueta(r) + (" · ya en tu colección" if r["clave"] in poseidas else "")) for r in parecidos[:5]]
            res["candidatos"] += [(k, _etiqueta(cat[cat["clave"] == k].iloc[0]) + " · tal como lo escribiste") for k in cand[:1]]
            res.update(clave=cand[0], codigo="posible", estado="Posible coincidencia: se parece a otro perfume ya registrado (¿errata?); confirma cuál es.")
        elif cand:
            res.update(clave=cand[0], codigo="existente", estado="Coincide con el catálogo (se reutiliza).", candidatos=[(k, "") for k in cand[:1]])
        elif len(variantes) and conc is None:
            res["candidatos"] = [(r["clave"], _etiqueta(r)) for _, r in variantes.iterrows()]
            res.update(codigo="posible", estado="Posible coincidencia: la concentración no está indicada; confirma cuál es o crea uno nuevo.")
        else:
            posibles = list(parecidos)
            if not len(mism):                                   # parecidos por palabras (misma casa; el nombre del usuario está contenido)
                tk = _tokens(nombre)
                pool = cat[(cat["_m"] == norm(marca)) & pd.Series([_es_insp(r) == esp for _, r in cat.iterrows()], index=cat.index)]
                posibles += [r for _, r in pool.iterrows() if tk and tk <= _tokens(f"{r['perfume']} {r['concentracion'] or ''}")
                             and (conc is None or r["_conc"] in (None, conc)) and r["clave"] not in {p["clave"] for p in posibles}]
            if posibles:
                res["candidatos"] = [(r["clave"], _etiqueta(r) + (" · ya en tu colección" if r["clave"] in poseidas else "")) for r in posibles[:6]]
                res.update(codigo="posible", estado="Posible coincidencia con un perfume del catálogo; confírmala o crea uno nuevo.")
            else:
                res.update(codigo="nuevo", nuevo=True, clave=clave_de(nombre, marca, conc), estado="Nuevo en el catálogo.")
                if len(variantes):
                    res["estado"] += " (existe en otra concentración: no se fusionan)"
        # decisión manual sobre una duda
        if res["codigo"] == "posible":
            if dec == "nuevo" and cand:                          # ya existe exactamente así: no se crea un duplicado
                res.update(codigo="existente", estado="Coincide con el catálogo tal como lo escribiste (lo confirmaste).")
            elif dec == "nuevo":
                res.update(codigo="nuevo", nuevo=True, clave=clave_de(nombre, marca, conc), estado="Nuevo en el catálogo (lo confirmaste).")
            elif isinstance(dec, str) and dec.startswith("clave:") and dec[6:] in {k for k, _ in res["candidatos"]}:
                k = dec[6:]
                cc = cat[cat["clave"] == k].iloc[0]["_conc"]
                if conc is not None and cc != conc:
                    res["estado"] = "Pendiente: la concentración elegida no coincide con la indicada; no se fusionan concentraciones."
                    continue
                res.update(clave=k, codigo="existente", estado="Coincidencia confirmada por ti.")
            else:
                continue
        # ya en la colección / duplicados en la lista
        k = res["clave"]
        if not res["nuevo"] and k in set(cat["clave"]):
            res["completa"], res["conflictos"] = _comparar(cat[cat["clave"] == k].iloc[0], meta)
            v = res["prefs"]["valoracion"]
            previa = (d["valoraciones"].get(k) or {}).get("estrellas")
            if v and previa and previa != v:
                res["conflictos"].append({"campo": "valoracion", "actual": previa, "nuevo": v})
        if k in poseidas:
            res.update(codigo="en_coleccion", estado="Ya está en tu colección: no se duplica la botella." +
                       (" Su deseo de recompra se conserva." if k in deseadas else ""))
            continue
        ident = k if not res["nuevo"] else (norm(marca), _nombre_base(nombre), conc)
        if ident in vistos:
            res.update(codigo="duplicado", estado="Duplicado en esta lista: solo se importa la primera.")
            continue
        vistos.add(ident)
        res["importable"] = True
        if k in deseadas:
            res["estado"] += " También está en tu lista de deseos: se conserva (recompra)."
        if decisiones.get(i) == "pendiente":
            res["importable"] = False
    return out


# ------------------------------------------------------------------ escritura
def _token(clave: str, entrada: str, n: int) -> str:
    return "imp-" + hashlib.sha1(f"{clave}|{entrada}|{n}".encode()).hexdigest()[:8]


def ejecutar(filas: list[dict], catalog: pd.DataFrame, d: dict, decisiones: dict | None = None, elegidas: set[int] | None = None,
             base: Path | None = None, sobrescribir: dict[int, set[str]] | None = None) -> dict:
    """Importa las filas listas (y elegidas). Respaldo previo; botellas «Ya lo tenía»; NUNCA compras ni gastos. Las demás quedan pendientes."""
    base = base or usuario.USER
    ev = evaluar(filas, catalog, d, decisiones)
    listas = [r for r in ev if r["importable"] and (elegidas is None or r["i"] in elegidas)]
    if not listas:
        return {"botellas": 0, "nuevos": 0, "reutilizados": 0, "pendientes": len(ev), "respaldo": None, "errores": []}
    respaldo = identidad.respaldar(base, "importacion")
    existentes, nuevos, reut, bot, errores, detalle, hechos = catalog, 0, 0, 0, [], [], set()
    sobrescribir = sobrescribir or {}
    n_meta = n_prefs = 0
    for r in listas:
        k = r["clave"]
        conc = conc_canonica(r["conc"]) if r["conc"] else None
        if r["nuevo"]:
            ok, msg = usuario.agregar_perfume(r["nombre"], r["marca"], conc, [r["ml"]] if r["ml"] else [], existentes, base)
            if not ok:
                errores.append(f"{r['entrada']}: {msg}")
                continue
            k = msg
            if r["clase"] == "Inspiración":
                usuario.guardar_meta(k, {"clasificacion": "Inspiración", "inspirado_en": r["inspirado_en"] or None}, base)
            existentes = pd.concat([existentes, pd.DataFrame([{"marca": r["marca"], "perfume": r["nombre"], "concentracion": conc}])],
                                   ignore_index=True)
            nuevos += 1
        else:
            reut += 1
        aprobados = set(sobrescribir.get(r["i"], ()))                 # conflictos que el usuario aprobó explícitamente para esta fila
        aplicar = r["meta"] if r["nuevo"] else {c: v for c, v in r["meta"].items() if c in r["completa"] or c in aprobados}
        if aplicar:
            usuario.guardar_meta(k, aplicar, base)
            n_meta += 1
        pref = r["prefs"]
        if pref["favorito"] or pref["valoracion"] or pref["recompra"]:
            dd = personal.cargar(base)
            if pref["favorito"] and k not in dd["favoritos"]:
                personal.toggle_favorito(k, base)
            previa = dd["valoraciones"].get(k) or {}
            if pref["valoracion"] and (not previa.get("estrellas") or "valoracion" in aprobados):
                personal.valorar(k, pref["valoracion"], previa.get("comentario", ""), base)
            if pref["recompra"]:                                     # «Sí»: también en deseos; un deseo existente se conserva tal cual
                personal.agregar_deseo(k, base=base)
            n_prefs += 1
        if r["fuentes"]:                                             # procedencia: importada, SIN verificar; nunca se abren ni consultan
            prov = personal_json(base, PROCEDENCIA, {})
            ant = prov.get(k, {}).get("fuentes", [])
            prov[k] = {"fecha": datetime.now().isoformat(timespec="seconds"), "origen": "Importación de texto", "estado": "importado, sin verificar",
                       "campos": sorted(r["meta"]), "fuentes": list({x["url"]: x for x in [*ant, *r["fuentes"]]}.values())}
            personal.escribir_json(base / PROCEDENCIA, prov)
        n = 0
        for j in range(max(1, int(r["cantidad"] or 1))):
            if personal.agregar_botella(k, "Ya lo tenía", r["ml"], None, "Importada de mi lista", _token(k, r["entrada"], j), base):
                n += 1
        bot += n
        detalle.append({"entrada": r["entrada"], "clave": k, "botellas": n, "nuevo": r["nuevo"], "clase": r["clase"]})
        hechos.add(r["i"])
    pendientes = [f for i, f in enumerate(filas) if i not in hechos]
    reg = personal_json(base, REGISTRO, [])
    reg.append({"fecha": datetime.now().isoformat(timespec="seconds"), "respaldo": respaldo.name, "filas": detalle, "pendientes": len(pendientes)})
    personal.escribir_json(base / REGISTRO, reg)
    personal.escribir_json(base / CARPETA / PENDIENTES, pendientes)
    return {"botellas": bot, "nuevos": nuevos, "reutilizados": reut, "pendientes": len(pendientes), "respaldo": respaldo, "errores": errores,
            "metadatos": n_meta, "preferencias": n_prefs}


def personal_json(base: Path, nombre: str, defecto):
    return usuario._read(base / nombre, defecto)


# ------------------------------------------------------------------ listas guardadas (zona local, fuera de Git)
def listas_guardadas(base: Path | None = None) -> list[str]:
    carpeta = (base or usuario.USER) / CARPETA
    return sorted(p.name for p in carpeta.glob("*.txt")) if carpeta.exists() else []


def leer_lista(nombre: str, base: Path | None = None) -> str:
    p = (base or usuario.USER) / CARPETA / Path(nombre).name           # solo dentro de la carpeta de importación
    return p.read_text(encoding="utf-8")


def leer_pendientes(base: Path | None = None) -> list[dict]:
    datos = usuario._read((base or usuario.USER) / CARPETA / PENDIENTES, [])
    return [fila(x["entrada"], x.get("marca", ""), x.get("nombre", ""), x.get("conc", ""), x.get("ml"), x.get("cantidad", 1),
                 x.get("clase", "Principal"), x.get("inspirado_en", ""), x.get("tendencia", ""),
                 x.get("campos"), x.get("avisos"), x.get("original", "")) for x in datos if isinstance(x, dict) and x.get("entrada")]
