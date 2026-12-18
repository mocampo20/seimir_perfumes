# ScentPilot AI v1.0.0 — Arquitectura

## Propósito y alcance
App local de Streamlit (interfaz en español) para coleccionar, descubrir y conocer perfumes y controlar gastos personales en México.
Un solo usuario, sin servidor ni base de datos: todo vive en archivos JSON locales.
**Fuera de alcance (por decisión del product owner):** Smart Shopping, búsqueda comercial de precios, integraciones o APIs de tiendas, scraping,
monitoreo automático de precios, verificación externa de ofertas y alertas de descuentos. Los precios son locales (importados del Excel o
registrados a mano) y siempre se rotulan como referencia. La única red externa permitida es la API de Anthropic, apagada por defecto.

## Diagrama general
```mermaid
flowchart TD
    U[Usuario] --> APP[app.py: navegación + tema]
    APP --> V[views/*.py: páginas Streamlit]
    V --> UI[ui_*.py, theme.py, graficos.py: componentes]
    V --> L[Lógica de negocio en Python]
    UI --> L
    L --> D[(data/mock: catálogo importado, solo lectura)]
    L --> P[(data/user: datos personales, JSON)]
    L --> IA[ia.py: servicio central de IA]
    IA --> H[herramientas.py: 10 herramientas de solo lectura]
    IA -. solo con AI_ENABLED, clic explícito y límites .-> API[API de Anthropic]
    X[Excel original data/source] -. scripts/import_excel.py .-> D
```

## Componentes
| Capa | Módulos | Responsabilidad |
|---|---|---|
| Presentación | `app.py`, `views/*.py`, `scentpilot/ui_*.py`, `theme.py`, `graficos.py`, `formulario.py` | Navegación, tema oscuro premium, formularios, tarjetas y gráficos. Sin reglas de negocio. |
| Catálogo | `data.py`, `state.py`, `usuario.py`, `precios.py` | Carga de `data/mock`, perfumes y metadatos propios, imágenes locales, precios importados + manuales. |
| Datos personales | `personal.py`, `gestion.py`, `importacion.py`, `distribuidores.py`, `finanzas.py` | Colección, deseos, favoritos, valoraciones, compras, presupuestos, importación de texto, directorio de distribuidores y cifras. |
| Identidad y verificación | `verificacion.py`, `identidad.py` | Casa + perfume + concentración como identidad; verificación de fuentes; corrección de identidad con respaldo. |
| Inteligencia | `ia.py`, `adn.py`, `descubrimiento.py`, `comparacion.py`, `chat.py`, `asesor.py`, `herramientas.py` | ADN olfativo, descubrimiento, comparación, chat de investigación y asesor conversacional. |

## Modelos de datos
- **Catálogo** (`data/mock/*.json`, generado del Excel; no se edita): ofertas, tiendas y vendedores. Una **variante** = casa + perfume + concentración; la clave es `Casa | Perfume | Concentración`.
- **Personal** (`data/user/`, ignorado por Git): `personal.json` (botellas, deseos, favoritos, valoraciones, compras), `perfumes_usuario.json`, `metadatos.json` (incluye `clasificacion` = Inspiración e `inspirado_en`),
  `precios_manuales.json`, `distribuidores.json`, `presupuestos.json`, `investigaciones.json`, `procedencia_importacion.json`, `importaciones.json`, `images/`,
  `asesor.json`, `chats.json`, `ia_cache.json`, `ia_uso.json`, `ia_errores.json`, `ia_config.json`, `respaldos/`.
- Colección y deseos son **independientes** (un perfume puede estar en ambos = recompra). Solo una compra explícita genera gasto; costo desconocido ≠ $0.
- Escritura atómica (`personal.escribir_json`); la importación y los respaldos nunca tocan `data/source` ni `data/mock`.

## IA y herramientas de solo lectura
- Un único servicio (`ia.py`): modos `FULL_MOCK` (defecto: sin red, resultados rotulados SIMULADO y nunca guardados), `AI_ENABLED` y `LIVE` (reservado; se comporta como `AI_ENABLED`).
- La clave solo se lee de `ANTHROPIC_API_KEY` en el entorno; nunca se guarda ni se muestra.
- `herramientas.py` expone 10 herramientas validadas (sin escritura, archivos, terminal, red ni navegador). `asesor.py` ejecuta el bucle con tope de 5 solicitudes y 8 herramientas por mensaje.
- Las cifras (conteos, montos, coberturas) se calculan en Python; el modelo solo interpreta.

## Ciclo de una solicitud de IA
1. Solo un clic o envío explícito (nunca al iniciar, navegar o re-ejecutar).
2. Se consulta la **caché** (`ia_cache.json`, huella de los datos); si es válida se reutiliza sin costo.
3. Se verifican: modo real, clave presente, límite diario, gasto mensual estimado, tamaño de entrada (`max_entrada_chars`; lo excedido se rechaza **antes** de llegar al proveedor) y candado anti-duplicados.
4. Se llama al proveedor (tokens de salida y búsquedas web limitados, tiempo de espera, reintentos acotados).
5. La respuesta se valida localmente; una respuesta inválida **sí cuenta** en el uso y deja un diagnóstico saneado en `ia_errores.json`.
6. Se registra el uso (`ia_uso.json`, costo = estimación local con tarifas configurables). Guardar datos investigados exige vista previa y aprobación.

## Seguridad y privacidad
- `.gitignore` excluye `.env*` (salvo `.env.example`), `data/user/`, `data/source/*.xlsx`, bases locales y `.venv`.
- Enlaces del usuario (distribuidores, fuentes): se validan (`http/https`, sin espacios, longitud) y **nunca se abren ni consultan solos**.
- Imágenes locales: JPG/PNG/WEBP, máx. 3 MB (`server.maxUploadSize`), se guardan con nombre generado y se leen solo por nombre base dentro de `data/user/images`.
- Sin `print` ni registro de claves ni de datos personales; los errores se traducen a mensajes en español.
- Las pruebas usan carpetas temporales, proveedores falsos y bloquean el cliente real de la API y la red no local (`tests/conftest.py`).

## Flujos principales
Importar texto → vista previa (coincidencias, conflictos, fuentes sin verificar) → respaldo → confirmación → botellas «Ya lo tenía» sin gasto.
Comprar → compra + botellas + gasto + cumple el deseo. Investigar con IA → identidad confirmada → vista previa → aprobar campos.
Descubrir/Comparar/Asesor → contexto compacto calculado en Python → IA bajo límites → presentación en prosa.

## Respaldo y recuperación
Los respaldos son copias de `data/user/` (carpetas en `data/user/respaldos/`, que Git ignora). La app crea uno antes de importar, corregir identidad o reiniciar.
Para el respaldo manual completo y su restauración, ver `USER_GUIDE.md` (sección 11). La restauración se validó copiando un respaldo a una carpeta temporal y leyéndolo con los mismos módulos.

## Limitaciones y decisiones
- Un solo usuario y sin bloqueo entre sesiones simultáneas (JSON local).
- Los precios no se actualizan solos; son referencias. La información investigada por IA puede ser incompleta, provisional o subjetiva.
- Los 7 tests de `tests/test_data.py` requieren el Excel original (no versionado) y se omiten sin él.
- El paquete `anthropic` se importa de forma perezosa; sin él, FULL_MOCK funciona igual. La IA real no se ejercitó con solicitudes de pago durante la validación final.
- No hay autenticación: la app está pensada para `localhost`.
