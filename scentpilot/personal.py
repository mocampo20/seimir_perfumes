"""Estado personal del usuario (data/user/personal.json): colección, lista de deseos, favoritos,
valoraciones y compras.

- Todo es dato REAL capturado por el usuario; nunca se infiere del Excel ni de la demo.
- Cada operación lee el archivo, cambia el estado completo y lo guarda con reemplazo atómico,
  así colección, deseos y compras siempre cambian juntos.
- Los gastos salen SOLO de `compras`; las botellas nunca generan gasto por sí mismas.
- Todas las funciones aceptan `base` para poder probarse en carpetas temporales.
"""
from __future__ import annotations

import json
import math
import os
import shutil
import tempfile
import time
import uuid
from datetime import date
from pathlib import Path

from .usuario import USER

ARCHIVO = "personal.json"
TIPOS = ["Compra", "Ya lo tenía", "Regalo"]
TIPOS_SIN_COSTO = TIPOS[1:]          # no generan gasto
PRIORIDADES = ["Alta", "Media", "Baja"]
_VACIO = {"version": 1, "coleccion": [], "deseos": [], "favoritos": [], "valoraciones": {}, "compras": [],
          "importacion_inicial": None}


def _nuevo() -> dict:
    return json.loads(json.dumps(_VACIO))


def cargar(base: Path | None = None) -> dict:
    f = (base or USER) / ARCHIVO
    try:
        d = json.loads(f.read_text(encoding="utf-8"))
        if not isinstance(d, dict):
            raise ValueError
    except FileNotFoundError:
        return _nuevo()
    except (OSError, ValueError):
        if f.exists():                              # archivo dañado: se respalda, nunca se pisa en silencio
            shutil.copy2(f, f.with_name(f"{ARCHIVO}.dañado-{uuid.uuid4().hex[:6]}"))
        return _nuevo()
    for k, v in _nuevo().items():
        d.setdefault(k, v)
    return d


def escribir_json(destino: Path, obj) -> None:
    """Escritura atómica: archivo temporal en la misma carpeta y os.replace."""
    destino.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=destino.parent, prefix=".personal-", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(obj, fh, ensure_ascii=False, indent=1)
        for intento in range(8):                   # Windows: antivirus/indexador pueden retener el archivo un instante
            try:
                os.replace(tmp, destino)
                break
            except PermissionError:
                if intento == 7:
                    raise
                time.sleep(0.05 * (intento + 1))
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


def guardar(d: dict, base: Path | None = None) -> None:
    escribir_json((base or USER) / ARCHIVO, d)       # la carpeta se resuelve al llamar (permite carpetas temporales)


def _id() -> str:
    return uuid.uuid4().hex[:12]


def _fecha(f) -> str | None:
    return f.isoformat() if isinstance(f, date) else (f or None)


def _ml(ml) -> int | None:
    return int(ml) if ml and int(ml) > 0 else None


# ------------------------------------------------------------------ consultas
def botellas(d: dict, k: str | None = None) -> list[dict]:
    return [b for b in d["coleccion"] if k is None or b["clave"] == k]


def estado(d: dict, k: str) -> dict:
    v = d["valoraciones"].get(k, {})
    return {"botellas": len(botellas(d, k)), "deseo": any(x["clave"] == k for x in d["deseos"]),
            "favorito": k in d["favoritos"], "estrellas": v.get("estrellas"), "comentario": v.get("comentario", "")}


def deseo(d: dict, k: str) -> dict | None:
    return next((x for x in d["deseos"] if x["clave"] == k), None)


def total_compras(d: dict) -> float:
    return round(sum(c["total"] for c in d["compras"]), 2)


def compras_ordenadas(d: dict) -> list[dict]:
    return sorted(d["compras"], key=lambda c: (c["fecha"], c["creada"]), reverse=True)


def resumen(d: dict) -> dict:
    return {"unicos": len({b["clave"] for b in d["coleccion"]}), "botellas": len(d["coleccion"]),
            "favoritos": len(d["favoritos"]), "deseos": len(d["deseos"]),
            "compras": len(d["compras"]), "total": total_compras(d)}


