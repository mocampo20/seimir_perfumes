# ScentPilot AI v1.0.0

Documentación: [Guía del usuario](USER_GUIDE.md) · [Arquitectura](ARCHITECTURE.md).

App en Streamlit (interfaz en español) para coleccionar y conocer perfumes en México, controlar tus gastos personales
y recibir recomendaciones con IA. Los precios son locales (importados del Excel o registrados por ti); no incluye búsqueda comercial en línea, integraciones con tiendas ni alertas de ofertas.

## Funcionalidad actual (Incrementos 1 a 6)
- **Inicio:** conteos y compras **reales** de tu colección y lista de deseos (con estados vacíos), métricas del catálogo importado y una vista previa de gastos marcada como DEMO.
- **Catálogo de perfumes:** búsqueda, filtros (marca, categoría, concentración, rango de precio), orden, «Limpiar filtros»,
  «Mostrar más» y tarjetas de cuatro por fila con «Ver perfume». Los perfumes sin precio siguen visibles.
- **Detalle de perfume:** imagen grande, presentaciones, familia, acordes, pirámide olfativa, rendimiento, precios de
  referencia (importados o registrados por ti, con su fecha), acceso a «Precios de referencia» y edición de la información (incluida la categoría y una imagen local).
- **Agregar perfume:** crea perfumes propios (nombre y marca obligatorios) con detección de duplicados.
- **Descubrir perfumes** (tres modos explícitos): *Explorar mi wishlist* (prioriza tus deseos) y *Explorar mi catálogo* usan solo tus datos (sin web); *Descubrir
  perfumes nuevos* hace búsqueda web OBLIGATORIA solo de identidad e información olfativa (nunca precios ni tiendas), excluye lo ya registrado en el catálogo y lo que
  no tenga una fuente consultada, muestra enlaces y fecha de consulta, y permite agregar al catálogo o a deseos solo con confirmación. Sin búsqueda o sin fuentes se
  muestra un error claro (no se sustituye por perfumes del catálogo). Acepta preferencias en texto libre; si no hay preferencias suficientes lo indica; los candidatos
  se muestrean por marca sin favorecer a los que tienen más metadatos. Filtro **Público objetivo** (Cualquiera/Masculino/Femenino/Unisex; también en Catálogo y Lista de deseos): es la clasificación comercial registrada (campo `publico`), no una restricción de uso; lo no clasificado queda fuera al filtrar y nunca se asume. En la búsqueda externa solo se aceptan perfumes cuyas fuentes confirmen ese público, el público forma parte de la huella de caché y puede guardarse al agregar el perfume al catálogo.
