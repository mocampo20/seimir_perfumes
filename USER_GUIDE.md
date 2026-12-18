# ScentPilot AI v1.0.0 — Guía del usuario

## 1. Iniciar la aplicación
En PowerShell, dentro de la carpeta del proyecto:
```powershell
.venv\Scripts\streamlit run app.py
```
Se abre en `http://localhost:8501`. Sin configuración adicional corre en modo **FULL_MOCK** (sin IA real ni costo).

## 2. Colección y lista de deseos
- **Mi colección (Lo tengo):** cada botella es una fila (tamaño, fecha, tipo: Compra, Ya lo tenía o Regalo). Edita o quita botellas con «Quitar de mi colección» (con confirmación; no borra el gasto histórico).
- **Lista de deseos (Por comprar):** prioridad, precio objetivo y notas. Un perfume puede estar en ambas listas (recompra); solo una compra real nueva cumple el deseo.
- **Favoritos y valoraciones** (1–5 estrellas) son independientes de poseer el perfume.

## 3. Importar perfumes
Mi colección → pestaña **Importar mi colección**.
- **Texto simple:** bajo `LISTA PRINCIPAL` o `INSPIRACIÓN`, una línea por perfume: `Casa - Perfume`. En inspiraciones, el paréntesis final es el «inspirado en» y la casa real es obligatoria.
- **Texto enriquecido:** bloques `Campo: valor` separados por una línea en blanco (solo `Marca` y `Nombre` son obligatorios): Categoría, Inspirado en, Concentración, Público, Tendencia olfativa, Familia olfativa, Acordes principales, Notas de salida/corazón/fondo, Duración, Proyección, Temporadas, Ocasiones, Tamaño ml, Favorito, Valoración, Recompra, Fuentes. Las listas se separan con `;`. Lo vacío queda desconocido.
- Revisa la vista previa: posibles erratas, conflictos con lo ya guardado (se aprueban por campo) y fuentes (quedan «importado, sin verificar»). Se hace un respaldo y nada se escribe sin tu confirmación. No crea compras ni gastos.

## 4. Compras y precios de referencia
- **Compra real** (Mi colección → registrar compra): crea botellas y un gasto que cuenta en *Mis gastos*, *Presupuestos* y *Estadísticas*. «Ya lo tenía» y «Regalo» nunca generan gasto.
- **Precio de referencia** (*Precios de referencia*): ofertas importadas del Excel o precios que registras a mano, con fecha. **No son compras ni gasto**, ni ofertas verificadas en vivo; sirven solo para comparar la misma variante, concentración y ml.

## 5. Distribuidores
*Mis distribuidores*: directorio local. Tú defines la confianza (Por evaluar / De confianza / No recomendado) y la calificación. Los enlaces solo se guardan: la app nunca los abre sola. Los distribuidores importados no se consideran autorizados.

## 6. Descubrir y comparar
- **Descubrir perfumes:** *Explorar mi wishlist* y *Explorar mi catálogo* usan solo tus datos; *Descubrir perfumes nuevos* usa búsqueda web (solo identidad e información olfativa, con fuentes). Agregar algo al catálogo o a deseos requiere tu confirmación.
- **Comparar perfumes (2 o 3):** la comparación local no usa IA; la comparación con IA es opcional y se invoca con un clic.

## 7. Recomendador IA (asesor personal)
Conversa en español sobre tu colección, deseos, gastos y presupuesto. Es de **solo lectura**: no modifica nada. Responde en prosa y muestra tarjetas de los perfumes mencionados. Si solo revisó una parte de tus datos, lo avisa. «Detalles de esta respuesta» muestra costo y datos consultados. Tus conversaciones se guardan y se muestran sin nuevas consultas.

## 8. Consumo de IA
- **Configuración** muestra el modo, el uso del día/mes y el costo **estimado** (no es el cobro del proveedor).
- Ajusta los límites (solicitudes por día, gasto mensual, búsquedas, tokens) ahí; configura también un límite en la consola de Anthropic.
- Para activar la IA real, define las variables en el entorno (ver README): `SCENTPILOT_MODE=AI_ENABLED` y `ANTHROPIC_API_KEY`. Nunca pegues tu clave en archivos versionados.
- La IA solo se ejecuta al pulsar un botón o enviar un mensaje, nunca al navegar.

## 9. Fotografías
Catálogo → perfume → «Editar información» → «Imagen local» (JPG, PNG o WEBP, máx. 3 MB). La imagen se guarda en `data/user/images`; la app no descarga imágenes de internet.

## 10. Editar y aprobar metadatos
En el detalle de un perfume: **Editar información** (familia, acordes, notas, público, tendencia olfativa, clasificación Inspiración, etc.) o **Investigar con IA**, que muestra una vista previa con fuentes y casillas por dato; solo se guarda lo que apruebas y nunca se reemplaza algo existente sin confirmarlo.
**La información investigada puede ser incompleta, provisional o subjetiva** (p. ej. percepción de la comunidad): revisa las fuentes y etiquetas.

## 11. Respaldo y restauración
**Respaldo** (con la app cerrada):
```powershell
$fecha = Get-Date -Format "yyyyMMdd-HHmmss"
Copy-Item data\user "data\user\respaldos\manual-$fecha" -Recurse -Exclude respaldos
```
Para guardarlo fuera del proyecto (recomendado): `Copy-Item data\user "D:\Respaldos\scentpilot-$fecha" -Recurse -Exclude respaldos`.

**Restauración** (con la app cerrada; conserva primero lo actual):
```powershell
Rename-Item data\user "user-antes-de-restaurar-$fecha"      # no borra nada
Copy-Item "D:\Respaldos\scentpilot-AAAAMMDD-HHMMSS" data\user -Recurse
```
Abre la app y verifica los conteos en Inicio. La app también crea respaldos automáticos antes de importar o corregir identidades.
