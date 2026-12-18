"""Verificación en Python de una investigación de IA frente a la variante EXACTA (casa + perfume + concentración).

Todo se calcula localmente sobre el resultado ya obtenido (también sobre resultados en caché): no hay llamadas a la IA.
- Identidad: la IA debe confirmar nombre, casa y concentración iguales a los de la variante; si no, no se guarda nada.
- Respaldo: un campo solo figura «verificado» si cita al menos una fuente consultada que corresponda a esta variante.
- Contradicciones: un campo señalado como contradictorio (por la IA o por sus advertencias) no se puede guardar.
"""
from __future__ import annotations

import re

from .usuario import norm

# alias (ya normalizados con `norm`) -> concentración canónica
_ALIAS = {"edt": "EDT", "eau de toilette": "EDT", "toilette": "EDT", "edp": "EDP", "eau de parfum": "EDP",
          "parfum": "Parfum", "perfume": "Parfum", "extrait": "Extrait", "extrait de parfum": "Extrait",
          "edp intense": "EDP Intense", "eau de parfum intense": "EDP Intense", "intense": "EDP Intense",
          "edc": "Colonia", "colonia": "Colonia", "eau de cologne": "Colonia", "cologne": "Colonia",
          "eau forte": "Eau Forte"}
_PATRONES = [(re.compile(r"\beau de parfum intense\b|\bedp intense\b"), "EDP Intense"),
             (re.compile(r"\beau de toilette\b|\bedt\b"), "EDT"),
             (re.compile(r"\beau de parfum\b|\bedp\b"), "EDP"),
             (re.compile(r"\bextrait\b"), "Extrait"),
             (re.compile(r"\beau de cologne\b|\bcologne\b|\bcolonia\b|\bedc\b"), "Colonia"),
             (re.compile(r"\bparfum\b"), "Parfum")]
_PALABRAS_CONC = re.compile(r"\b(eau de parfum|eau de toilette|eau de cologne|edp|edt|edc|parfum|extrait|intense|cologne|colonia)\b")
_SENAL_CONTRADICCION = ("error", "ignor", "incorrect", "contradic", "no coincide", "inconsisten", "no corresponde",
                        "no debe", "no deben", "erron", "falso")


def conc_canonica(v) -> str | None:
    """'Eau de Parfum' -> 'EDP'. None si está vacía o no se reconoce."""
    n = norm(v)
    if not n:
        return None
    return _ALIAS.get(n)


def concs_en_texto(texto) -> set[str]:
    """Concentraciones que se mencionan explícitamente en un texto (título de fuente, descripción…)."""
    n = norm(texto)
    out = set()
    for rx, c in _PATRONES:
        if rx.search(n):
            out.add(c)
            n = rx.sub(" ", n)               # «eau de parfum intense» no cuenta también como «eau de parfum»
    return out


def identidad_de_clave(k: str) -> dict:
    marca, perfume, conc = ((k or "").split(" | ") + ["", "", ""])[:3]
    return {"marca": marca, "nombre": perfume, "concentracion": conc or None}


def _nombre_base(n) -> str:
    return " ".join(_PALABRAS_CONC.sub(" ", norm(n)).split())


def _fuente_corresponde(f: dict, esperada: str | None) -> bool:
    """Una fuente cuyo título/URL declara OTRA concentración no respalda datos de esta variante."""
    if not esperada:
        return False
    vistas = concs_en_texto(f"{f.get('titulo', '')} {f.get('url', '')}")
    return not vistas or esperada in vistas


def identidad_ok(datos: dict, clave: str, confirmacion: dict | None = None) -> dict:
    """¿La IA confirmó EXACTAMENTE la variante `clave`?

    Distingue lo que FALTA (la IA omitió la concentración o no pudo confirmar: se puede resolver con una confirmación manual
    del usuario) de lo que CONTRADICE (otra concentración, nombre, casa o edición: siempre bloquea).
    Devuelve {'ok', 'motivos', 'estado', 'faltantes', 'contradicciones', 'resoluble', 'modo'}.
    estado: confirmada (por la IA) | manual (por ti) | pendiente (faltan datos, resoluble) | contradictoria | no_resoluble.
    `confirmacion` = registro de una confirmación manual vigente: solo resuelve lo faltante, nunca una contradicción.
    """
    esp = identidad_de_clave(clave)
    ident = datos.get("identidad") or {}
    contra, faltan, motivos_no_res = [], [], []
    conc_esp = conc_canonica(esp["concentracion"])
    if not conc_esp:
        motivos_no_res.append("La variante no tiene una concentración reconocida: no se puede confirmar que los datos sean de ella.")
    conc_ia = conc_canonica(ident.get("concentracion"))
    if not norm(ident.get("concentracion")):
        faltan.append("La IA no indicó la concentración del perfume investigado.")
    elif not conc_ia:
        faltan.append(f"La concentración «{ident['concentracion']}» que indicó la IA no se reconoce.")
    elif conc_esp and conc_ia != conc_esp:
        contra.append(f"Concentración distinta: la variante es {conc_esp} y la IA investigó {conc_ia}.")
    if not ident.get("confirmada"):
        faltan.append("La IA no pudo confirmar la identidad exacta (concentración o edición)."
                      + (f" {ident['nota']}" if ident.get("nota") else ""))
    if ident.get("nombre") and _nombre_base(esp["nombre"]) not in {
            _nombre_base(ident["nombre"]), _nombre_base(f"{ident['nombre']} {ident.get('edicion') or ''}")}:
        contra.append(f"Nombre distinto: «{esp['nombre']}» frente a «{ident['nombre']}».")
    if ident.get("marca") and norm(ident["marca"]) != norm(esp["marca"]):
        contra.append(f"Casa distinta: «{esp['marca']}» frente a «{ident['marca']}».")
    ed = ident.get("edicion")
    if ed and norm(ed) not in norm(esp["nombre"]) and norm(ed) not in ("original", "estandar", "clasica", "clasico", "regular"):
        contra.append(f"Edición no coincide con la variante: «{ed}».")
    motivos = motivos_no_res + contra + faltan
    if motivos_no_res or contra:
        estado = "no_resoluble" if motivos_no_res and not contra else "contradictoria"
    elif not faltan:
        estado = "confirmada"
    elif confirmacion:
        estado = "manual"
    else:
        estado = "pendiente"
    ok = estado in ("confirmada", "manual")
    return {"ok": ok, "motivos": [] if ok else motivos, "estado": estado, "faltantes": faltan if estado in ("pendiente", "manual") else [],
            "contradicciones": contra + motivos_no_res, "resoluble": estado == "pendiente",
            "modo": {"confirmada": "fuentes", "manual": "manual"}.get(estado)}


