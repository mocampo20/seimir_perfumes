"""Reinicio ÚNICO de las botellas creadas por la importación masiva anterior (no es una función de la app).

Uso (desde la raíz del proyecto):
  .venv\\Scripts\\python scripts\\reinicio_importacion.py                 -> SOLO informe (no escribe nada)
  .venv\\Scripts\\python scripts\\reinicio_importacion.py --ejecutar N    -> respalda, verifica y quita las N botellas elegibles

Reglas: solo se quitan botellas con la huella exacta de la importación (id «imp-…» reproducible desde importaciones.json), tipo
«Ya lo tenía», sin compra, sin tamaño ni fecha y con la nota original. Todo lo demás se conserva y se reporta. No toca el catálogo,
deseos, favoritos, valoraciones, compras, presupuestos, distribuidores, IA ni precios. Si no puede identificar con certeza, se detiene.
Tras usarlo puede borrarse este archivo.
"""
from __future__ import annotations

import hashlib
import json
import shutil
import sys
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))

from scentpilot import personal, usuario  # noqa: E402

NOTA = "Importada de mi lista"


class ErrorReinicio(Exception):
    pass


def _token(clave: str, entrada: str, n: int) -> str:
    return "imp-" + hashlib.sha1(f"{clave}|{entrada}|{n}".encode()).hexdigest()[:8]     # misma fórmula que importacion._token


def analizar(base: Path) -> dict:
    """Clasifica cada botella: elegible (se quitaría) o conservada (con el motivo). No escribe nada."""
    f = base / "importaciones.json"
    if not f.exists():
        raise ErrorReinicio("No existe importaciones.json: no hay forma fiable de identificar lo importado.")
    reg = json.loads(f.read_text(encoding="utf-8"))
    esperados = {_token(x["clave"], x["entrada"], j): x for r in reg for x in r["filas"] for j in range(int(x["botellas"]))}
    d = personal.cargar(base)
    elegibles, conservadas = [], []
    for b in d["coleccion"]:
        x = esperados.get(b["id"])
        if x is None:
            conservadas.append({**b, "motivo": "registrada por ti (no proviene de la importación)"})
        elif b["compra_id"] or b["tipo"] != "Ya lo tenía":
            conservadas.append({**b, "motivo": "tiene compra o tipo distinto: información dependiente"})
        elif b["ml"] or b["fecha"] or (b["notas"] or "") != NOTA:
            conservadas.append({**b, "motivo": "fue editada después de importar (tamaño, fecha o nota)"})
        else:
            elegibles.append({**b, "entrada": x["entrada"]})
    faltan = [t for t in esperados if t not in {b["id"] for b in d["coleccion"]}]
    return {"elegibles": elegibles, "conservadas": conservadas, "ya_ausentes": len(faltan), "registradas": len(esperados),
            "total": len(d["coleccion"]), "deseos": len(d["deseos"]), "compras": len(d["compras"])}


def respaldar(base: Path) -> Path:
    """Copia TODOS los JSON y la carpeta importacion/ y verifica que cada copia sea idéntica y legible."""
    destino = base / "respaldos" / f"reinicio-importacion-{datetime.now().strftime('%Y%m%d-%H%M%S-%f')}"
    destino.mkdir(parents=True, exist_ok=False)
    origen = [p for p in base.glob("*.json")]
    for p in origen:
        shutil.copy2(p, destino / p.name)
    if (base / "importacion").is_dir():
        shutil.copytree(base / "importacion", destino / "importacion")
    for p in origen:
        c = destino / p.name
        if hashlib.sha256(p.read_bytes()).digest() != hashlib.sha256(c.read_bytes()).digest():
            raise ErrorReinicio(f"El respaldo de {p.name} no coincide con el original: se cancela.")
        json.loads(c.read_text(encoding="utf-8"))                              # legible
    if not (destino / "personal.json").exists():
        raise ErrorReinicio("El respaldo no contiene personal.json: se cancela.")
    return destino


def ejecutar(base: Path, confirmadas: int) -> dict:
    """Quita las botellas elegibles solo si `confirmadas` coincide EXACTAMENTE con el informe actual."""
    a = analizar(base)
    n = len(a["elegibles"])
    if n == 0:
        return {"quitadas": 0, "respaldo": None, "mensaje": "No hay botellas elegibles (¿ya se reinició?)."}
    if confirmadas != n:
        raise ErrorReinicio(f"La confirmación ({confirmadas}) no coincide con las botellas elegibles ({n}): revisa el informe.")
    respaldo = respaldar(base)
    ids = {b["id"] for b in a["elegibles"]}
    d = personal.cargar(base)
    antes = len(d["coleccion"])
    d["coleccion"] = [b for b in d["coleccion"] if b["id"] not in ids]
    if antes - len(d["coleccion"]) != n:
        raise ErrorReinicio("El número de botellas a quitar cambió durante la operación: nada se escribió.")
    personal.guardar(d, base)
    return {"quitadas": n, "respaldo": respaldo, "conservadas": len(d["coleccion"])}


def informe(a: dict) -> str:
    L = [f"Botellas en la colección: {a['total']}", f"Registradas por la importación anterior: {a['registradas']} (ya ausentes: {a['ya_ausentes']})",
         f"ELEGIBLES para quitar: {len(a['elegibles'])}", f"SE CONSERVAN: {len(a['conservadas'])}"]
    L += [f"   · {b['clave']} [{b['tipo']}] — {b['motivo']}" for b in a["conservadas"]]
    L += ["Elegibles:"] + [f"   · {b['clave']}  ←  «{b['entrada']}»" for b in a["elegibles"]]
    L += [f"Intactos: {a['deseos']} deseo(s), {a['compras']} compra(s), favoritos, valoraciones, catálogo y demás datos."]
    return "\n".join(L)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        a = analizar(usuario.USER)
        print(informe(a))
        if "--ejecutar" in sys.argv:
            r = ejecutar(usuario.USER, int(sys.argv[sys.argv.index("--ejecutar") + 1]))
            print(f"\nListo: {r['quitadas']} botella(s) quitada(s). Respaldo verificado: {r['respaldo']}")
        else:
            print("\n(Solo informe: no se escribió nada. Para ejecutar: --ejecutar <número de elegibles>)")
    except (ErrorReinicio, ValueError, IndexError) as e:
        print(f"DETENIDO: {e}")
        sys.exit(1)