# ------------------------------------------------------------------ botellas (sin gasto)
def agregar_botella(k: str, tipo: str = "Ya lo tenía", ml=None, fecha=None, notas: str = "",
                    token: str | None = None, base: Path | None = None) -> bool:
    """«Lo tengo» / regalo / ya lo tenía. NO crea gasto. `token` evita duplicados por reruns."""
    if tipo not in TIPOS_SIN_COSTO:
        tipo = "Ya lo tenía"
    d = cargar(base)
    bid = token or _id()
    if any(b["id"] == bid for b in d["coleccion"]):
        return False
    d["coleccion"].append({"id": bid, "clave": k, "tipo": tipo, "ml": _ml(ml), "fecha": _fecha(fecha),
                           "notas": (notas or "").strip(), "compra_id": None})
    guardar(d, base)
    return True


def editar_botella(bid: str, ml=None, fecha=None, notas: str = "", tipo: str | None = None, base: Path | None = None) -> bool:
    d = cargar(base)
    b = next((x for x in d["coleccion"] if x["id"] == bid), None)
    if not b:
        return False
    b.update(ml=_ml(ml), fecha=_fecha(fecha), notas=(notas or "").strip())
    if tipo in TIPOS_SIN_COSTO and not b["compra_id"]:
        b["tipo"] = tipo
    guardar(d, base)
    return True


def quitar_botella(bid: str, base: Path | None = None) -> bool:
    """Quita la botella; la compra asociada (el gasto histórico) se conserva y NO se cancela.

    La compra anota cuántas de sus botellas se quitaron (`quitadas`) para que corregirla después no vuelva a crear ni a borrar botellas
    por error. Deseos, favoritos, valoraciones y catálogo no se tocan.
    """
    d = cargar(base)
    b = next((x for x in d["coleccion"] if x["id"] == bid), None)
    if not b:
        return False
    d["coleccion"] = [x for x in d["coleccion"] if x["id"] != bid]
    if b["compra_id"] and (c := next((x for x in d["compras"] if x["id"] == b["compra_id"]), None)):
        c["quitadas"] = c.get("quitadas", 0) + 1
    guardar(d, base)
    return True


# ------------------------------------------------------------------ deseos, favoritos, valoración
def _precio(x) -> float | None:
    """Precio objetivo válido (> 0 y finito) o None = sin definir."""
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return round(v, 2) if math.isfinite(v) and v > 0 else None


def agregar_deseo(k: str, prioridad: str = "Media", precio_objetivo=None, notas: str = "", base: Path | None = None) -> bool:
    d = cargar(base)
    if deseo(d, k):
        return False
    d["deseos"].append({"clave": k, "prioridad": prioridad if prioridad in PRIORIDADES else "Media",
                        "precio_objetivo": _precio(precio_objetivo),
                        "notas": (notas or "").strip(), "agregado": date.today().isoformat()})
    guardar(d, base)
    return True


def editar_deseo(k: str, prioridad: str, precio_objetivo=None, notas: str = "", base: Path | None = None) -> bool:
    d = cargar(base)
    x = deseo(d, k)
    if not x:
        return False
    x.update(prioridad=prioridad if prioridad in PRIORIDADES else "Media",
             precio_objetivo=_precio(precio_objetivo), notas=(notas or "").strip())
    guardar(d, base)
    return True


def quitar_deseo(k: str, base: Path | None = None) -> bool:
    d = cargar(base)
    n = len(d["deseos"])
    d["deseos"] = [x for x in d["deseos"] if x["clave"] != k]
    if len(d["deseos"]) == n:
        return False
    guardar(d, base)
    return True


def toggle_favorito(k: str, base: Path | None = None) -> bool:
    """Alterna favorito (independiente de la posesión). Devuelve el nuevo valor."""
    d = cargar(base)
    if k in d["favoritos"]:
        d["favoritos"].remove(k)
    else:
        d["favoritos"].append(k)
    guardar(d, base)
    return k in d["favoritos"]


