"""Excel -> JSON local. Uso: .venv\\Scripts\\python scripts\\import_excel.py [carpeta_salida]"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scentpilot import data

if __name__ == "__main__":
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else data.MOCK
    for nombre, n in data.export_json(out).items():
        print(f"{out / (nombre + '.json')}: {n} registros")