- **Público y tendencia olfativa:** `publico` (Masculino / Femenino / Unisex / No disponible) es la clasificación comercial de la marca; `tendencia_olfativa` (Masculina / Femenina / Equilibrada / No determinada) es la orientación percibida, independiente del público y vacía por defecto (los registros anteriores no cambian). El filtro «Público y tendencia» (Cualquiera, Masculino, Femenino, Unisex, Masculino + Unisex, Femenino + Unisex, Unisex con tendencia masculina/femenina, Unisex equilibrado) está en Catálogo, Mi colección, Lista de deseos y los tres modos de Descubrir; «Masculino + Unisex» incluye cualquier Unisex, mientras que «Unisex con tendencia masculina» exige Unisex y tendencia Masculina; lo no clasificado nunca se incluye ni se infiere. En «Descubrir perfumes nuevos» la IA investiga ambos criterios con fuentes, rotula si son oficiales de la marca o percepción de la comunidad, explica por qué encaja cada perfume, no deduce la tendencia de una nota ni inventa porcentajes, y Python rechaza lo que no cumple o no confirma las fuentes. Ambos campos se investigan, editan, comparan y consultan (Asesor) con el flujo existente de fuentes y aprobación; la importación de colección acepta la tendencia opcional (solo en perfumes nuevos). El criterio forma parte de la huella de caché. Nada se reclasifica solo.
- **Importación por texto y recompra:** la lista se pega con «LISTA PRINCIPAL» e «INSPIRACIÓN»; cada línea es «Casa - Perfume» (guion o raya) y, en inspiraciones, el paréntesis final es la referencia «inspirado en» (vacía si no se escribe). Las inspiraciones son identidades de catálogo propias (nunca heredan casa, notas ni precios del original). La vista previa marca posibles erratas (p. ej. «BLeu de Channel Parfum» frente a «Bleu de Chanel Parfum») para confirmarlas a mano. Un perfume puede estar en Mi colección y en la lista de deseos a la vez; solo una compra real nueva cumple el deseo. Para repetir desde cero una importación anterior existe el script de un solo uso `scripts/reinicio_importacion.py` (primero solo informa; `--ejecutar N` respalda, verifica y quita únicamente las botellas importadas sin información dependiente).
- **Importación enriquecida (texto):** se acepta «Casa – Perfume» o bloques de campos separados por una línea en blanco, bajo los encabezados `LISTA PRINCIPAL` / `INSPIRACIÓN`. Campos (sin importar mayúsculas ni acentos; solo **Marca** y **Nombre** son obligatorios): `Marca`, `Nombre`, `Categoría` (Árabe, Diseñador, Nicho, Lujo exclusivo), `Inspirado en`, `Concentración` (EDT, EDP, EDP Intense, Parfum, Extrait, Colonia, Eau Forte o «Eau de Parfum»…), `Público` (Masculino, Femenino, Unisex), `Tendencia olfativa` (Masculina, Femenina, Equilibrada), `Familia olfativa`, `Acordes principales`, `Notas de salida`, `Notas de corazón`, `Notas de fondo`, `Duración` (Corta, Moderada, Larga, Muy larga), `Proyección` (Suave, Moderada, Fuerte, Muy fuerte), `Temporadas` (Primavera, Verano, Otoño, Invierno), `Ocasiones` (Diario, Oficina, Noche, Citas, Eventos formales, Deporte), `Tamaño ml` (entero), `Favorito` (Sí/No), `Valoración` (1-5), `Recompra` (Sí/No), `Fuentes` (URLs http/https separadas por `;`, opcionalmente «Título | URL»). Las listas se separan con `;` (si no hay `;`, también con coma; las fuentes solo con `;`). Vacío = desconocido. La vista previa muestra el texto original, avisos, conflictos (lo distinto ya guardado se conserva salvo que lo apruebes por campo), preferencias y fuentes (marcadas «importado, sin verificar»; nunca se abren). Sin IA, red, compras ni gastos.
- **Mis distribuidores** (Compras y finanzas; `scentpilot/distribuidores.py`, `ui_distribuidores.py`, `views/distribuidores.py`): directorio personal 100 % local. Reutiliza tiendas, vendedores y ofertas de `data/mock` (un registro por plataforma + vendedor, con su clasificación de origen tal como viene del Excel y sin asumir que sea confiable o autorizado) y permite crear distribuidores propios. Tú defines la confianza (Por evaluar / De confianza / No recomendado), la calificación 1–5 opcional, favoritos, notas, experiencias, web, redes y contacto, y puedes archivar sin perder historial. Las compras se asocian por `distribuidor_id` (o por nombre exacto en el historial anterior), los selectores de compra y de precio manual reutilizan el directorio sin duplicar y siguen permitiendo escribir una tienda nueva (se agrega como «Por evaluar»). Compras, gasto real, precios de referencia y perfumes por distribuidor se calculan en Python. Los enlaces solo se guardan: nunca se abren ni consultan solos. Datos propios en `data/user/distribuidores.json`; el Excel y `data/mock` no se modifican. Sin IA ni red.
- **Importar mi colección** (pestaña en Mi colección; `scentpilot/importacion.py`, `ui_importar.py`): lista de texto («Casa – Perfume»), CSV, lista guardada en `data/user/importacion/` (zona local fuera de Git; no se importa sola) o pendientes anteriores. Vista previa editable (casa, perfume, concentración, ml, cantidad, clasificación, «Inspirado en») con coincidencia y estado por fila. Una coincidencia exacta (casa + perfume + concentración) reutiliza el catálogo; las dudosas (concentración no indicada, p. ej. «Chanel – Parfum» frente a Bleu de Chanel Parfum) se confirman a mano y nunca se fusionan concentraciones. Las botellas se registran como «Ya lo tenía» (1 por defecto), sin compras ni gastos, sin tocar deseos, valoraciones, precios ni investigaciones, con respaldo previo y confirmación explícita; repetir la importación no duplica botellas. Sin IA ni red. **Inspiración** es una clasificación independiente (metadatos `clasificacion` e `inspirado_en`): exige la casa real (no se asigna la del original), no hereda datos ni precios del original, tiene filtro en Mi colección y Estadísticas, y el contexto de IA la distingue de los originales y de la lista de deseos. Lo no resuelto queda pendiente (se guarda en `importacion/pendientes.json`).
- **Comparar perfumes (2 o 3):** *Comparación local* (por defecto; metadatos registrados, cálculo determinista, sin IA ni red, declara los datos que faltan) y *Comparación con IA*, que opcionalmente investiga en la web lo que falte (solo identidad e información olfativa; nunca precios ni tiendas): verifica la identidad exacta de cada perfume (casa, perfume, concentración) con `verificacion.evaluar`, rotula cada dato como verificado/reportado/interpretación con sus fuentes, reutiliza lo ya investigado en caché, explica lo que no pudo confirmar y **nunca guarda metadatos**. Sin búsqueda o fuentes muestra un error claro. Solo se invoca con clic.
- **Tabla de comparación con lo investigado:** si hay una comparación con IA y web en caché, la tabla se completa con ella sin nuevas solicitudes (interruptor «Completar la tabla…»). Cada dato se rotula: **Registrado** (tu catálogo, siempre se conserva; lo investigado distinto solo se anota aparte), **Verificado** (fuente consultada + identidad exacta confirmada), **Reportado**, **Provisional** o **No disponible**. Los hallazgos de una identidad no confirmada nunca entran a la tabla: se muestran aparte como provisionales y el análisis se rotula provisional (las advertencias de la IA que afirmen «confirmado» se descartan). «Revisar y guardar información en el catálogo» abre la vista previa existente por perfume (identidad, fuentes por campo, aprobación y reemplazo explícitos); nada se guarda sin aprobación.
- **Validación de respuestas de IA:** las listas aceptan formas alternativas inocuas (texto suelto, objetos, `null`); lo demás produce un error descriptivo con el campo exacto (p. ej. «perfiles[1].campos.acordes.respaldo»), los tokens quedan contabilizados, nunca se reintenta solo y se anota un diagnóstico saneado (campo y tipo, sin contenido) en `data/user/ia_errores.json`. La verificación de identidad y de fuentes no se relaja.
- **(Comparar, detalle anterior)** tabla lado a lado de 2 o 3 perfumes con la información disponible (sin porcentajes de similitud).
- **Precios de referencia** (Compras y finanzas): compara por tienda/vendedor los precios importados del Excel y los que registres o
  corrijas a mano (con fecha). El ahorro solo se calcula entre precios de la misma variante, concentración y ml. Lo manual se guarda en
  `data/user/precios_manuales.json`: el Excel y `data/mock` no se tocan, y una corrección conserva el precio original. Son referencias
  históricas o registradas manualmente, no ofertas verificadas en vivo; todo se calcula en Python, sin IA ni red.