def valorar(k: str, estrellas: int | None, comentario: str = "", base: Path | None = None) -> None:
    """Valoración 1-5 y comentario opcionales, independientes de la posesión. Vacío = se borra."""
    d = cargar(base)
    e = int(estrellas) if estrellas and 1 <= int(estrellas) <= 5 else None
    c = (comentario or "").strip()
    if e or c:
        d["valoraciones"][k] = {"estrellas": e, "comentario": c}
    else:
        d["valoraciones"].pop(k, None)
    guardar(d, base)


# ------------------------------------------------------------------ compras
def _validar_compra(tienda, ml, cantidad, total, fecha) -> str | None:
    if not (tienda or "").strip():
        return "Indica la tienda."
    if not _ml(ml):
        return "Indica el tamaño de la botella en ml."
    if not cantidad or int(cantidad) < 1:
        return "La cantidad debe ser al menos 1."
    if total is None or not math.isfinite(float(total)) or float(total) < 0:
        return "Indica el total pagado en MXN (un número de 0 en adelante)."
    if isinstance(fecha, date) and fecha > date.today():
        return "La fecha de compra no puede ser futura."
    if not isinstance(fecha, date):
        return "Indica la fecha de compra."
    return None


def validar_compra(tienda, ml, cantidad, total, fecha) -> str | None:
    """Mensaje de error de una compra con datos inválidos (o None). Permite validar antes de crear cualquier registro asociado."""
    return _validar_compra(tienda, ml, cantidad, total, fecha)


def registrar_compra(k: str, fecha: date, tienda: str, ml, cantidad: int, total: float, notas: str = "",
                     token: str | None = None, base: Path | None = None, distribuidor_id: str | None = None) -> tuple[bool, str]:
    """Crea botellas + UNA transacción de compra y retira el deseo cumplido, todo en un solo guardado.

    `token` (único por formulario) evita duplicados cuando Streamlit repite el envío.
    """
    if err := _validar_compra(tienda, ml, cantidad, total, fecha):
        return False, err
    d = cargar(base)
    cid = token or _id()
    if any(c["id"] == cid for c in d["compras"]):
        return False, "Esta compra ya estaba registrada."
    d["compras"].append({"id": cid, "clave": k, "fecha": _fecha(fecha), "tienda": tienda.strip(), "ml": _ml(ml),
                         "cantidad": int(cantidad), "total": round(float(total), 2), "notas": (notas or "").strip(),
                         "creada": date.today().isoformat() + uuid.uuid4().hex[:6], **({"distribuidor_id": distribuidor_id} if distribuidor_id else {})})
    for _ in range(int(cantidad)):
        d["coleccion"].append({"id": _id(), "clave": k, "tipo": "Compra", "ml": _ml(ml), "fecha": _fecha(fecha),
                               "notas": "", "compra_id": cid})
    d["deseos"] = [x for x in d["deseos"] if x["clave"] != k]
    guardar(d, base)
    return True, cid


def registrar_costo(bid: str, fecha: date, tienda: str, ml, total: float, notas: str = "",
                    token: str | None = None, base: Path | None = None, distribuidor_id: str | None = None) -> tuple[bool, str]:
    """Registra el costo de una botella que ya existe y no tiene compra. NO crea otra botella.

    Crea una única transacción vinculada a esa botella; si ya tiene compra, no hace nada (sin gasto doble).
    """
    if err := _validar_compra(tienda, ml, 1, total, fecha):
        return False, err
    d = cargar(base)
    b = next((x for x in d["coleccion"] if x["id"] == bid), None)
    if not b:
        return False, "No se encontró la botella."
    if b["compra_id"]:
        return False, "Esta botella ya tiene una compra registrada."
    cid = token or _id()
    if any(c["id"] == cid for c in d["compras"]):
        return False, "Esta compra ya estaba registrada."
    d["compras"].append({"id": cid, "clave": b["clave"], "fecha": _fecha(fecha), "tienda": tienda.strip(),
                         "ml": _ml(ml), "cantidad": 1, "total": round(float(total), 2), "notas": (notas or "").strip(),
                         "creada": date.today().isoformat() + uuid.uuid4().hex[:6],
                         "solo_costo": True, "tipo_previo": b["tipo"], **({"distribuidor_id": distribuidor_id} if distribuidor_id else {})})
    b.update(compra_id=cid, tipo="Compra", ml=_ml(ml), fecha=_fecha(fecha))
    guardar(d, base)
    return True, cid


