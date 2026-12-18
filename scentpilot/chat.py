"""Asistente de investigación conversacional por perfume (Incremento 5).

- Cada mensaje es una solicitud EXPLÍCITA, con los mismos límites, validación, candado y registro de costo que el resto
  de `ia.py`. En FULL_MOCK no se contacta nada y nada simulado se guarda.
- La identidad de la variante (casa + perfume + concentración) sale de su clave, nunca de la conversación. La IA solo
  puede SUGERIR identidades alternativas; cambiarla o tocar registros personales solo se hace desde «Corregir identidad».
- Lo que escribe el usuario (incluidas URL) es una pista, no un hecho verificado: algo solo cuenta como fuente si la
  búsqueda lo consultó (aparece en las fuentes de la respuesta).
- El historial se guarda localmente en data/user/chats.json; el contexto que viaja a la IA tiene tamaño acotado.
"""
from __future__ import annotations

import ipaddress
import json
import re
import uuid
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse

from . import ia, personal, usuario, verificacion

ARCHIVO = "chats.json"
MAX_TEXTO = 2000                    # caracteres por mensaje del usuario
MAX_GUARDADOS = 80                  # mensajes conservados por perfume
MAX_RECIENTES = 8                   # mensajes que viajan como contexto
MAX_CHARS_MSG = 1200                # recorte de cada mensaje de contexto
PRESUPUESTO_CONTEXTO = 9000         # caracteres del historial enviados como máximo
_URL = re.compile(r"https?://[^\s<>\"')\]]+", re.I)


def _dir(base: Path | None) -> Path:
    return base or usuario.USER


def cargar(clave: str, base: Path | None = None) -> list[dict]:
    return list(usuario._read(_dir(base) / ARCHIVO, {}).get(clave, []))


def _guardar(clave: str, msgs: list[dict], base: Path | None) -> None:
    todo = usuario._read(_dir(base) / ARCHIVO, {})
    todo[clave] = msgs[-MAX_GUARDADOS:]
    personal.escribir_json(_dir(base) / ARCHIVO, todo)


def reiniciar(clave: str, confirmar: bool, base: Path | None = None) -> int:
    """Borra SOLO la conversación de esta variante (no investigaciones, metadatos ni datos personales)."""
    if not confirmar:
        raise ia.ErrorIA("confirmacion", "Falta la confirmación para reiniciar la conversación.")
    todo = usuario._read(_dir(base) / ARCHIVO, {})
    n = len(todo.pop(clave, []))
    personal.escribir_json(_dir(base) / ARCHIVO, todo)
    return n


def urls_publicas(texto: str, maximo: int = 3) -> list[str]:
    """URL http(s) públicas citadas por el usuario (sin credenciales ni hosts locales/privados)."""
    out = []
    for u in _URL.findall(texto or ""):
        u = u.rstrip(".,;:")
        p = urlparse(u)
        h = (p.hostname or "").lower()
        if not h or p.username or p.password or h == "localhost" or h.endswith((".local", ".internal", ".localhost")) or "." not in h:
            continue
        try:
            ip = ipaddress.ip_address(h)
            if not ip.is_global:
                continue
        except ValueError:
            pass
        if u not in out:
            out.append(u[:300])
    return out[:maximo]


def contexto_investigacion(clave: str, base: Path | None = None) -> dict:
    """Identidad exacta + última investigación guardada (con su verificación calculada en Python) + fuentes disponibles."""
    ident = verificacion.identidad_de_clave(clave)
    out = {"variante": {"nombre": ident["nombre"], "marca": ident["marca"], "concentracion": ident["concentracion"]},
           "investigacion_previa": None, "fuentes_disponibles": []}
    c = ia.cache_investigacion(clave, base)
    if c:
        ev = verificacion.evaluar(c.datos, c.fuentes, clave)
        out["investigacion_previa"] = {
            "fecha": c.fecha, "identidad_confirmada": ev["identidad"]["ok"], "motivos_identidad": ev["identidad"]["motivos"][:3],
            "campos": {k: {"valor": c.datos["campos"][k]["valor"], "estado": v["estado"]} for k, v in ev["campos"].items()}}
        out["fuentes_disponibles"] = [{"titulo": f.get("titulo"), "url": f["url"], "consultado": f.get("consultado")}
                                      for f in c.fuentes[:8]]
    return out