def evidencia_identidad(fuentes: list[dict], clave: str) -> list[dict]:
    """Evidencia de las fuentes consultadas sobre la concentración: SOLO orientativa (un título no prueba la identidad).
    [{'titulo','url','concentraciones':[...],'coincide': True|False|None}] — None = el título no menciona concentración."""
    esp = conc_canonica(identidad_de_clave(clave)["concentracion"])
    out = []
    for f in fuentes or []:
        if not f.get("url"):
            continue
        vistas = concs_en_texto(f"{f.get('titulo', '')} {f.get('url', '')}")
        out.append({"titulo": f.get("titulo") or f["url"], "url": f["url"], "concentraciones": sorted(vistas),
                    "coincide": None if not vistas else (esp in vistas if esp else None)})
    return out


def _campos_con_contradiccion(datos: dict) -> dict[str, str]:
    """Campo -> motivo. Usa lo que declara la IA y comprobaciones locales sobre la descripción."""
    out = {}
    for x in datos.get("contradicciones") or []:
        if isinstance(x, dict) and x.get("campo"):
            out[x["campo"]] = x.get("detalle") or "La IA marcó este campo como contradictorio."
    for adv in datos.get("advertencias") or []:
        n = norm(adv)
        if "descripci" in n and any(s in n for s in _SENAL_CONTRADICCION):
            out.setdefault("descripcion", f"Una advertencia de la IA señala un error en la descripción: «{adv}»")
    campos = datos.get("campos") or {}
    desc = campos.get("descripcion") or {}
    notas = {norm(n) for c in ("notas_salida", "notas_corazon", "notas_fondo") for n in (campos.get(c) or {}).get("valor") or []}
    if notas:
        for m in desc.get("notas_mencionadas") or []:
            nm = norm(m)
            if nm and not any(nm in n or n in nm for n in notas):
                out.setdefault("descripcion", f"La descripción menciona «{m}», que no figura en las notas propuestas.")
    return out


def evaluar(datos: dict, fuentes: list[dict], clave: str, confirmacion: dict | None = None) -> dict:
    """Evalúa un resultado de `ia.investigar` frente a la variante `clave`.

    Devuelve {'identidad': {'ok', 'motivos', 'estado', ...}, 'campos': {campo: {'estado', 'respaldo', 'motivos', 'guardable'}}, 'guardable': bool}
    estado: verificado | reportado | interpretacion | contradictorio | sin_respaldo
    """
    ident = identidad_ok(datos, clave, confirmacion)
    esp = conc_canonica(identidad_de_clave(clave)["concentracion"])
    validas = {f["url"]: f for f in fuentes or [] if f.get("url")}
    contra = _campos_con_contradiccion(datos)
    out = {}
    for c, e in (datos.get("campos") or {}).items():
        val = e.get("valor")
        if not val:
            continue
        motivos, respaldo = [], []
        for u in e.get("respaldo") or []:
            f = validas.get(u)
            if not f:
                continue
            if _fuente_corresponde(f, esp):
                respaldo.append(f)
            else:
                motivos.append(f"La fuente «{f.get('titulo') or u}» corresponde a otra concentración.")
        texto = " ".join(val) if isinstance(val, list) else str(val)
        otras = concs_en_texto(texto) - {esp} if esp else set()
        if c in ("descripcion", "familia") and otras:
            contra.setdefault(c, f"El texto menciona otra concentración ({', '.join(sorted(otras))}).")
        tipo = e.get("tipo", "interpretacion")
        if c in contra:
            estado = "contradictorio"
            motivos.append(contra[c])
        elif tipo == "verificado":
            estado = "verificado" if respaldo else "sin_respaldo"
            if not respaldo and not motivos:
                motivos.append("Ninguna fuente consultada respalda este dato para esta variante: no se considera verificado.")
        else:
            estado = tipo
        out[c] = {"estado": estado, "respaldo": respaldo, "motivos": motivos,
                  "guardable": ident["ok"] and estado != "contradictorio"}
    return {"identidad": ident, "campos": out, "guardable": ident["ok"] and any(v["guardable"] for v in out.values())}