def editar_compra(cid: str, fecha: date, tienda: str, ml, cantidad: int, total: float, notas: str = "",
                  base: Path | None = None, distribuidor_id: str | None = None) -> tuple[bool, str]:
    """Corrige una compra y mantiene sincronizadas sus botellas (tamaño, fecha y cantidad)."""
    if err := _validar_compra(tienda, ml, cantidad, total, fecha):
        return False, err
    d = cargar(base)
    c = next((x for x in d["compras"] if x["id"] == cid), None)
    if not c:
        return False, "No se encontró la compra."
    vinc = [b for b in d["coleccion"] if b["compra_id"] == cid]
    if c.get("solo_costo"):
        cantidad = 1                       # una compra de solo costo siempre corresponde a su única botella
    dif = max(int(cantidad) - c.get("quitadas", 0), 0) - len(vinc)      # botellas esperadas (descontando las que quitaste) - las que hay
    for b in vinc:
        b.update(ml=_ml(ml), fecha=_fecha(fecha))
    if dif > 0:
        d["coleccion"] += [{"id": _id(), "clave": c["clave"], "tipo": "Compra", "ml": _ml(ml), "fecha": _fecha(fecha),
                            "notas": "", "compra_id": cid} for _ in range(dif)]
    elif dif < 0:
        quitar = {b["id"] for b in vinc[dif:]}   # las últimas |dif| botellas vinculadas
        d["coleccion"] = [b for b in d["coleccion"] if b["id"] not in quitar]
    tienda_previa = c["tienda"]
    c.update(fecha=_fecha(fecha), tienda=tienda.strip(), ml=_ml(ml), cantidad=int(cantidad),
             total=round(float(total), 2), notas=(notas or "").strip())
    if distribuidor_id:
        c["distribuidor_id"] = distribuidor_id
    elif tienda.strip() != tienda_previa:          # cambió la tienda sin elegir distribuidor: el vínculo anterior ya no aplica
        c.pop("distribuidor_id", None)
    guardar(d, base)
    return True, cid


def eliminar_compra(cid: str, base: Path | None = None) -> bool:
    """Cancela una compra errónea: borra la transacción y las botellas que seguían vinculadas a ella
    (si era solo un costo registrado, la botella se conserva y vuelve a quedar sin costo)."""
    d = cargar(base)
    n = len(d["compras"])
    previa = next((c for c in d["compras"] if c["id"] == cid), None)
    d["compras"] = [c for c in d["compras"] if c["id"] != cid]
    if len(d["compras"]) == n:
        return False
    if previa.get("solo_costo"):           # la botella existía antes: solo se desvincula el costo
        for b in d["coleccion"]:
            if b["compra_id"] == cid:
                b.update(compra_id=None, tipo=previa.get("tipo_previo", "Ya lo tenía"))
    else:
        d["coleccion"] = [b for b in d["coleccion"] if b["compra_id"] != cid]
    guardar(d, base)
    return True


# ------------------------------------------------------------------ importación inicial (única)
def pendientes_importacion(d: dict, claves) -> list[str]:
    """Claves del catálogo importado que se agregarían: sin deseo existente y sin botella propia."""
    tengo = {b["clave"] for b in d["coleccion"]}
    quiero = {x["clave"] for x in d["deseos"]}
    return [k for k in dict.fromkeys(claves) if k not in tengo and k not in quiero]


def importar_deseos_iniciales(claves, base: Path | None = None) -> tuple[bool, int]:
    """Agrega una sola vez las variantes del Excel como deseos (prioridad Media, sin precio objetivo).

    No crea compras, favoritos ni botellas. Si ya se importó, no hace nada.
    """
    d = cargar(base)
    if d.get("importacion_inicial"):
        return False, 0
    nuevos = pendientes_importacion(d, claves)
    hoy = date.today().isoformat()
    d["deseos"] += [{"clave": k, "prioridad": "Media", "precio_objetivo": None, "notas": "", "agregado": hoy}
                    for k in nuevos]
    d["importacion_inicial"] = {"fecha": hoy, "agregados": len(nuevos)}
    guardar(d, base)
    return True, len(nuevos)