def _recientes(msgs: list[dict]) -> tuple[list[dict], int]:
    """Últimos mensajes que caben en el presupuesto de contexto (los más viejos se omiten)."""
    ult = [m for m in msgs if m["rol"] in ("usuario", "asistente")]
    sel, total = [], 0
    for m in reversed(ult[-MAX_RECIENTES:]):
        t = m["texto"][:MAX_CHARS_MSG]
        if total + len(t) > PRESUPUESTO_CONTEXTO:
            break
        sel.append({"rol": m["rol"], "texto": t})
        total += len(t)
    sel.reverse()
    return sel, len(ult) - len(sel)


def contexto_conversacion(msgs: list[dict]) -> dict:
    rec, omitidos = _recientes(msgs)
    return {"mensajes_omitidos": omitidos, "mensajes": rec}


def _validar_chat(d: dict, _f: bool) -> dict:
    r = ia._txt(d.get("respuesta"), 3000)
    if not r:
        raise ValueError("falta la respuesta")
    cand = []
    for x in (d.get("identidades_candidatas") or [])[:4]:
        if isinstance(x, dict):
            cand.append({"nombre": ia._txt(x.get("nombre"), 120), "marca": ia._txt(x.get("marca"), 120),
                         "concentracion": ia._txt(x.get("concentracion"), 60), "edicion": ia._txt(x.get("edicion"), 80),
                         "motivo": ia._txt(x.get("motivo"), 300)})
    return {"respuesta": r, "identidades_candidatas": cand, "advertencias": ia._lista(d.get("advertencias"), 5, 300)}


SISTEMA_CHAT = (
    ia.SISTEMA + " Eres el asistente de investigación de UN perfume. Su identidad exacta (casa, perfume, concentración) es "
    "la de 'variante'; no la cambies ni la asumas distinta. Reglas: (1) lo que afirma o enlaza el usuario es una PISTA a "
    "comprobar, no un hecho: contrástala con fuentes y di claramente si la confirmas, la contradices o no puedes "
    "verificarla; puedes discrepar del usuario y de la investigación previa. (2) Distingue hechos respaldados por fuentes "
    "consultadas de opiniones e inferencias. (3) Si la conversación apunta a otro nombre comercial, lanzamiento reciente, "
    "reformulación o concentración, lista cada caso en 'identidades_candidatas' SIN darlo por la variante actual. (4) No "
    "propongas cambiar registros personales. (5) Sé breve y legible: Markdown simple (párrafos cortos, viñetas, **negritas**), "
    "sin imágenes ni HTML. (6) Nunca busques ni reportes precios, tiendas ni ofertas. Formato: {\"respuesta\":str,\"identidades_candidatas\":"
    "[{\"nombre\":str,\"marca\":str,\"concentracion\":str|null,\"edicion\":str|null,\"motivo\":str}],\"advertencias\":[str]}")