- **Acciones personales** (tarjetas y detalle): Lo tengo, Lo quiero, Favorito, Registrar compra, valoración de 1 a 5 estrellas y comentario. Favoritos y valoraciones son independientes de la posesión.
- **Mi colección:** tarjetas por perfume con varias botellas (tamaño, fecha, tipo de adquisición, notas), búsqueda, filtros y edición/baja de botellas. Pestaña **Historial de compras** con total, corrección y cancelación (con confirmación) de compras.
- **Importar mi lista de deseos:** panel visible en Inicio y en Lista de deseos (con confirmación) mientras no se haya importado; es única y no repite lo comprado o quitado.
- **Perfume nuevo al vuelo:** en Mi colección (agregar y registrar compra) y en Lista de deseos puedes elegir del catálogo o «Registrar perfume nuevo» (solo nombre y marca obligatorios; concentración, categoría, tamaño y foto opcionales). El perfume se crea junto con la acción, sin duplicar uno existente, y solo una compra explícita genera gasto.
- **Lista de deseos:** prioridad (Alta/Media/Baja), precio objetivo opcional, notas, acceso al detalle, a «Precios de referencia» y registro de compra directo.
- **Compras:** una compra crea sus botellas, UNA transacción y retira el deseo cumplido. «Ya lo tenía» y «Regalo» nunca generan gasto (costo = «no registrado», distinto de un costo real de $0). El historial de compras es la fuente de datos para el Incremento 4.
- **Finanzas (Incremento 4):** el gasto real sale SOLO de las compras registradas.
  - **Inicio:** gasto total, gasto del mes, gasto mensual, distribución por categoría, compras recientes y próximos objetivos (todo real, con estados vacíos).
  - **Mis gastos:** total histórico, mes, año, número de compras y promedio mensual (total ÷ meses naturales desde la primera compra hasta el mes actual); filtros por fechas, perfume, marca, categoría y tienda; tendencia mensual y el mismo historial con corrección y cancelación.
  - **Presupuestos:** presupuesto mensual opcional (`data/user/presupuestos.json`), avance, restante o excedido y presupuestos anteriores.
  - **Estadísticas:** gasto por marca, categoría, tienda, mes y año, compras más caras, promedios, distribución de la colección y **valor de reposición estimado**.
  - **Lista de deseos:** estimado de referencia (nunca trata un precio faltante como $0), precios objetivo definidos y ahorro potencial solo entre ofertas de igual concentración y tamaño.
  - Costo desconocido (botella sin compra registrada) ≠ compra de $0. El valor de reposición usa el precio de referencia más bajo del mismo perfume, concentración y ml; es una estimación, no un gasto ni un valor de reventa.
