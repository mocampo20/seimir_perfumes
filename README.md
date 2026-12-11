# ScentPilot AI

App en Streamlit (interfaz en español) para coleccionar, descubrir y comparar precios de perfumes en México
y, más adelante, controlar gastos y recibir recomendaciones con IA.

## Funcionalidad actual (Incremento 1)
- **Inicio:** resumen visual con datos **simulados** (marcados como DEMO) y métricas del catálogo importado.
- **Catálogo de perfumes:** búsqueda, filtro por categoría, orden y edición de categorías provisionales.
- **Comparador de precios:** ofertas por variante; el ahorro solo se calcula entre ofertas con la misma
  concentración y el mismo tamaño en ml.
- Resto de las secciones: páginas «Próximamente».

## Estructura
```
app.py               navegación y tema
views/               páginas (inicio, catálogo, comparador)
scentpilot/          datos, demo simulada, tema visual
scripts/import_excel.py   Excel -> JSON
data/source/         libro de Excel original (no se modifica ni se versiona)
data/mock/           JSON generados: perfumes, offers, stores, sellers
data/user/           ediciones personales de categorías (no se versiona)
tests/               pruebas esenciales
```

## Uso
```powershell
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt

# Regenerar los JSON desde el Excel (sobrescribe data/mock, no data/user)
.venv\Scripts\python scripts\import_excel.py

# Ejecutar la app (lee data/mock, no el Excel)
.venv\Scripts\streamlit run app.py

# Pruebas
.venv\Scripts\python -m pytest -q
```

## Limitaciones de los datos
- Los precios son de **referencia**, importados del Excel; no son en vivo ni garantizan disponibilidad.
- La información de vendedores sale de la hoja «Vendedores autorizados» y no está verificada de forma independiente.
- Las categorías son provisionales (heurística por casa) y editables; las notas olfativas están vacías.
- Las imágenes son marcadores de posición locales; colección, lista de deseos y gastos son demostraciones simuladas.

## Hoja de ruta
1. Foundation & Visual Identity — **completado**
2. Smart Catalog
3. Collection & Wishlist
4. Fragrance Finance
5. Olfactory Intelligence
6. Smart Shopping
7. AI Advisor
8. Live Integrations

Principios: Mock First, Design from Day One, Keep It Simple, AI Second, Live Last.
