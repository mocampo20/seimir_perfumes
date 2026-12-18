# ScentPilot AI

App de Streamlit para coleccionar, descubrir y conocer perfumes y controlar gastos personales en México.
Toda la interfaz de usuario está en **español**. Identidad visual: masculina, elegante, moderna y premium
(azul marino oscuro, violeta y acentos dorado champán).

## Principios de desarrollo
- **Mock First**: datos locales/simulados antes que integraciones reales.
- **Design from Day One**: el diseño premium forma parte de cada incremento.
- **Keep It Simple**: validaciones y pruebas esenciales, sin sobreingeniería.
- **AI Second**: la IA llega después de tener catálogo, colección y finanzas (ya existen: la integración de IA comienza en el Incremento 5, siempre en FULL_MOCK por defecto).
- **Live Last**: integraciones en vivo no comerciales (p. ej. fotos reales) al final.

## Hoja de ruta
1. Foundation & Visual Identity.
2. Smart Catalog.
3. Collection & Wishlist.
4. Fragrance Finance.
5. Olfactory Intelligence & AI Foundation (servicio central de IA con SDK de Anthropic, Investigar con IA, ADN olfativo, comparación y descubrimiento con IA).
6. AI Advisor (asistente personal conversacional sobre la base del Incremento 5) — implementado: página «Recomendador IA».
7. Entrega final v1.0.0: estabilización, documentación (`README.md`, `ARCHITECTURE.md`, `USER_GUIDE.md`) y empaquetado. **Alcance congelado**: no agregar módulos, funciones ni integraciones; solo corregir defectos reales.

Versión actual: **v1.0.0** (`scentpilot.__version__`). Las fotografías, metadatos, valoraciones, favoritos, tamaños, recompras, distribuidores y precios los mantiene el usuario, no el desarrollo.

## Alcance (decisión del product owner)
- **Fuera del proyecto** (solo lo automatizado/comercial en línea): Smart Shopping, búsqueda comercial de precios en la web,
  integraciones con tiendas o APIs de tiendas, scraping o automatización de navegador, monitoreo automático de precios,
  verificación externa de ofertas, alertas automáticas de descuentos y cualquier solicitud de IA para investigar precios.
- **Se conserva (gestión local de precios)**: página «Precios de referencia» con las ofertas, tiendas y vendedores importados
  del Excel más precios registrados o corregidos a mano (`scentpilot/precios.py`, `data/user/precios_manuales.json`, con fecha;
  el Excel y `data/mock` nunca se modifican). Se comparan solo variantes, concentraciones y ml equivalentes, con cálculos
  deterministas en Python (sin IA, sin red). Todo precio se rotula como referencia histórica o registrada manualmente, nunca
  como oferta verificada en vivo. Se conservan también compras manuales, gastos, presupuestos, estadísticas, precios objetivo,
  estimados de deseos, ahorro potencial y valor de reposición, la investigación olfativa, las recomendaciones con IA, el chat
  de investigación contextual y el futuro AI Advisor personal.
- La investigación web externa se limita a la identidad del perfume y su información olfativa. Nunca eludir restricciones
  de acceso de los sitios web.

## Reglas de datos
- `data/source/Catalogo_perfumes_Mexico.xlsx` y `assets/design/mockup.png` no se modifican.
- Datos **importados** (Excel) = precios de referencia, no verificados en vivo. Datos **simulados** (`scentpilot/demo.py`)
  siempre se rotulan como demo; nunca se infiere posesión ni gasto real del Excel.
- Una variante = casa + perfume + concentración. Solo se comparan ofertas con concentración y ml conocidos e iguales.
- Notas olfativas: vacías hasta tener fuente. Sin scraping ni descargas de imágenes. La única API externa permitida es la de Anthropic vía `scentpilot/ia.py`, apagada por defecto (FULL_MOCK).

## Comandos
- Ejecutar: `.venv\Scripts\streamlit run app.py`
- Pruebas: `.venv\Scripts\python -m pytest -q -W error::FutureWarning` (sin el Excel en `data/source`, 7 pruebas de `test_data.py` se omiten)

