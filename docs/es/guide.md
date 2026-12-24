# Traductor para Ren'Py · Guía de uso

[README](README.md) · [Descargar](https://github.com/yschdxm/renpy-translator/releases) · [简体中文 / Languages](../使用说明.md)

Usa la herramienta de traducción para Ren'Py para importar una carpeta de juego o un archivo ZIP a un proyecto local, revisar las traducciones y exportar una copia del juego para probarla.

> Importa únicamente juegos en los que confíes y que tengas permiso para procesar. Las solicitudes al modelo pueden contener texto original, traducciones y contexto, y pueden generar costes. Haz primero una prueba con una pequeña cantidad de texto.

Configuración del modelo → Gestión de proyectos → Nombres y personajes → Cadenas de interfaz → Diálogos → Configuración de fuentes → Exportación del juego

## 1. Configuración del modelo

![Configuración del modelo](../screenshots/07-settings.png)

Elige un proveedor o configura un punto de conexión compatible personalizado. Introduce la clave y el ID del modelo y comprueba la ventana de contexto y la longitud máxima de salida. Prueba la conexión, guarda la configuración y actívala.

La configuración activa se aplica a todos los proyectos. Obtener la lista de modelos solo consulta el catálogo. Introduce los límites reales del servicio. El razonamiento puede consumir parte del cupo de salida. Si la longitud máxima de salida queda en blanco tras actualizar, vuelve a introducirla.

En los ajustes avanzados puedes modificar la temperatura y el modo de razonamiento. La caché explícita está desactivada de forma predeterminada y solo está disponible con determinadas combinaciones de punto de conexión y modelo. La escritura en caché o el almacenamiento pueden generar costes.

`1 K = 1,024 Tokens` · `1 M = 1,048,576 Tokens`

## 2. Configuración de rutas

![Configuración de rutas](../screenshots/11-paths.png)

El programa busca el SDK según la versión del motor e intenta descargarlo si falta. Si se usa una versión alternativa, consulta el registro de tareas. Antes de migrar, espera a que terminen las tareas y elige una carpeta vacía. Mantén el programa abierto durante la migración.

`tools/` · `projects/` · `config/` · `data/` · `fonts/` · `backups/` · `exports/`

Antes de actualizar el programa, exporta un paquete del proyecto, detén el servicio en segundo plano y copia toda la carpeta de datos. Guarda por separado una copia de seguridad de los archivos del juego. Para volver atrás, abre la copia previa a la actualización con la versión antigua y conserva por separado las traducciones hechas con la versión nueva.

> Guarda una copia de seguridad completa fuera de ambas carpetas y reserva espacio para copiar todos los datos. La aplicación copia y verifica los archivos antes del cambio y solo borra los originales que coinciden. Para actualizar la aplicación no hace falta mover los datos.

## 3. Gestión de proyectos

![Gestión de proyectos](../screenshots/01-projects.png)

Al crear un proyecto, elige uno de los 41 idiomas de destino. De forma predeterminada, se usa el idioma de la interfaz. También puedes establecerlo en las preferencias. Para traducir a otro idioma, crea un proyecto nuevo a partir del juego original.

Selecciona la carpeta del juego original que contiene la subcarpeta game. También puedes subir un ZIP o crear un proyecto desde una copia de seguridad. Si faltan los archivos fuente, puede que necesites unrpyc. Si se detecta una traducción al idioma de destino, puedes conservarla, eliminarla solo de la copia de trabajo o cancelar.

![Gestión de proyectos](../screenshots/08-new-project.png)

`.rpa` → `.rpyc` / `.rpy` → Ren'Py SDK → `game/tl/` → SQLite

El paquete del proyecto conserva el trabajo de traducción. La copia de seguridad del juego original sirve para reparaciones o para crear otro proyecto. El juego exportado sirve para hacer pruebas. Los tres cumplen funciones distintas y no pueden sustituirse entre sí.

### Copias de seguridad del juego

Al eliminar un proyecto se conserva la copia de seguridad del juego original. Puedes añadir a un proyecto antiguo una copia de seguridad de la misma versión. Cambiar la carpeta externa de copias de seguridad deja las copias anteriores en su ubicación. Revisa los proyectos vinculados antes de hacer limpieza.

`backups/originals/` · SHA-256

## 4. Nombres y personajes

![Nombres y personajes](../screenshots/02-names.png)

Define primero los nombres traducidos de los personajes principales. Las operaciones en lote solo rellenan los campos vacíos. La opción de conservar el nombre original afecta a los textos ya vinculados. Borrar los nombres traducidos elimina los que se introdujeron manualmente para los personajes seleccionados. Borrar el análisis solo elimina sus perfiles.

### Revisión de vínculos de nombres

Compara el original y la traducción y confirma la vinculación, vincula a mano o ignora la entrada. Puedes deshacer las acciones sobre las entradas ya procesadas. La casilla de la cabecera selecciona todas las páginas de los resultados filtrados. Comprueba la cantidad antes de confirmar.

Confirma primero qué se va a revisar y cómo se tratarán los resultados existentes. Al revisar nombres de personajes, puedes generar solo sugerencias o aplicar automáticamente los resultados que cumplan los criterios. Al deshacer un lote, se conservan los cambios posteriores.

> Importa únicamente juegos en los que confíes y que tengas permiso para procesar. Las solicitudes al modelo pueden contener texto original, traducciones y contexto, y pueden generar costes. Haz primero una prueba con una pequeña cantidad de texto.

## 5. Cadenas de interfaz

![Cadenas de interfaz](../screenshots/03-strings.png)

Busca en el texto original o traducido. La casilla de la cabecera selecciona la página actual y el menú permite seleccionar todos los resultados filtrados. La traducción de la selección solo rellena los campos vacíos. Haz clic en una traducción para editarla y pulsa Ctrl/⌘+Enter para guardarla. Antes de reemplazar en lote, comprueba las variables y etiquetas en la vista previa.

### Texto incrustado

El análisis local se realiza sin llamar al modelo. Consulta el código fuente para evitar confundir claves de lógica interna con texto visible. La revisión con IA envía el código pertinente. Aplicar la extracción procesa todas las entradas pendientes, independientemente del filtro activo.

Tras un error o una interrupción, consulta primero la tarea original en el centro de tareas. Si se puede reintentar, solo se procesarán las entradas pendientes de la selección original. Si no puedes confirmar la selección, vuelve a la página original y selecciona las entradas de nuevo. Las solicitudes ya enviadas pueden cobrarse igualmente.

## 6. Diálogos

![Diálogos](../screenshots/04-dialogue.png)

Filtra por personaje y usa el menú Más para redactar o generar una guía de estilo. El modo detallado usa todas las referencias. El modo ligero conserva los términos, los nombres y las sugerencias de traducción. El modo exclusivamente por lotes prescinde del material de referencia.

### Ajuste fino y detención

Puedes configurar entre 0–200 entradas de referencia. En el modo por lotes solo se usa el contexto anterior a la primera entrada del lote. El tamaño del lote se ajusta automáticamente. Si eliges detenerte al terminar el lote actual, se espera a que respondan las solicitudes ya enviadas y se guardan las traducciones válidas.

Tras un error o una interrupción, consulta primero la tarea original en el centro de tareas. Si se puede reintentar, solo se procesarán las entradas pendientes de la selección original. Si no puedes confirmar la selección, vuelve a la página original y selecciona las entradas de nuevo. Las solicitudes ya enviadas pueden cobrarse igualmente.

## 7. Glosario

![Glosario](../screenshots/05-glossary.png)

Añade el texto original, la traducción y el tipo. Filtra por origen y haz clic en una traducción para revisarla. Si seleccionas términos en varias páginas, vaciar borra solo las traducciones y eliminar borra definitivamente los términos seleccionados.

Si activas el glosario, los términos pertinentes podrán usarse como referencia en traducciones posteriores. Cambiar los términos no reescribe las traducciones existentes.

## 8. Exportación e importación de traducciones

Puedes exportar a Excel, Word, TXT o JSON. Al reimportar JSON, las entradas se identifican por el texto original. Introduce las traducciones línea por línea en el documento de Word destinado a traducir y conserva el tipo, el alcance, el número de líneas y el orden. Para importar desde otro proyecto, el idioma de destino debe coincidir. Revisa primero la vista previa de conflictos.

`exports/<project>/` · `.xlsx` · `.docx` · `.txt` · `.json`

El paquete del proyecto conserva el trabajo de traducción. La copia de seguridad del juego original sirve para reparaciones o para crear otro proyecto. El juego exportado sirve para hacer pruebas. Los tres cumplen funciones distintas y no pueden sustituirse entre sí.

## 9. Mapa de ramas de la trama

![Mapa de ramas de la trama](../screenshots/09-story-graph.png)

Una vez generado, puedes desplegar ramas, buscar escenas o saltar a los finales. Volver a generarlo puede invocar el modelo de nuevo. Es posible que falten algunos saltos dinámicos. Los resúmenes de IA son orientativos. El renderizado experimental con el motor ejecuta código del juego. Actívalo solo para juegos de confianza.

## 10. Mapa de relaciones entre personajes

![Mapa de relaciones entre personajes](../screenshots/10-relations.png)

Filtra por facción o consulta qué personajes aparecen juntos. La IA puede equivocarse al inferir relaciones y puedes añadirlas a mano. Al regenerar el mapa, se conservan las relaciones añadidas manualmente. El interruptor de renderizado con el motor se comparte con el mapa de la trama.

## 11. Exportación del juego

![Exportación del juego](../screenshots/06-export.png)

Añade primero las fuentes y revisa las entradas sin traducir y los avisos de exportación. Según lo que admita el juego, elige el idioma predeterminado, un control flotante o un botón integrado. Si el juego ya tiene un menú de idiomas, úsalo para hacer la prueba tras exportar.

Corrige las variables o etiquetas dañadas en cada entrada afectada. De lo contrario, al exportarlas se conservará el texto original. Si hay un conflicto con un término o un nombre de personaje coincidente, prevalece la traducción de la entrada.

Durante la exportación se comprueba si hay errores de compilación. La reparación automática puede recurrir al modelo, reescribir traducciones u omitir texto incrustado que cause problemas. Si la exportación sigue fallando, consulta el registro de la tarea para localizar y revisar el script correspondiente.

`exports/<project>/<project>-translated.zip`

Comprueba primero los nombres de personajes, la terminología y el estilo. Después, traduce la interfaz y los diálogos por lotes. Revisa las fuentes, las variables y las etiquetas antes de exportar. Descomprime el juego exportado y prueba sus menús, partidas guardadas y caminos alternativos dentro del propio juego.

## 12. Actualización de versión y reparación del proyecto

Si hay una nueva versión del juego, selecciona Actualizar versión, proporciona el juego original de la nueva versión y revisa el informe. Las actualizaciones normales de la aplicación migran automáticamente las bases de datos de los proyectos. Si falla la exportación de un proyecto antiguo, repáralo con el juego original de la misma versión o con la copia de seguridad vinculada. Evita usar un paquete exportado ya traducido.

### Actualización y vuelta a una versión anterior

Antes de actualizar el programa, exporta un paquete del proyecto, detén el servicio en segundo plano y copia toda la carpeta de datos. Guarda por separado una copia de seguridad de los archivos del juego. Para volver atrás, abre la copia previa a la actualización con la versión antigua y conserva por separado las traducciones hechas con la versión nueva.

> Puedes elegir el idioma del instalador. La primera vez se propone el idioma de Windows o, si no está disponible, el inglés. Las actualizaciones proponen la última selección y el desinstalador usa el idioma de instalación. En Windows, la desinstalación conserva los datos de forma predeterminada. En modo interactivo, puedes confirmar la eliminación de los datos de la aplicación en la carpeta indicada, incluidos los proyectos y las copias de seguridad locales. La desinstalación silenciosa siempre conserva los datos.

**Windows · v0.1.0–v0.5.16**　En Windows, el desinstalador elimina toda la carpeta de instalación. Guarda los datos y las copias de seguridad fuera de ella.

Al abrir un proyecto antiguo por primera vez, comprueba el idioma de destino y la capa en la que se guardan los cambios. Confirmar el idioma no convierte las traducciones. Previsualiza las entradas afectadas antes de decidir si quieres migrarlas, archivarlas o restaurarlas.

## 13. Configuración de prompts

Las plantillas del proyecto tienen prioridad sobre las globales. El idioma de la interfaz determina qué conjunto de plantillas se usa. Las personalizaciones anteriores en chino simplificado siguen disponibles bajo ese idioma. Si falta la variable de destino, revisa la plantilla antes de confirmar que quieres seguir usándola o cambiar a la integrada. La vista previa sin conexión usa ejemplos sintéticos.

`[[target_language]]` · `[[target_language_rules]]`

`[[text]]` · `[[?x]]` · `submit_translations`

## 14. Registro de la aplicación

Filtra por palabra clave, nivel o módulo. En los ajustes del registro puedes exportar un paquete de diagnóstico con datos sensibles ocultos o habilitar temporalmente el registro detallado. Los registros se conservan durante 30 días de forma predeterminada. Acortar el plazo elimina definitivamente los registros vencidos. Los registros de solicitudes al modelo se gestionan por separado.

`logs/` · `app.log`

### Registro de solicitudes

Los detalles de las últimas 500 solicitudes aproximadamente pueden incluir texto original y traducciones. Al vaciar los detalles se eliminan las solicitudes y respuestas de todos los proyectos y se conservan los totales de uso.

## 15. Tareas programadas

Selecciona el proyecto y el alcance y configura una cuenta atrás, una hora concreta o un intervalo. El intervalo puede cruzar la medianoche y, al terminar, se cancelan las tareas en curso. Las ejecuciones omitidas mientras el servicio está detenido se pierden. Si una plantilla requiere confirmación, revísala manualmente antes de iniciar la tarea.

`23:00–05:00`

Al cerrar el navegador, las tareas continúan mientras el servicio en segundo plano siga activo. Vuelve a abrir la interfaz para consultar el progreso. Si detienes el servicio, las tareas se interrumpen.

Tras un error o una interrupción, consulta primero la tarea original en el centro de tareas. Si se puede reintentar, solo se procesarán las entradas pendientes de la selección original. Si no puedes confirmar la selección, vuelve a la página original y selecciona las entradas de nuevo. Las solicitudes ya enviadas pueden cobrarse igualmente.

## 16. Conexión MCP

![Conexión MCP](../screenshots/12-mcp.png)

Tras habilitarla, copia el endpoint efectivo y selecciona Streamable HTTP en el cliente. Vuelve a conectarte después de cambiar entre el conjunto de herramientas seleccionadas y el completo. El token protege únicamente el endpoint MCP. La API web local queda fuera de esa protección. Autoriza solo a clientes de confianza.

`http://127.0.0.1:7861/mcp/` · `Authorization: Bearer <token>` · `/api`

```sh
claude mcp add --transport http renpy http://127.0.0.1:7861/mcp/
```

`start_translate_texts` → `wait_job(job_id)` → `waiting_input` → `answer_job` → `wait_job(job_id)`

`succeeded` → `result` → `path` / `download_url`

## 17. Fuentes de la aplicación

Añade fuentes que incluyan los caracteres del idioma de destino y permitan su distribución. Puedes seleccionar varios archivos a la vez. Si no hay fuentes disponibles, la exportación se detiene. Antes de borrar una fuente, comprueba qué proyectos la usan.

`fonts/` · `.ttf` · `.otf` · `.ttc`

## 18. Configuración de fuentes

Indica la fuente de sustitución predeterminada del proyecto actual. También puedes conservar cada fuente original o asignarle otra. Tras hacer cambios, vuelve a exportar y comprueba en el juego si faltan caracteres y si las uniones entre letras, los saltos de línea y la composición de derecha a izquierda se ven bien.

Comprueba primero los nombres de personajes, la terminología y el estilo. Después, traduce la interfaz y los diálogos por lotes. Revisa las fuentes, las variables y las etiquetas antes de exportar. Descomprime el juego exportado y prueba sus menús, partidas guardadas y caminos alternativos dentro del propio juego.

## 19. Estadísticas de uso

Filtra por fecha, proyecto, proveedor y modelo. Haz clic en una solicitud para ver los detalles. Configura los precios por millón de tokens. Un campo vacío indica un precio desconocido y cero indica que es gratis. Puedes fijar precios por franjas horarias. Recalcular los costes históricos requiere una confirmación aparte.

### Registro de solicitudes

Los detalles de las últimas 500 solicitudes aproximadamente pueden incluir texto original y traducciones. Al vaciar los detalles se eliminan las solicitudes y respuestas de todos los proyectos y se conservan los totales de uso.

`data/app.db`

> Al actualizar desde v0.5.16, los detalles de solicitudes anteriores siguen disponibles si se conservaron, pero no se suman al consumo. Consulta las facturas del proveedor para verificar los cargos.

## 20. Preferencias

El idioma de la aplicación sigue al del sistema de forma predeterminada y también afecta a los prompts y a los análisis que se generen después. Cambiar el idioma de la interfaz conserva las traducciones existentes. Las preferencias se guardan automáticamente. Si falla el guardado, puedes reintentarlo. Migrar la carpeta de datos requiere una confirmación aparte.

Al crear un proyecto, elige uno de los 41 idiomas de destino. De forma predeterminada, se usa el idioma de la interfaz. También puedes establecerlo en las preferencias. Para traducir a otro idioma, crea un proyecto nuevo a partir del juego original.

## 21. Idiomas del proyecto

El idioma de origen puede detectarse automáticamente o seleccionarse a mano. Las correcciones de una línea tienen prioridad sobre los ajustes del archivo y de la escena. La capa de traducción de destino distingue mayúsculas y minúsculas. La migración solo rellena los campos vacíos y conserva los vínculos manuales. Una vez archivadas las capas inactivas, puedes previsualizar su restauración por lotes.

Al abrir un proyecto antiguo por primera vez, comprueba el idioma de destino y la capa en la que se guardan los cambios. Confirmar el idioma no convierte las traducciones. Previsualiza las entradas afectadas antes de decidir si quieres migrarlas, archivarlas o restaurarlas.

`game/tl/chinese/` · `game/tl/tchinese/`

## 22. Resumen del proyecto

Consulta el progreso de la traducción y los pasos siguientes sugeridos. Desde las comprobaciones previas a la traducción puedes revisar los vínculos de nombres o el texto incrustado. Puedes volver a abrir el tutorial inicial en cualquier momento desde el menú Ayuda.

Comprueba primero los nombres de personajes, la terminología y el estilo. Después, traduce la interfaz y los diálogos por lotes. Revisa las fuentes, las variables y las etiquetas antes de exportar. Descomprime el juego exportado y prueba sus menús, partidas guardadas y caminos alternativos dentro del propio juego.

### Centro de tareas

Actualiza la página para volver a consultar las tareas. Cuando una tarea requiera confirmación, ábrela y revisa el problema antes de continuar.

Al cerrar el navegador, las tareas continúan mientras el servicio en segundo plano siga activo. Vuelve a abrir la interfaz para consultar el progreso. Si detienes el servicio, las tareas se interrumpen.

Tras un error o una interrupción, consulta primero la tarea original en el centro de tareas. Si se puede reintentar, solo se procesarán las entradas pendientes de la selección original. Si no puedes confirmar la selección, vuelve a la página original y selecciona las entradas de nuevo. Las solicitudes ya enviadas pueden cobrarse igualmente.