- **Recomendador IA (conversación):** responde en prosa (nunca JSON; `asesor.presentar` también convierte respuestas antiguas), muestra tarjetas de los perfumes mencionados, busca en TODA la colección con herramientas compactas y paginadas, y avisa cuando solo revisó una parte.

## Estructura
```
app.py               navegación y tema
views/               páginas (inicio, catálogo, colección, deseos, finanzas, IA)
scentpilot/          datos, demo simulada, tema visual
scripts/import_excel.py   Excel -> JSON
data/source/         libro de Excel original (no se modifica ni se versiona)
data/mock/           JSON generados: perfumes, offers, stores, sellers
data/user/           tus perfumes (perfumes_usuario.json), metadatos (metadatos.json), categorías
                     (categorias.json), presupuestos (presupuestos.json), imágenes (images/) y tu estado personal (personal.json); no se versiona ni lo toca la importación
tests/               pruebas esenciales
```

## Instalación y uso (Windows PowerShell)
Requisitos: Windows, **Python 3.10 o superior** y acceso a PyPI solo para instalar dependencias. No hacen falta tus datos personales, el Excel original ni una clave de API: sin ellos arranca en **FULL_MOCK** con el catálogo incluido en `data/mock`.
```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1          # si la política de ejecución lo impide: Set-ExecutionPolicy -Scope Process Bypass
pip install -r requirements.txt
Copy-Item .env.example .env          # opcional; .env está en .gitignore y solo lleva marcadores
.venv\Scripts\streamlit run app.py   # http://localhost:8501
.venv\Scripts\python -m pytest -q -W error::FutureWarning
```
Versiones validadas: Python 3.10.11, streamlit 1.65, pandas 2.3, plotly 5.24, openpyxl 3.1, anthropic 1.17, pytest 8.4. Sin el Excel (`data/source`, no versionado), 7 pruebas de `tests/test_data.py` se omiten.
Opcional (solo si cuentas con el Excel): `.venv\Scripts\python scripts\import_excel.py` regenera `data/mock` (no toca `data/user`).
Respaldo y restauración de `data/user/`: ver `USER_GUIDE.md`, sección 11.

