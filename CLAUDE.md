# ScentPilot AI

App de Streamlit para coleccionar, descubrir, comparar precios y controlar gastos de perfumes en México.
Toda la interfaz de usuario está en **español**. Identidad visual: masculina, elegante, moderna y premium
(azul marino oscuro, violeta y acentos dorado champán).

## Principios de desarrollo
- **Mock First**: datos locales/simulados antes que integraciones reales.
- **Design from Day One**: el diseño premium forma parte de cada incremento.
- **Keep It Simple**: validaciones y pruebas esenciales, sin sobreingeniería.
- **AI Second**: la IA llega después de tener catálogo, colección y finanzas.
- **Live Last**: integraciones en vivo (APIs, fotos reales, precios en tiempo real) al final.

## Hoja de ruta
1. Foundation & Visual Identity.
2. Smart Catalog.
3. Collection & Wishlist.
4. Fragrance Finance.
5. Olfactory Intelligence.
6. Smart Shopping.
7. AI Advisor.
8. Live Integrations.

Funcionalidad futura: recomendaciones personalizadas, fotografías reales, gestión de colección, lista de deseos,
registro de compras, control de gastos, presupuestos, historial de precios, alertas y asistente de IA.

## Reglas de datos
- `data/source/Catalogo_perfumes_Mexico.xlsx` y `assets/design/mockup.png` no se modifican.
- Datos **importados** (Excel) = precios de referencia, no verificados en vivo. Datos **simulados** (`scentpilot/demo.py`)
  siempre se rotulan como demo; nunca se infiere posesión ni gasto real del Excel.
- Una variante = casa + perfume + concentración. Solo se comparan ofertas con concentración y ml conocidos e iguales.
- Notas olfativas: vacías hasta tener fuente. Sin APIs externas, scraping, descargas de imágenes ni claves.

## Comandos
- Ejecutar: `.venv\Scripts\streamlit run app.py`
- Pruebas: `.venv\Scripts\python -m pytest -q`