## Protección de datos del usuario (reglas permanentes)
- Todos los archivos existentes en `data/user/` son datos reales y valiosos del usuario.
- Nunca borrar, reiniciar, sobrescribir ni "limpiar" datos reales del usuario durante el desarrollo o las pruebas.
- Todas las pruebas automáticas y verificaciones de humo deben usar directorios temporales aislados.
- Nunca asumir que un archivo recién creado es un artefacto de prueba: puede haberlo creado el usuario desde la app.
- Cualquier operación destructiva o migración de datos del usuario requiere aprobación explícita y una copia de seguridad previa.

## Reglas de IA (permanentes)
- Modo por defecto `FULL_MOCK`: nunca contacta servicios externos. Jamás ejecutar solicitudes reales durante desarrollo ni pruebas; las pruebas usan proveedores falsos y directorios temporales.
- La clave `ANTHROPIC_API_KEY` solo se lee del entorno en tiempo de ejecución: nunca pedirla, leerla, imprimirla, registrarla, guardarla en código, `st.session_state` ni archivos versionados. `.env.example` solo lleva marcadores.
- La IA solo se invoca por clic explícito del usuario (nunca al iniciar, navegar o re-ejecutar). Es de solo lectura: guardar datos investigados requiere vista previa y confirmación; nunca sobrescribir metadatos existentes sin confirmación explícita.
- Las cifras (conteos, montos, coberturas) se calculan en Python; Claude solo interpreta. Sin porcentajes ni confianzas inventados. Resultados simulados siempre rotulados SIMULADO y nunca se guardan ni se presentan como análisis real.
- Los costos mostrados son estimaciones locales con tarifas configurables, no el cobro del proveedor.
- Investigar con IA solo guarda datos si la identidad exacta (casa + perfume + concentración) está confirmada (`scentpilot/verificacion.py`); los campos «verificados» deben citar una fuente que corresponda a esa variante y los contradictorios no se guardan. Corregir identidad (`scentpilot/identidad.py`) exige confirmación y respaldo, conserva las relaciones personales y nunca reasigna ofertas importadas ni fusiona variantes en silencio.
- **Descubrir perfumes**: wishlist y catálogo sin web; «Descubrir perfumes nuevos» exige búsqueda web real (sin fuentes consultadas = error `sin_busqueda`, nunca un reemplazo con catálogo), excluye lo ya registrado y las sugerencias sin fuente, y nunca trata precios, tiendas ni ofertas. No favorecer candidatos por tener más metadatos. Público objetivo = clasificación comercial (metadato `publico`), nunca inventada ni restricción de uso; forma parte de la huella de caché. En el contexto de IA, solo `perfumes_que_posee` es del usuario (lista de deseos = interés; el resto, solo catálogo).
- **Público y tendencia**: `publico` = clasificación comercial; `tendencia_olfativa` = orientación percibida, independiente; vacío = «No determinada», nunca inferido (ni de una nota ni del público). Filtros extendidos en todas las vistas y en Descubrir; «Masculino + Unisex» ≠ «Unisex con tendencia masculina». La IA externa debe citar fuentes, rotular oficial/comunidad, sin porcentajes; lo clasificado por IA solo se guarda con vista previa y aprobación. No reclasificar ni investigar el catálogo completo.
- **Mis distribuidores**: directorio local; la confianza y la calificación son SOLO del usuario (nunca verificar ni certificar vendedores, ni asumir autorizados a los importados); sin búsquedas comerciales, scraping ni APIs de tiendas; los enlaces guardados jamás se abren ni consultan automáticamente; renombrar/archivar no altera compras ni precios; sin duplicados.
- **Importar colección**: sin IA ni red; botellas «Ya lo tenía» sin compras/gastos; respaldo y confirmación antes de escribir; coincidencia exacta o confirmada a mano (nunca fusionar concentraciones); lo desconocido queda desconocido. «Inspiración» es clasificación independiente (`clasificacion`), con casa real obligatoria y sin heredar datos/precios del original. La lista inicial vive en `data/user/importacion/` (ignorada por Git) y jamás se importa sin confirmación en la interfaz.
- **Importación por texto (corrección)**: encabezados «LISTA PRINCIPAL»/«INSPIRACIÓN» (cualquier mayúscula/acento), «Casa - Perfume» con guion o raya también en inspiraciones (la casa real es obligatoria; paréntesis = «inspirado en», si no hay queda desconocido). Lo muy parecido a otro registro de la misma casa (posible errata, p. ej. «Channel») se marca como posible coincidencia aunque exista tal cual: nunca se fusiona ni duplica sin confirmación. **Colección y lista de deseos son independientes**: un perfume puede estar en ambas (recompra); importar, «Ya lo tenía» y registrar costos históricos no tocan el deseo; solo una compra real nueva lo cumple; quitar uno no quita el otro; la IA lo trata como recompra (`ya_lo_tengo`). `scripts/reinicio_importacion.py` es un reinicio ÚNICO (informe por defecto; `--ejecutar N` con respaldo verificado): no es una función permanente de la app.
- **Importación enriquecida**: además de «Casa – Perfume», bloques «Campo: valor» separados por línea en blanco (solo Marca y Nombre obligatorios; formato completo en README). Lo inválido se señala sin rechazar el perfume; lo vacío es desconocido (jamás una preferencia negativa). En perfumes existentes, lo vacío se completa y lo distinto es conflicto: no se sobrescribe sin aprobación explícita por campo. Las fuentes se guardan como «importado, sin verificar» en `procedencia_importacion.json` (nunca en `investigaciones.json`, nunca se abren). Favorito/Valoración/Recompra solo suman (Sí) o se señalan si chocan; «Recompra: Sí» agrega el deseo sin tocar uno existente. Sin IA, sin red, sin compras ni gastos.
- **Quitar botellas**: botón visible «Quitar de mi colección» junto a cada botella en la ficha y en «Editar botellas» de Mi colección (`ui_personal.quitar_botella_ui`, con confirmación). Solo quita esa botella: no cancela la compra (el gasto histórico se conserva; la compra anota `quitadas`), ni toca catálogo, deseos, favoritos, valoraciones ni investigación. Cancelar una compra es otra acción.
- **Consulta compacta de descubrimiento**: el contexto enviado a la IA es un resumen (`adn.resumen_compacto`: totales, familias/acordes y solo favoritos/valorados), sin fichas completas, notas, compras ni precios; sin favoritos/valoraciones no se envía detalle de preferencias; la lista de deseos va como «Casa – Perfume». Los registrados se envían agrupados por casa con presupuesto de caracteres (lo tuyo primero); lo recortado igual se rechaza siempre en Python con el catálogo completo (incluye archivados). El límite `max_entrada_chars` (caracteres) no se evade ni se sube.
- **Asesor conversacional**: responde en prosa/Markdown (nunca JSON; usa `ia.SISTEMA_REGLAS`, no `ia.SISTEMA`); `asesor.presentar` convierte respuestas JSON antiguas al mostrarlas, sin tocar el historial ni consultar la IA. `obtener_coleccion` busca en TODA la colección (filtros, paginación, filas compactas, cifras de la colección completa); lo recortado se declara (`hay_mas`/`resultado_recortado`) y la cobertura parcial se avisa en la burbuja. Sin consultas extra para compensar.
- **Comparar perfumes**: la comparación local no usa IA; la comparación con IA y web exige búsqueda real y fuentes (`sin_busqueda`), verifica la identidad exacta de cada variante antes de usar lo investigado y nunca guarda metadatos automáticamente.
- **Asesor personal (Incremento 6)**: solo lectura. Herramientas validadas en `scentpilot/herramientas.py` (sin escritura, archivos, terminal, navegador ni red); bucle en `scentpilot/asesor.py` con topes por mensaje (5 solicitudes, 8 herramientas), límites verificados antes de CADA solicitud y cada continuación registrada en el uso. Cifras siempre calculadas en Python; precios solo locales de referencia; nunca modifica catálogo, colección, deseos, compras ni presupuestos; solo se invoca por envío explícito (jamás al iniciar/navegar/re-ejecutar); lo simulado no se guarda; el historial vive en `data/user/asesor.json`. Distinguir preferencias explícitas, inferidas y composición de la colección. Pruebas con proveedor falso y carpetas temporales.