## Limitaciones de los datos
- Los precios son de **referencia**, importados del Excel; no son en vivo ni garantizan disponibilidad, y la app no los actualiza ni busca otros.
- La información de vendedores sale de la hoja «Vendedores autorizados» y no está verificada de forma independiente.
- Las categorías son provisionales (heurística por casa) y editables; las notas olfativas están vacías.
- Las notas, acordes, familia y demás metadatos olfativos no existen en el Excel: solo aparece lo que tú captures.
- Las imágenes son marcadores de posición salvo las que subas (JPG/PNG/WEBP, máx. 3 MB); los gastos por mes y su distribución del Inicio son una demostración simulada (DEMO).

## Hoja de ruta
1. Foundation & Visual Identity — **completado**
2. Smart Catalog — **completado**
3. Collection & Wishlist — **completado**
4. Fragrance Finance — **completado**
5. Olfactory Intelligence — **completado**
6. AI Advisor (asistente personal) — **completado**
7. Entrega final v1.0.0 (estabilización; alcance congelado)

**Alcance:** quedaron fuera Smart Shopping, la búsqueda comercial de precios en la web, las integraciones con tiendas, el scraping, el
monitoreo automático de precios, la verificación externa de ofertas y las alertas de descuentos. Se conservan los precios locales (importados del Excel y registrados a mano, en «Precios de referencia»), las compras manuales,
gastos, presupuestos, estadísticas, precios objetivo, la investigación olfativa y el asistente de investigación. La
búsqueda web de la IA se limita a identidad e información olfativa del perfume y nunca elude restricciones de acceso.

Principios: Mock First, Design from Day One, Keep It Simple, AI Second, Live Last.

## Datos personales (`data/user/personal.json`)
```
coleccion:    [{id, clave, tipo (Compra|Ya lo tenía|Regalo), ml, fecha, notas, compra_id}]   una fila por botella
deseos:       [{clave, prioridad, precio_objetivo, notas, agregado}]
favoritos:    [clave]
valoraciones: {clave: {estrellas, comentario}}
compras:      [{id, clave, fecha, tienda, ml, cantidad, total, notas}]                      única fuente de gasto
```
Se guarda con reemplazo atómico; regenerar `data/mock` no lo toca. Las compras llevan un token por formulario
que evita duplicados cuando Streamlit repite un envío.

## Incremento 5 — Inteligencia olfativa y base de IA

### Qué incluye
- **Servicio central de IA** (`scentpilot/ia.py`): SDK oficial `anthropic` (API Messages), proveedor intercambiable (una función `llamar(cfg, system, user, max_salida, busqueda)`), compatible con un futuro Agent SDK.
  Respuestas en JSON validadas localmente; el contenido web o del usuario se trata como dato no confiable.
- **Modos**: `FULL_MOCK` (por defecto: sin red, sin costo, textos rotulados SIMULADO, nunca se guardan), `AI_ENABLED` (solicitudes reales) y `LIVE` (reservado; hoy se comporta como `AI_ENABLED`).
- **Investigar con IA** (detalle del perfume y tras *Agregar perfume*): identidad, familia, acordes, notas, descripción, temporadas, ocasiones, duración y proyección. Búsqueda web opcional (herramienta `web_search_20250305`, 3 búsquedas por defecto), con fuentes (título, URL, fecha de consulta) y etiqueta por dato: *verificado en fuentes*, *reportado (subjetivo)* o *interpretación de la IA*. **Vista previa → casillas por dato → guardar**; un dato existente solo se reemplaza si lo confirmas. Sin descarga de imágenes.
- **Mi ADN olfativo** (`views/adn.py`, `scentpilot/adn.py`): familias, acordes, categorías, diversidad, redundancias (≥2 acordes compartidos), familias sin representación y preferencias (favoritos/valoraciones) calculados en Python; la IA solo interpreta. Con menos de 3 perfumes con datos olfativos no se consulta a la IA.
- **Comparar con IA** (2–3 perfumes), **Descubrir perfumes** (candidatos filtrados en Python; la IA solo puede elegir claves de esa lista; sugerencias externas solo con búsqueda web y claramente rotuladas), **«¿Complementa mi colección?» / «¿Se parece a alguno que tengo?»**, **Analizar mi lista de deseos** y **Analizar mi colección**. Los montos salen de Python y de precios de referencia (no ofertas vigentes).
- **Inicio**: la tarjeta «Tu perfil olfativo» muestra el último análisis real guardado (nunca uno simulado). **Configuración**: modo, clave configurada sí/no (nunca el valor), modelo, uso, costo estimado y límites.