def enviar(clave: str, texto: str, busqueda: bool = False, base: Path | None = None, llamar=None) -> dict:
    """Un mensaje del usuario = una solicitud. Devuelve {'usuario': msg, 'asistente': msg, 'guardado': bool}.
    Si la solicitud falla (límites, red, validación) no se guarda nada y se lanza `ia.ErrorIA`."""
    texto = (texto or "").strip()
    if not texto:
        raise ia.ErrorIA("vacio", "Escribe un mensaje.")
    if len(texto) > MAX_TEXTO:
        raise ia.ErrorIA("entrada_grande", f"El mensaje es demasiado largo (máximo {MAX_TEXTO} caracteres).")
    msgs = cargar(clave, base)
    urls = urls_publicas(texto)
    carga = {**contexto_investigacion(clave, base), "conversacion": contexto_conversacion(msgs),
             "mensaje_usuario": texto, "urls_del_usuario_pistas": urls}
    cfg = ia.cargar_config(base)
    res = ia.solicitar("chat", f"chat:{clave}", ia.huella(clave, uuid.uuid4().hex), SISTEMA_CHAT,
                       json.dumps(carga, ensure_ascii=False), _validar_chat,
                       lambda: {"respuesta": "Modo simulado: la IA no se consultó. Activa la IA real para investigar con el asistente.",
                                "identidades_candidatas": [], "advertencias": []},
                       busqueda=busqueda, forzar=True, base=base, llamar=llamar, guardar=False,
                       max_salida=cfg.max_salida_tokens)
    ahora = datetime.now().isoformat(timespec="seconds")
    mu = {"id": uuid.uuid4().hex[:10], "rol": "usuario", "texto": texto, "fecha": ahora, "urls": urls}
    ma = {"id": uuid.uuid4().hex[:10], "rol": "asistente", "texto": res.datos["respuesta"], "fecha": res.fecha or ahora,
          "origen": res.origen, "modelo": res.modelo, "web": bool(busqueda), "fuentes": res.fuentes,
          "costo_usd": res.costo_usd, "candidatas": res.datos["identidades_candidatas"], "advertencias": res.datos["advertencias"]}
    guardado = res.origen != "simulado"             # lo simulado nunca se guarda
    if guardado:
        _guardar(clave, msgs + [mu, ma], base)
    return {"usuario": mu, "asistente": ma, "guardado": guardado}


def _huella_conversacion(clave: str, msgs: list[dict], busqueda: bool) -> str:
    return ia.huella(clave, [m["id"] for m in msgs if m["rol"] != "propuesta"], bool(busqueda))


def ultima_propuesta(clave: str, base: Path | None = None) -> dict | None:
    return next((m for m in reversed(cargar(clave, base)) if m["rol"] == "propuesta"), None)


def a_resultado(m: dict, origen: str = "cache") -> ia.Resultado:
    return ia.Resultado(m["datos"], origen, m["fecha"], m.get("modelo"), m.get("fuentes", []), True, m.get("costo_usd"))


def proponer(clave: str, busqueda: bool = False, base: Path | None = None, llamar=None) -> ia.Resultado:
    """Propuesta de metadatos estructurada a partir de la conversación (formato y validación de `ia.investigar`).
    Si la conversación no cambió desde la última propuesta, se reutiliza sin consultar la API (origen 'cache')."""
    msgs = cargar(clave, base)
    if not any(m["rol"] == "usuario" for m in msgs) and ia.cargar_config(base).real:
        raise ia.ErrorIA("vacio", "Conversa primero con el asistente: la propuesta se basa en la conversación.")
    h = _huella_conversacion(clave, msgs, busqueda)
    previa = ultima_propuesta(clave, base)
    if previa and previa["huella"] == h:
        return a_resultado(previa)
    ident = verificacion.identidad_de_clave(clave)
    res = ia.investigar(clave, ident["nombre"], ident["marca"], ident["concentracion"], busqueda, base=base, llamar=llamar,
                        contexto={**contexto_investigacion(clave, base), **contexto_conversacion(msgs)})
    if res.origen != "simulado":
        _guardar(clave, msgs + [{"id": uuid.uuid4().hex[:10], "rol": "propuesta", "texto": "Propuesta de metadatos", "fecha": res.fecha,
                                 "huella": h, "datos": res.datos, "fuentes": res.fuentes, "modelo": res.modelo,
                                 "costo_usd": res.costo_usd, "web": bool(busqueda)}], base)
    return res