### Cómo activar la IA de forma segura
1. `.venv\Scripts\pip install -r requirements.txt` (agrega `anthropic>=1,<2`; el venv usa Python 3.10).
2. Define las variables **en tu entorno** (o copia `.env.example` a `.env`, que Git ignora; nunca subas tu clave):
   PowerShell: `$env:SCENTPILOT_MODE="AI_ENABLED"; $env:ANTHROPIC_API_KEY="<tu clave>"; .venv\Scripts\streamlit run app.py`
3. Modelo: `claude-sonnet-5-5` por defecto (US$2 / US$10 por millón de tokens de entrada / salida); `claude-opus-5-5` (US$4 / US$20) queda como alternativa de mayor capacidad. Cámbialo con `SCENTPILOT_MODEL` (tiene prioridad) o en Configuración. Ids, tarifas, esfuerzo (`output_config.effort`) y la herramienta `web_search_20250305` se verificaron en la documentación oficial el 2026-12-13. Para otro modelo con tarifa conocida (`claude-haiku-5-5`, `claude-fable-5-2`) el costo se estima; sin tarifa configurada el costo se muestra como no estimado (`data/user/ia_config.json` → `precios`).
4. **Primera solicitud real, manual**: abre un perfume del catálogo → *Investigar con IA* → pulsa el botón. Revisa en Configuración el uso y el costo estimado. Ninguna solicitud ocurre al iniciar, navegar o re-ejecutar la página: solo con clic.

### Seguridad y control de costos
- La clave solo se lee del entorno (el SDK la toma de `ANTHROPIC_API_KEY`); no se guarda, imprime, registra ni entra a `st.session_state`. `.env`, credenciales y `data/user/` (caché, uso, investigaciones) están en `.gitignore`; `.env.example` solo trae marcadores.
- Límites **locales** (editables): solicitudes por día (2 por defecto en una instalación nueva; ajústalo en Configuración), gasto estimado mensual (US$5), tokens de salida, caracteres de entrada, búsquedas por solicitud, tiempo de espera (90 s) y reintentos del SDK (2). Son **estimaciones locales** (tokens × tarifa + US$10 por 1,000 búsquedas, según la documentación oficial); **no** son el cobro ni un límite de facturación del proveedor: configúralo también en la consola de Anthropic.
- Caché por análisis (`data/user/ia_cache.json`): se reutiliza si los datos no cambiaron, se marca *desactualizado* si cambiaron y se refresca con *Actualizar*. Un candado evita solicitudes duplicadas en curso. Cada solicitud real registra modelo, fecha, tokens y costo estimado (`ia_uso.json`).
- Errores en español: clave inválida, sin clave, límite del proveedor, red/tiempo agotado, modelo inexistente, rechazo del modelo, respuesta inválida, límites locales, datos insuficientes. Sin IA o con IA mal configurada, todo lo demás funciona igual.

### Limitaciones
- El SDK `anthropic` (1.17) está instalado, pero el proveedor solo se probó con clientes falsos: **ninguna solicitud real se hizo durante el desarrollo ni la validación final**. Haz la primera solicitud manual para validarlo de extremo a extremo. El import es perezoso: sin el paquete la app funciona en FULL_MOCK.
- No se usa el fallback de refusals del lado del servidor (beta); un rechazo del modelo se muestra como aviso.
- Los datos investigados por IA pueden ser incorrectos: revisa fuentes y etiquetas antes de guardar.

### Pruebas
`.venv\Scripts\python -m pytest -q -W error::FutureWarning` (un `autouse` en `tests/conftest.py` limpia el entorno, bloquea `ia._crear_cliente` y toda conexión de red a hosts no locales, aunque exista una clave) → incluye (modo mock sin proveedor, falta de clave, errores del proveedor, validación, caché y desactualización, duplicados, límites, ADN con datos insuficientes, aprobación/no sobrescritura de investigaciones, proveedor Anthropic con cliente falso, páginas en AppTest). Todas usan directorios temporales y proveedores falsos; ninguna hace solicitudes reales.

### Verificación manual sugerida
Con FULL_MOCK: recorre Mi ADN olfativo, Descubrir perfumes, Comparar perfumes (botón *Comparar con IA*), el detalle de un perfume (*Investigar con IA*) y Configuración; todo debe verse rotulado SIMULADO. Con IA real: una investigación con y sin búsqueda web, y confirma que nada se guarda sin tu aprobación.

## Incremento 6 — Asesor personal de IA («Recomendador IA»)
Asesor conversacional global, separado del «Asistente de investigación» de cada ficha. Responde con TUS datos y solo en modo lectura: no modifica el catálogo,
la colección, la lista de deseos, las compras ni los presupuestos (cualquier cambio sugerido lo haces tú desde los flujos existentes).

- **Qué responde:** recomendaciones personalizadas, qué perfume usar según ocasión/temporada, diversidad y huecos olfativos, parecidos y redundancias, priorización
  de deseos, decisiones de compra con presupuesto, hábitos de gasto, precios de referencia locales y nuevos perfiles por explorar. Distingue preferencias **explícitas**
  (favoritos, valoraciones, comentarios), intereses declarados (deseos), lo inferido y la composición de la colección (poseer no implica gustar), y explica cuando faltan datos.
- **Arquitectura:** API Messages existente (`ia.llamar_turno`, misma configuración, claves, FULL_MOCK/AI_ENABLED, costos y límites; sin SDK nuevo). `scentpilot/asesor.py`
  controla el bucle (conversación persistente en `data/user/asesor.json`, contexto acotado) y `scentpilot/herramientas.py` define 10 herramientas de solo lectura con
  esquemas explícitos y validación de argumentos e ids: `buscar_catalogo`, `obtener_coleccion`, `obtener_lista_deseos`, `obtener_preferencias`, `obtener_perfil_olfativo`,
  `comparar_perfumes`, `historial_compras`, `resumen_gastos`, `consultar_presupuesto`, `comparar_precios_referencia`. Sin archivos, terminal, navegador, red ni escritura.
  Totales, presupuestos, estadísticas y comparaciones de precios se calculan en Python (`finanzas`, `adn`, `data.grupos_comparables`); el modelo solo las interpreta.
- **Controles:** máx. 5 solicitudes al modelo y 8 llamadas a herramientas por mensaje; los límites diario/mensual se verifican ANTES de cada solicitud y cada continuación
  del bucle cuenta y se registra; candado anti-duplicados; sin solicitudes al iniciar, navegar o re-ejecutar (solo al enviar un mensaje o pulsar una pregunta sugerida);
  FULL_MOCK no consulta ni guarda nada. El límite inicial de 2 solicitudes/día es bajo para el asesor (cada mensaje usa 1 a 5): súbelo en Configuración.
- **Alcance de precios:** solo precios de referencia locales (importados o registrados a mano). Sin búsqueda comercial, tiendas, scraping ni verificación externa. Para
  investigación olfativa externa se usa el «Asistente de investigación» de la ficha, con autorización explícita; el contenido externo es dato no confiable.
- **Interfaz:** preguntas sugeridas, historial local, «Nueva conversación» y «Reiniciar», respuestas en Markdown, botones a las fichas de los perfumes mencionados (ids
  validados), «¿En qué datos se apoya?» y etiquetas SIMULADO / nueva consulta de pago / guardada localmente con modelo, fecha y costo estimado.
- **Verificación manual:** (1) FULL_MOCK: abre «Recomendador IA» y pulsa una pregunta: respuesta simulada, nada guardado. (2) Con IA real (clave en el entorno): sube el límite
  diario en Configuración, pregunta «¿Cuánto he gastado y cómo voy con mi presupuesto?» y compara las cifras con Mis gastos/Presupuestos; revisa «¿En qué datos se apoya?»,
  el uso en Configuración y que `data/user/personal.json` no cambió.
- **Limitaciones:** los resultados de herramientas no se guardan entre mensajes (se vuelven a consultar); el modelo puede equivocarse al interpretar: revisa las cifras citadas.
