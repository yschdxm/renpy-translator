# Traductor para Ren'Py · Guía de uso

[README](README.md) · [Releases](https://github.com/yschdxm/renpy-translator/releases)

**Importación**　PC ZIP · macOS .app ZIP · Android APK (+ OBB / Split APK / RPA) · XAPK · APKS · ZIP (ZIP / APK + RPA)

El ZIP puede contener carpetas, otro ZIP del juego o un APK con sus archivos RPA. También puedes seleccionar los RPA junto con el paquete principal. Si se detectan varios juegos o plataformas, descomprime el ZIP exterior y elige una sola edición.

Paquete original de la misma versión para la plataforma de destino (opcional) · ZIP / APK / XAPK / APKS

**Exportación**　PC ZIP (Windows + Linux) · macOS .app ZIP · Android APK (Experimental)

Usa el Traductor para Ren'Py para importar una carpeta o ZIP de juego en un proyecto local, revisar las traducciones y exportar una copia jugable para pruebas.

Importa únicamente juegos de confianza y con permiso para procesarlos. Las solicitudes al modelo pueden incluir texto original, traducciones y contexto, y pueden generar costes. Prueba primero con unas pocas líneas.

**Primer uso**　Elige el idioma del programa en «Preferencias» y prueba la conexión en «Configuración del modelo». El botón «?» junto al título de cada página abre la sección correspondiente. Las capturas de pantalla solo indican la ubicación de los controles; el texto exacto de los botones es el de la interfaz actual.

Configuración del modelo → Nuevo proyecto → Nombres y personajes → Cadenas de interfaz → Diálogos → Configuración de fuentes → Exportar juego

**Otros idiomas · Languages**

[简体中文](../使用说明.md) · [English](../en/guide.md) · [繁體中文](../zh-Hant/guide.md) · [日本語](../ja/guide.md) · [한국어](../ko/guide.md) · [Français](../fr/guide.md) · [Deutsch](../de/guide.md) · [Italiano](../it/guide.md) · [Português](../pt/guide.md) · [Nederlands](../nl/guide.md)

[Svenska](../sv/guide.md) · [Dansk](../da/guide.md) · [Norsk](../no/guide.md) · [Suomi](../fi/guide.md) · [Polski](../pl/guide.md) · [Čeština](../cs/guide.md) · [Română](../ro/guide.md) · [Magyar](../hu/guide.md) · [Türkçe](../tr/guide.md) · [Ελληνικά](../el/guide.md)

[Русский](../ru/guide.md) · [Українська](../uk/guide.md) · [Български](../bg/guide.md) · [Српски](../sr/guide.md) · [العربية](../ar/guide.md) · [فارسی](../fa/guide.md) · [עברית](../he/guide.md) · [اردو](../ur/guide.md) · [हिन्दी](../hi/guide.md) · [বাংলা](../bn/guide.md)

[मराठी](../mr/guide.md) · [தமிழ்](../ta/guide.md) · [తెలుగు](../te/guide.md) · [Tiếng Việt](../vi/guide.md) · [Bahasa Indonesia](../id/guide.md) · [Bahasa Melayu](../ms/guide.md) · [Filipino](../fil/guide.md) · [ไทย](../th/guide.md) · [ខ្មែរ](../km/guide.md) · [မြန်မာ](../my/guide.md)

## 1. Configuración del modelo

Inicio → Ajustes → Configuración de modelos

![Configuración del modelo](../screenshots/07-settings.png)

Elige un proveedor o una interfaz compatible personalizada, introduce la clave API y el ID del modelo, y verifica la ventana de contexto y la longitud máxima de salida. Prueba la conexión, guarda y activa la configuración.

Haz clic en «Obtener lista de modelos» para consultar en línea los modelos disponibles para tu cuenta y añadirlos al desplegable. Esta operación solo lee el catálogo de modelos y no envía contenido para traducir. En plataformas con muchos modelos, como SiliconFlow u OpenRouter, puedes obtener la lista en línea y seleccionar el que prefieras. Al elegir «Interfaz personalizada compatible con OpenAI», puedes introducir manualmente la URL base y el ID del modelo para mantener la compatibilidad con pasarelas especiales.

- **Ventana de contexto**: capacidad total real de la ventana que ofrece el servicio del modelo (1 K = 1,024 tokens, 1 M = 1,048,576 tokens); en modelos locales, introduce el valor cargado realmente.
- **Longitud máxima de salida**: número máximo de tokens de salida permitidos por solicitud (incluye el consumo de razonamiento si el proveedor lo descuenta de la cuota). Se usa como límite de generación y para el ajuste dinámico del tamaño de lote.
- El contenido de razonamiento cuenta dentro de la longitud máxima de salida; todas las funciones de traducción y revisión respetan este ajuste.

En los ajustes avanzados puedes configurar la temperatura y el modo de razonamiento. La caché explícita está desactivada por defecto y solo está disponible para ciertas combinaciones de URL de servicio y modelo. La escritura o el almacenamiento en caché pueden tener coste.

Tras cambiar de proveedor o modelo, vuelve a comprobar la capacidad y las tarifas. En configuraciones antiguas, la ventana de contexto se convierte de K a tokens. Antiguamente se usaba `1000` para indicar un límite de salida no especificado; tras actualizar, ese campo quedará en blanco y deberás rellenarlo según la capacidad real. En las configuraciones nuevas puedes introducir `1000` explícitamente.

La configuración activa se aplica a todos los proyectos. Consulta el capítulo 2 para el SDK y la carpeta de datos, el capítulo 16 para la conexión MCP y el capítulo 19 para las estadísticas de uso.

## 2. Configuración de rutas

![Configuración de rutas](../screenshots/11-paths.png)

### Ren'Py SDK

Al crear, actualizar y exportar proyectos, se busca la versión exacta del SDK que coincide con el motor del juego; si falta, se descarga automáticamente. Si no se puede obtener la versión exacta, se usa la más reciente de la misma versión principal y se avisa en el registro de la tarea. El SDK se instala siempre en `tools/` dentro de la carpeta de datos.

### Carpeta de datos

Aquí se guardan los proyectos, la configuración, los registros, las exportaciones y otros archivos. Antes de migrar, espera a que terminen las tareas, guarda una copia completa aparte y elige una carpeta vacía. No cierres el servicio durante la migración. Cambiar la ubicación externa de las copias de seguridad del juego original no mueve las copias antiguas.

Antes de actualizar el programa, exporta los paquetes de proyecto, sal del servicio en segundo plano y copia la carpeta de datos completa. Guarda aparte las copias de seguridad externas del juego. Para revertir, abre con la versión anterior la copia previa a la actualización y conserva aparte las traducciones generadas con la versión nueva.

> Antes de migrar, conserva una copia de seguridad completa fuera de las carpetas antigua y nueva, y reserva espacio adicional para todos los datos. El programa copia y verifica primero los archivos, y solo limpia la copia antigua si el cambio se completa correctamente. Actualizar el programa en sí no requiere una migración manual.

## 3. Gestión de proyectos

![Gestión de proyectos](../screenshots/01-projects.png)

Antes de reparar o actualizar un proyecto, guarda los cambios y cierra sus pestañas en todas las ventanas.

En Inicio puedes gestionar proyectos, configurar modelos y consultar el uso y los registros de la aplicación. Desde Proyectos en Inicio puedes abrir varios proyectos a la vez y trabajar en cada uno en una pestaña independiente.

Para ver dos proyectos en paralelo, arrastra la pestaña de uno de ellos fuera de la ventana o pulsa `Ctrl+Shift+M`. Pulsa `Ctrl+Shift+Alt+M` para devolver la pestaña activa a la ventana principal. Si la ventana nueva no se abre, la pestaña original permanece abierta. Al arrastrar una pestaña, esta sigue al puntero del ratón.

Los proyectos usan el modelo global de forma predeterminada. Puedes elegir otra configuración en «Modo de traducción» dentro del proyecto. Si la eliminas, elige otra antes de enviar nuevas solicitudes.

Arrastra la pestaña del proyecto a la barra de pestañas de otra ventana para moverla allí. Las ventanas secundarias se cierran automáticamente al mover o cerrar su última pestaña. Los borradores locales se guardan automáticamente. Pulsa Guardar para aplicar los cambios al proyecto. En la biblioteca, usa Borrador · Exportar para recuperar los borradores locales, incluidos los que conservaste al eliminar un proyecto. Por LAN, los borradores solo duran la sesión actual del navegador.

El paquete del proyecto guarda el trabajo de traducción, la copia de seguridad del juego original sirve para reparar o crear otro proyecto, y el juego exportado sirve para probar la traducción. No son intercambiables.

### Nuevo proyecto

![Nuevo proyecto](../screenshots/08-new-project.png)

Al crear un proyecto, elige uno de los 41 idiomas objetivo. El objetivo predeterminado sigue el idioma de la interfaz, aunque puedes cambiarlo en Preferencias. Para traducir a otro idioma, crea otro proyecto a partir del juego original.

Selecciona la carpeta raíz del juego original (la que contiene `game/`), un archivo ZIP o una copia de seguridad existente. Los paquetes de proyecto existentes se importan desde la biblioteca de proyectos. Al crear el proyecto, el programa desempaqueta `.rpa` según sea necesario, llama a unrpyc para los `.rpyc` sin código fuente, genera las plantillas de traducción con el SDK de Ren'Py y las importa en SQLite. El paquete de Windows incluye los componentes de descompilación.

Si al crear o actualizar un proyecto en segundo plano se detectan traducciones existentes, vuelve a aparecer un cuadro de confirmación.

Al crear o actualizar un proyecto, la aplicación reconoce los alias habituales de los 41 idiomas de destino. Por ejemplo, `chinese` y `schinese` indican chino simplificado. Si «Se encontraron traducciones existentes» muestra una sola traducción de destino claramente identificada, elige **Importar traducciones existentes**, **Eliminar la traducción y volver a traducir** o **Cancelar**.

Si hay varias, consulta la vista previa, marca las que quieras y pulsa **Importar traducciones seleccionadas**. Si se trata de una variante regional o un identificador desconocido, confirma antes que la traducción corresponde al idioma de destino actual. Si no hay una coincidencia clara, elige **Omitir importación**. Si faltan los comentarios con el texto original, la aplicación recupera las traducciones de los diálogos que coincidan con las plantillas del juego.

Solo se permite eliminar si se identifica con certeza la carpeta de la traducción de destino. Se elimina únicamente esa traducción de la copia del juego y se regeneran las plantillas. El juego original, los demás idiomas y las traducciones manuales del proyecto quedan intactos. No se envían solicitudes de pago automáticamente.

Corregir el idioma original detectado no cambia el idioma objetivo. Las actualizaciones de versión, reparaciones e importaciones de paquetes conservan el objetivo original del proyecto. La importación entre proyectos solo funciona entre proyectos con el mismo idioma objetivo; el chino simplificado y el tradicional no se pueden importar directamente entre sí. Si un proyecto antiguo tiene una capa de traducción no reconocida, haz primero una copia de seguridad y luego verifica el idioma de las traducciones existentes en el panel de idiomas del proyecto. Confirmar no convierte las traducciones existentes.

### Copias de seguridad del juego

«Copias de seguridad del juego» guarda los archivos originales antes del procesamiento. «Exportar paquete del proyecto» guarda el proyecto de traducción sin incluir la copia de seguridad del juego original.
Puedes activar o desactivar la copia de seguridad por separado al crear y al actualizar un proyecto. Se usa ZIP sin comprimir (ocupa aproximadamente lo mismo que el juego) y subir un ZIP requiere espacio temporal de descompresión.
La ubicación predeterminada es `backups/originals` dentro de la carpeta de datos, pero puedes elegir una carpeta externa. Cambiar la ubicación no mueve las copias externas existentes.
Cada archivo idéntico se guarda una sola vez; si la creación o actualización no termina, las copias completadas se pueden encontrar en «Sin vincular».

- En proyectos antiguos, pulsa «Añadir copia de seguridad al proyecto», elige el proyecto y proporciona la carpeta o ZIP del juego original de la misma versión.
- «Reparar proyecto» preselecciona la copia vinculada y verifica su SHA-256 antes de usarla. También puedes elegir «Crear proyecto desde copia de seguridad». Al verificar y extraer la copia se muestran los datos procesados y el tamaño total.
- Al eliminar un proyecto se conserva la copia de seguridad del juego original. Por defecto se mantienen las dos versiones históricas más recientes y las anteriores se marcan como «Historial limpiable». Antes de limpiar, revisa todos los proyectos vinculados, marca las copias y confirma la eliminación. Eliminar la copia del juego original no elimina las traducciones.
- Si falla la verificación de la copia, vuelve a proporcionar el juego original. Si el origen contiene enlaces simbólicos o uniones de directorios, conserva tu propia copia y desactiva la copia de seguridad para esa operación.

### Gestión de proyectos

Las tareas en segundo plano continúan al volver a Inicio o cerrar la pestaña de un proyecto. Antes de actualizar, renombrar o eliminar un proyecto, guarda los cambios y cierra su pestaña.

| Botón | Descripción |
|---|---|
| Abrir | Abre el proyecto en su propia pestaña o cambia a ella si ya está abierta |
| Renombrar | Cambia el nombre del proyecto sin cambiar el idioma objetivo |
| Actualizar versión | Actualiza el proyecto en el sitio cuando sale una nueva versión del juego (capítulo 12) |
| Reparar proyecto | Actualiza un proyecto antiguo con el juego original conservando los datos de traducción |
| Exportar | Exporta el paquete del proyecto (para copia o migración; usa «Importar proyecto» en otro equipo) |
| Eliminar | Elimina los datos del proyecto (no afecta al juego original) |

## 4. Nombres y personajes

![Nombres y personajes](../screenshots/02-names.png)

La traducción de nombres y el análisis de personajes usan los términos del proyecto extraídos de diálogos y de la interfaz. Solo se excluye la referencia integrada de cadenas de interfaz.

Los nombres y el análisis de personajes pueden completarse poco a poco; no es necesario terminar todos antes de traducir. Conviene definir primero los nombres de los personajes principales para reducir inconsistencias.

- **Procesar personajes por lotes**: marca los personajes deseados, pulsa «Traducir selección (N)» arriba y elige traducir y analizar, solo traducir nombres o solo analizar. La casilla del encabezado solo alterna esta página; el menú desplegable junto a ella permite «Seleccionar todo lo filtrado». Los personajes sin nombre visible no se pueden marcar. La selección se conserva al cambiar de página y se borra al modificar la búsqueda o el filtro. Pulsa «Deseleccionar» o Esc para volver al menú completo. Las acciones por lotes solo rellenan campos vacíos: se conservan los nombres traducidos existentes, la opción «Mantener nombre original» y los perfiles ya creados.

- **Borrar traducción**: borra todos los nombres traducidos de los personajes seleccionados, incluidos los introducidos manualmente y los generados por IA. El interruptor «Mantener nombre original», el análisis y las traducciones de diálogos existentes no cambian.
- **Borrar análisis**: borra los perfiles de análisis de los personajes seleccionados. Los nombres traducidos y las traducciones de diálogos existentes no cambian.

Selecciona todos los miembros de un grupo homónimo antes de borrar la traducción.

**Posible nota**　Filtra los nombres guardados para revisar explicaciones de variables. Los nombres nuevos marcados no se guardan ni se vuelven a traducir automáticamente.

**Revisión de traducciones**　En «Nombres y personajes», «Cadenas de interfaz» y «Diálogos» solo se revisan las entradas traducidas. «Resumen» muestra cuántas entradas requieren atención. Edita la traducción y guárdala. Puedes ignorar las advertencias y los avisos informativos, pero no los errores. Si cambia el original o la traducción, se repite la revisión. Selecciona las entradas y confirma «Volver a traducir con IA». Solo se genera un borrador y puede tener coste. Antes de exportar se repite la comprobación de seguridad.

### Mantener nombre original

Conserva los nombres traducidos ya introducidos. Los diálogos y cadenas vinculados cambian según este interruptor. En proyectos antiguos, confirma los vínculos en «Revisión de vínculos de nombres».

Los diálogos y cadenas de interfaz recién traducidos se vinculan a los nombres reconocibles con claridad. Al cambiar el nombre traducido o el interruptor, los textos vinculados se actualizan automáticamente. Si editas manualmente un nombre para usar un apodo en un lugar concreto, ese lugar conserva su forma independiente. Los juegos ya exportados deben volver a exportarse para ver los cambios.

Nombre traducido igual al original → Convertir configuración antigua de «Mantener nombre original»

Tras filtrar, marca solo los personajes que debas convertir y excluye los valores idénticos introducidos manualmente que quieras conservar. Al confirmar, se vaciarán esos valores idénticos, se activará «Mantener nombre original» y se vincularán las traducciones existentes en todo el proyecto.

### Revisión de vínculos de nombres

De forma predeterminada, la aplicación descarta palabras comunes en minúsculas como `you` y `woman` antes de buscar personajes con el mismo nombre. En escrituras sin distinción de mayúsculas y minúsculas, tiene en cuenta las formas de tratamiento y los límites de palabra del idioma.

De forma predeterminada, una denominación genérica que solo aparece en la traducción no activa la revisión de la línea. La aplicación usa también el texto que sigue para reconocer pronombres al inicio de una oración. Si la denominación es el nombre de un personaje, márcala como nombre propio.

Algunas descripciones, profesiones y etiquetas de medios que solo aparecen en la traducción se agrupan por personaje. Revisa los ejemplos y confirma el modo automático para revisar línea por línea. Puedes filtrar las líneas pendientes por personaje. Una traducción inequívoca permite sugerir vínculos para palabras comunes o diferencias de mayúsculas en el artículo. Comprueba la sugerencia antes de confirmarla. Los nombres conocidos que solo aparecen en la traducción se resaltan en naranja para su revisión.

Al buscar posibles nombres nuevos, la aplicación descarta las palabras gramaticales frecuentes, los gritos escritos íntegramente en mayúsculas y las etiquetas genéricas. En alemán y en escrituras sin distinción de mayúsculas y minúsculas, no se guía por las mayúsculas para detectar nombres. En «Personajes y tratamientos», distingue según el idioma de origen los nombres de profesiones de otras formas de tratamiento y etiquetas genéricas. Los pronombres y las denominaciones de grupos no cuentan como profesiones.

Desde el resumen puedes ir directamente a las entradas que requieren revisión. Si varios personajes obtienen su nombre de la misma variable, en «Personajes y tratamientos» puedes indicar qué nombre traducido usar en el texto; los personajes siguen siendo independientes.

1. En **Listos para vincular**, elige una frase a la izquierda y compara a la derecha el texto original, la traducción actual y el efecto del vínculo. Al confirmar una frase, se avanza automáticamente a la siguiente.
2. En **Requiere revisión**, consulta el motivo y el contexto. Si el nombre realmente se refiere a un personaje, pulsa **Vincular manualmente**, elige el personaje y escribe el nombre tal como aparece en la frase. Solo debes elegir la aparición si el mismo fragmento se repite. Guardar reemplaza todos los vínculos de esa frase. Para palabras comunes o apodos que no deban vincularse, pulsa **Ignorar esta frase**.
3. **Sugerencias para ignorar** agrupa entradas que la IA clasificó con alta confianza como palabras comunes, pronombres u omisiones. Márcalas y pulsa **Ignorar selección**. **Con conflictos** agrupa posibles errores de traducción o vínculos no válidos que conviene revisar antes de decidir.
4. **Otras pistas** incluye texto que no coincide con ningún personaje conocido. **Procesados** permite revisar las frases vinculadas e ignoradas; desvincular e ignorar restaura la traducción guardada.

En «Procesados», marca entradas en varias páginas y pulsa «Deshacer selección» para eliminar los vínculos y restaurar la traducción guardada sin modificar los nombres de la tabla de personajes.

En **Procesados**, filtra por **Ignorados**, selecciona frases y pulsa **Deshacer ignorar**. Si el vínculo original sigue siendo válido y el texto no ha cambiado, se restaurará. Si no había vínculo guardado, el personaje ya no es válido o el texto cambió, se conserva el texto actual y se vuelve a emparejar.

Las marcas del inicio de fila se conservan entre páginas. La casilla de la cabecera solo alterna la página actual; «Seleccionar todos los resultados filtrados» de al lado abarca todas las páginas. Antes de iniciar una revisión con IA, comprueba la cantidad a enviar, cómo se tratan los resultados existentes y el presupuesto de tokens en las opciones avanzadas. La revisión de nombres puede solo generar sugerencias o aplicar automáticamente los resultados que cumplan las condiciones. Al deshacer un lote se conservan los cambios posteriores.

- Solo generar sugerencias
- Equilibrado (recomendado) · Los resultados de alta confianza se aplican automáticamente; el resto queda como sugerencia o pendiente de confirmación manual.
- Aplicación automática · Aplica automáticamente dentro de los límites de seguridad, conservando un lote reversible.

Si falla o se interrumpe, revisa primero la tarea original en el centro de tareas. Si se puede reintentar, solo completará las entradas sin terminar del alcance original. Si no se puede confirmar el alcance, vuelve a la página original y selecciona de nuevo. Las solicitudes ya enviadas aún pueden facturarse.

## 5. Cadenas de interfaz

![Cadenas de interfaz](../screenshots/03-strings.png)

Iniciar traducción → Traducir todo lo sin traducir / Traducir filtro actual / Traducir esta página

- En la tabla, **haz clic en una traducción para abrir el editor multilínea** viendo el texto original a la vez; Intro inserta un salto de línea, y «Guardar» o Ctrl/⌘+Intro guarda. Si falla el guardado, se conserva el borrador; cancelar descarta la edición.
- **Traducción múltiple y vaciado**: las casillas de cada fila se conservan al cambiar de página. La casilla del encabezado solo alterna esta página; «Seleccionar todo lo filtrado» junto a ella cubre todas las páginas. Pulsa «Traducir selección» y confirma para traducir solo las entradas sin traducir de la selección, conservando las traducciones existentes. Para retraducir, revisa primero el alcance seleccionado, luego pulsa «Vaciar traducciones seleccionadas» y confirma.
- **Buscar y reemplazar en traducciones**: reemplaza texto literal (sensible a mayúsculas) en todas las páginas del filtro actual. Revisa primero la vista previa con el número de coincidencias, apariciones y las primeras 30 comparaciones antes de confirmar. El texto original no cambia. Si las traducciones cambian tras la vista previa, deberás previsualizar de nuevo; el reemplazo también afecta a variables y etiquetas, así que revisa bien la vista previa.
- Cada fila tiene «Traducción IA» para retraducir esa entrada y «Contexto» para ver su ubicación en el código fuente.

### Revisión de texto incrustado

La tarea de creación del proyecto muestra el progreso del análisis de texto incrustado y de la vinculación de nombres. Ambos pasos se completan en el equipo sin llamar a un modelo antes de que finalice la tarea. Tras actualizar la versión, el programa escanea automáticamente en segundo plano el texto incrustado usando reglas locales, sin llamar al modelo. Consulta el progreso en el resumen o abre **Revisión de texto incrustado** desde la página de cadenas. En proyectos antiguos o con código fuente editado manualmente, pulsa **Volver a escanear**.

Tras volver a escanear un proyecto antiguo, puedes revisar textos fijos que llegan a la interfaz a través de varios scripts, como el contenido de los SMS, las opciones de respuesta y los títulos de las listas. Antes de aplicar la extracción, comprueba que el texto se muestra en pantalla. Estos valores fijos solo se añaden a la tabla de traducción. Conserva los destinos de los saltos, los nombres de los recursos y los valores que usa la lógica del juego. El escaneo no incluye el texto de las imágenes.

1. Selecciona un texto a la izquierda y revisa a la derecha el motivo, el contexto del código fuente y el método de aplicación. Puedes filtrar por texto, archivo y tipo.
2. **Sugerencias de extracción** se pueden añadir entre páginas según el filtro. **Requiere revisión** admite gestión manual o cribado inicial con IA bajo demanda. Los textos usados solo en recursos o lógica y marcados para omitir van a **Sugerencias para omitir**. **Con riesgo** puede mezclar uso visual y lógico: revisa el código fuente. Al añadir elementos con riesgo se muestra un aviso adicional.
3. **Añadir a pendientes** y **Omitir** se guardan automáticamente. Revisa la lista en **Pendientes** o quita candidatos. Al pulsar **Aplicar extracción** se procesan todos los elementos pendientes, sin depender del filtro. Cuando termina la tarea, las nuevas entradas aparecen en la página de cadenas.
4. En **Procesados**, puedes filtrar por extraídos u omitidos, marcar elementos y pulsar **Deshacer selección** (admite selección mixta y entre páginas). Deshacer una extracción reconstruye la tabla de traducción conservando las cadenas y traducciones existentes. El mismo texto en otras ubicaciones puede seguir activo.

La coincidencia en tabla de traducción deja los scripts intactos. Las marcas de traducción en código fuente y las plantillas dinámicas solo se reescriben en la copia exportada. La revisión con IA envía los candidatos y el código relacionado tras confirmar el alcance.

## 6. Diálogos

![Diálogos](../screenshots/04-dialogue.png)

En «Iniciar traducción», elige esta página, los resultados filtrados, todo lo sin traducir o personajes concretos. Tras marcar filas, usa «Traducir selección» para traducir solo las seleccionadas sin traducir. Haz clic en una traducción para editarla manualmente y pulsa Ctrl/⌘+Intro para guardar.

Los nombres y el análisis de personajes pueden completarse poco a poco; no es necesario terminar todos antes de traducir. Conviene definir primero los nombres de los personajes principales para reducir inconsistencias.

### Modos de traducción

- Profundo · Efecto completo: rasgos de personaje + extracción de términos + guía de estilo + contexto (prioriza calidad)
- Ligero · Glosario + tabla de nombres + solo sugerencias de traducción
- Solo lote · Procesa únicamente el lote actual, sin inyectar referencias adicionales.

### Guía de estilo

Abre la guía de estilo desde «Más», escribe tus propias instrucciones o pide a la IA que la genere a partir de una muestra de diálogos. Tras guardarla, activa el interruptor de guía de estilo en «Ajuste fino» para enviarla con las solicitudes.

### Ajuste fino

- **Líneas de referencia**: configurable de 0 a 200. Con `0` no se adjuntan líneas de referencia. En traducción individual se toman hasta ese número antes y después; en lote solo se toma contexto previo al inicio del lote. Si no hay espacio suficiente, se reduce automáticamente.
- **Líneas por lote**: se ajusta automáticamente según la ventana de contexto, el límite de salida y la longitud real del texto.

- **Contexto**: muestra la etiqueta del script y las líneas vecinas para ayudar a juzgar el tono.

Al elegir «Detener tras este lote», se espera a que vuelvan las solicitudes ya enviadas y se guardan los resultados sin iniciar nuevos lotes ni reintentos. «Abortar ahora» desconecta la solicitud, pero el proveedor aún podría facturarla.

Si falla o se interrumpe, revisa primero la tarea original en el centro de tareas. Si se puede reintentar, solo completará las entradas sin terminar del alcance original. Si no se puede confirmar el alcance, vuelve a la página original y selecciona de nuevo. Las solicitudes ya enviadas aún pueden facturarse.

Si se corta el flujo de respuesta al traducir diálogos o textos de la interfaz por lotes, la aplicación reintenta la solicitud automáticamente. Hay hasta 3 intentos en total por solicitud y puede haber cargos repetidos. Si se agota el tiempo de espera de la primera respuesta o de la siguiente parte, la tarea se detiene.

## 7. Glosario

![Glosario](../screenshots/05-glossary.png)

Cuando el glosario está activo, los términos sirven como referencia para las traducciones posteriores. Modificar un término no reescribe las traducciones existentes.

- **Añadir**　El texto original (obligatorio) · Traducción · Origen del texto (Diálogos / Cadenas de interfaz / No especificado)
- **Método de alta**　AI / Manual / Importar / Revisión de nombres
- **Buscar**: búsqueda difusa por original o traducción; los encabezados «Original», «Traducción», «Método de alta» y «Fecha de creación» se pueden ordenar.
- **Edición directa de traducción**: si detectas un término mal traducido por la IA, haz clic para editarlo; se aplicará en las traducciones posteriores.
- **Eliminar**: requiere doble confirmación.

Las casillas de cada fila se conservan al cambiar de página. La casilla del encabezado solo alterna esta página; «Seleccionar todo lo filtrado» junto a ella cubre todas las páginas.

- **Vaciar traducciones seleccionadas**　Solo se borran las traducciones seleccionadas. Se conservan el texto original, el origen del texto y el método de alta.
- **Eliminar registros seleccionados**: elimina permanentemente los registros seleccionados y sus traducciones. Esta acción no se puede deshacer.

## 8. Exportar / Importar

Las cuatro páginas (Diálogos, Cadenas de interfaz, Nombres y Glosario) tienen botones de **Exportar** e **Importar** en la barra de herramientas; Diálogos, Cadenas y Nombres tienen además **Importar desde otro proyecto**.

**Exportar**: marca el contenido a exportar (cualquier combinación de las cuatro categorías, con la página actual preseleccionada), el formato y las columnas. El archivo se guarda en `exports/<nombre del proyecto>/` y puedes descargarlo o abrir la carpeta desde el diálogo:

- **Excel (.xlsx)**: una hoja por categoría, encabezado en negrita y primera fila inmovilizada.
- **Word (.docx)**: una sección y una tabla por categoría.
- **Word de traducción (.docx)**: contiene solo el texto original, una entrada por línea, sin contenido adicional; envíalo al traductor y vuelve a importarlo (ver Importar abajo).
- **Texto (.txt)**: texto plano por secciones, compatible con el Bloc de notas de Windows.
- **JSON (.json)**: datos estructurados para procesar por programa o volver a importar.

En Diálogos y Cadenas también puedes elegir «Solo resultados del filtro actual» para exportar según el filtro, personaje y búsqueda activos.

**Importar**: al elegir un archivo, se escribe de inmediato y se muestra el recuento de entradas actualizadas y no coincidentes:

- **JSON** (formato exportado por esta herramienta): coincide por texto original sin importar el orden; si varias entradas comparten el mismo original se actualizan todas, y los términos nuevos se añaden automáticamente.
- **Word de traducción**: el traductor sustituye cada línea original por su traducción y se importa por posición, en correspondencia uno a uno con las entradas de la base de datos. **El tipo de contenido y el alcance elegidos al importar deben coincidir exactamente con los de la exportación**; si el número de líneas no coincide habrá error, y las líneas idénticas al original se omiten por considerarse sin traducir. ⚠️ Elegir mal el tipo o el alcance puede desalinear las traducciones incluso si el número de líneas coincide; confírmalo antes de importar.

**Importar desde otro proyecto** (Diálogos / Cadenas / Nombres): reutiliza traducciones de otro proyecto de la misma saga o remasterización en tres pasos: elegir proyecto de origen y tipo de contenido → previsualizar grupos → confirmar importación:

- **Listos para importar**: entradas aún no traducidas en el proyecto actual, marcadas por defecto.
- **Conflictos**: ambas traducciones difieren; compara (original / traducción actual / traducción de origen) y elige «Usar origen» o «Conservar actual», con botones en lote.
- **Posibles coincidencias**: originales similares con diferencias mayores (más allá de variables o etiquetas). Muestran la similitud, **requieren siempre confirmación manual** y no se importan por defecto.
- Las entradas con traducción idéntica se omiten automáticamente. La importación es en dos pasos: si los datos del proyecto cambian tras la vista previa, deberás previsualizar de nuevo antes de confirmar.

## 9. Mapa de ramas de la trama

![Mapa de ramas de la trama](../screenshots/09-story-graph.png)

> ⚠️ **Función experimental sin verificación completa; no se garantiza su exactitud**: el mapa se genera mediante análisis estático de scripts + resúmenes de IA. Los saltos dinámicos de juegos complejos (bolsas de eventos, navegación programada, etc.) solo pueden reconstruirse estáticamente, por lo que **el resultado puede diferir de la trama real** (ramas omitidas, escenas mal emparejadas, finales erróneos). Úsalo solo como referencia al traducir.

Analiza estáticamente los scripts y organiza la trama en tarjetas de escena (título resumido por IA, miniatura, personajes presentes y color según progreso: verde = completo, amarillo = parcial, gris = sin traducir) unidas por líneas de salto.

- **Construir mapa**: análisis estático + resúmenes de IA por escena + generación de miniaturas; la primera vez tarda más. **Reconstruir** rehace todo con IA; **Actualización incremental** solo añade lo nuevo sin repetir el análisis IA.
- **Expansión progresiva**: pulsa `+` a la derecha de una tarjeta para expandir sus ramas; **Buscar** por título, resumen o etiqueta despliega la ruta más corta; **Ir al final** ubica y expande la ruta hacia un final.
- **Filtrar por archivo** (solo filtrado visual); interruptor **Saltos sin resolver** para mostrar u ocultar saltos dinámicos que el análisis estático no puede determinar.
- **Cambiar miniatura**: elige manualmente entre varios fotogramas candidatos por escena.

**Renderizado del motor (experimental)**: interruptor superior compartido con el mapa de relaciones entre personajes (activarlo en uno lo activa en ambos).

> ⚠️ **El renderizado del motor ejecuta código del juego**; actívalo solo para juegos de confianza. Juegos con inicialización muy personalizada pueden fallar o mostrar imágenes incompletas. Si falla, **muestra un error explícito** (sin reversión silenciosa); al desactivar el interruptor vuelve a la composición con Pillow sin afectar al resto de funciones.

## 10. Mapa de relaciones entre personajes

![Mapa de relaciones entre personajes](../screenshots/10-relations.png)

> ⚠️ **Función experimental sin verificación completa; no se garantiza su exactitud**: las relaciones las infiere la IA a partir de los diálogos y **pueden no coincidir con las relaciones reales del juego** (omisiones, errores o sesgos). Solo para referencia.

- **Generar mapa con IA**: la IA lee los diálogos e infiere relaciones coloreadas por categoría; admite filtrado por **facción** y líneas de **aparición conjunta**.
- **Regenerar con IA** reemplaza el resultado automático anterior pero **conserva las relaciones añadidas manualmente**.
- **Añadir relación**: permite agregar vínculos manualmente; pulsa el avatar de un personaje para abrir su ficha (retrato, líneas, lista de relaciones) y cambiar el avatar entre candidatos.
- El interruptor **Renderizado del motor (experimental)** se comparte con el mapa de trama: solo para juegos de confianza; si falla, desactívalo.

## 11. Exportar juego

Si se detecta el nombre predeterminado que se usa al dejar el campo vacío, solo se traduce ese nombre. Se respetan los nombres escritos por el jugador. Traduce el nombre predeterminado y vuelve a exportar. En partidas antiguas sin registro de la entrada, un nombre escrito igual al predeterminado también puede aparecer traducido.

- **ZIP con estructura original**　Si se completa, se reemplaza el archivo del mismo nombre.
- **Por plataforma**　Selecciona al menos una plataforma (PC / macOS / Android). Cada lote conserva los paquetes de cada plataforma.
- **Comprobaciones previas → Vista previa de exportación**　La reparación automática puede modificar traducciones y generar cargos por uso del modelo.

Durante la exportación a Android, las descargas cuentan para el progreso general. El volumen transferido aparece encima de la barra. Si se desconoce el tamaño total, solo se indica la cantidad descargada detectada, sin porcentaje. Al copiar, empaquetar y verificar los recursos del APK, se muestra la cantidad de datos procesados sobre la misma barra. Durante la firma y su verificación se muestran los segundos transcurridos.

Extrae todo el ZIP de Android e instala el APK siguiendo las instrucciones de README.txt. Al iniciar por primera vez, selecciona la carpeta o todos los archivos .rtdata a la vez. La guía de instalación y los avisos de la aplicación para seleccionar las partes usan el idioma de destino del proyecto. El selector de archivos del sistema usa el idioma del dispositivo.

![Exportar juego](../screenshots/06-export.png)

**Revisar conflictos de nombres iguales** · Se ha seleccionado → Volver a traducir con IA → Confirmar → Guardar

Solo se crea un borrador. Puede tener coste.

Corrige una por una las variables o etiquetas dañadas; de lo contrario, esas entradas conservarán el texto original al exportar. Si una traducción entra en conflicto con un término o nombre homónimo, prevalece la traducción de la entrada.

Revisión de traducciones → Nombres / Cadenas / Diálogos → Corregir traducción → Guardar

El texto original: `%dHP` · El error `HP` · Corregir traducción `%d HP`

### Método de cambio de idioma

- **Idioma objetivo por defecto**: inicia el juego la primera vez en el idioma seleccionado, sin añadir botones.
- **Botón flotante**: muestra en la esquina superior izquierda del menú principal y ajustes botones arrastrables para alternar entre original e idioma objetivo sin tocar la interfaz del juego; recuerda la posición arrastrada.
- **Botón incrustado**: añade el botón en la propia pantalla de ajustes del juego; si no se encuentra un punto donde inyectarlo, esta opción está deshabilitada.
- Si el juego ya incluye su propio menú o botón de cambio de idioma, tanto el idioma objetivo por defecto como el botón flotante quedan deshabilitados; verifica si el menú original puede cambiar a la nueva traducción.

En proyectos procedentes de macOS puedes marcar **Incluir paquete de aplicación macOS** (marcado por defecto): el archivo exportado contiene un `.app` ejecutable con doble clic; si se desmarca, solo incluye el proyecto de juego como en PC.

### Iniciar exportación

1. Rellenar las traducciones de diálogos y cadenas.
2. Escribir bloques de anulación `translate python` para nombres de personajes.
3. Añadir la asignación de fuentes para la traducción según «Configuración de fuentes».
4. Añadir la entrada de cambio de idioma según el método seleccionado.

Durante la exportación se comprueban errores de compilación. La reparación automática puede llamar al modelo, modificar traducciones u omitir texto incrustado problemático. Si sigue fallando, revisa el script correspondiente según el registro de la tarea.

Los `.rpy` generados por descompilación se eliminan automáticamente y el paquete exportado ejecuta el bytecode original del juego; los archivos de traducción los compila el motor en el primer inicio. Los proyectos creados con versiones antiguas sin esta copia llevan bytecode recompilado por el SDK, y se avisa tanto en la página de exportación como en el registro de la tarea.

**ZIP con estructura original**　El ZIP final se guarda en `exports/<nombre del proyecto>/<nombre del proyecto>-translated.zip`, listo para descomprimir y ejecutar; pulsa «Abrir carpeta de exportación» en la página para ir directamente.

Revisa primero los ejemplos del idioma objetivo y los avisos de glifos faltantes. La vista previa solo comprueba un subconjunto de caracteres; tras exportar, prueba dentro del juego los saltos de línea, la dirección de derecha a izquierda, las ligaduras, el recorte de menús y el regreso al idioma original.

## 12. Actualizar versión / Reparar proyecto

### Actualizar versión

Guarda los cambios y cierra la pestaña del proyecto. Vuelve a Inicio y busca el proyecto en Proyectos.

Elige la nueva versión del juego (carpeta o ZIP). Se conservan las traducciones, nombres, glosario y guía de estilo existentes. El texto ya traducido se hereda automáticamente según el original; solo hay que traducir el texto nuevo o modificado. Antes de actualizar se hace una copia de seguridad automática con opción de revertir.

Puedes actualizar con una versión del mismo juego para otra plataforma. Revisa el paquete del proyecto antes de compartirlo, ya que conserva los textos eliminados y sus traducciones. La traducción solo se recupera automáticamente si el original vuelve a la misma unidad de guion y capa de idioma y hay una única coincidencia.

Gestión de proyectos → Informe de actualización

### Actualización y reversión

Antes de actualizar el programa, exporta los paquetes de proyecto, sal del servicio en segundo plano y copia la carpeta de datos completa. Guarda aparte las copias de seguridad externas del juego. Para revertir, abre con la versión anterior la copia previa a la actualización y conserva aparte las traducciones generadas con la versión nueva.

Durante la instalación puedes elegir el idioma manualmente; la primera vez sigue el idioma de pantalla de Windows (o inglés si no coincide). Al actualizar se conserva la elección anterior, y la desinstalación usa el idioma de instalación. En Windows, la desinstalación conserva los datos por defecto. En desinstalación interactiva puedes confirmar eliminar los datos de la aplicación de la carpeta indicada (incluidos proyectos y copias locales). La desinstalación silenciosa conserva siempre los datos.

**Windows · v0.1.0–v0.5.16**: el desinstalador de Windows eliminaba toda la carpeta de instalación. Guarda tus datos y copias de seguridad fuera de esa carpeta.

Tras actualizar, verifica primero la carpeta de datos real en «Configuración de rutas», luego revisa las traducciones, el número de personajes y la capacidad del modelo. Si desaparecen personajes o las capas de traducción solo difieren en mayúsculas/minúsculas, conserva tanto la base original como la copia actualizada y detén las escrituras por lotes.

Al abrir por primera vez un proyecto antiguo, verifica primero el idioma objetivo y la capa de escritura. Confirmar el idioma no convierte las traducciones. Previsualiza las entradas afectadas antes de decidir si migrar, archivar o restaurar.

### Reparar proyecto

La estructura de la base de datos se migra automáticamente al abrir un proyecto, sin necesidad del juego original. Las actualizaciones normales del programa no requieren reparar. Los proyectos creados antes de v0.5.12 o sin versión registrada pueden usar un diseño de recursos antiguo, y el resumen sugerirá probarlos. Si no encuentras el juego original, puedes seguir traduciendo; exporta primero un paquete del proyecto como copia de seguridad y luego exporta el juego para probarlo. El bytecode original y la disposición de paquetes de recursos no guardados en proyectos antiguos no pueden reconstruirse desde las traducciones. Si el juego exportado funciona mal, usa preferiblemente la copia vinculada o consigue la misma versión del juego original para reparar.

También puedes pulsar «Reparar proyecto» en Gestión de proyectos o en «Acciones del proyecto» del resumen. Elige la **carpeta o ZIP del juego original** (la versión puede ser la misma); no uses un juego exportado por esta herramienta. Se conservan las traducciones, nombres, glosario y guía de estilo existentes sin crear un proyecto nuevo ni retraducir todo. La reparación y la actualización de versión comparten los mecanismos de copia de seguridad, herencia y reversión ante fallos.

## 13. Configuración de prompts

El idioma de la interfaz determina qué conjunto de prompts se utiliza. En el área de trabajo puedes previsualizar plantillas de otros idiomas, copiarlas a un borrador, importar o exportar plantillas individuales y ver el historial por idioma. Antes de guardar, verifica el idioma de edición y el alcance del proyecto. Las reglas del idioma objetivo son compartidas entre todos los idiomas de interfaz. Cambiar de idioma no traduce ni elimina automáticamente las plantillas personalizadas existentes.

`[[target_language]]` se sustituye por el idioma objetivo del proyecto y `[[target_language_rules]]` por las reglas específicas de ese idioma. En la categoría «Reglas de idioma» puedes buscar, editar, comparar o restaurar las reglas de un idioma concreto. Cambiar el idioma de la vista previa sin conexión solo afecta al ejemplo y no modifica el proyecto.

La primera vez que uses una plantilla personalizada antigua sin las variables de destino, el programa se pausará y listará los elementos faltantes. Puedes editarla, usar una copia de la plantilla integrada solo para este proyecto, confirmar seguir usándola o cancelar. Al seguir usándola, el texto antiguo se conserva intacto y las variables faltantes no se añaden automáticamente. Tras guardar tu elección, vuelve a iniciar la operación. Si la plantilla o su origen cambian, puede que debas confirmar de nuevo.

Las tareas programadas leen las reglas del proyecto al que pertenecen. Si encuentran una plantilla sin confirmar, no enviarán ninguna solicitud al modelo. Consulta el último estado en el centro de tareas, abre el proyecto correspondiente e inicia manualmente la misma operación para revisar la plantilla.

- **Plantillas de negocio**: editables directamente. Se recomienda poner primero las instrucciones fijas y el formato de salida, y al final los datos de referencia y el texto original.
- **Plantillas de protocolo**: requieren pulsar «Desbloquear edición avanzada». Si faltan variables obligatorias o marcadores fijos, corrígelos según el aviso antes de guardar.
- **Reglas de solo lectura**: incluyen la herramienta de envío por lotes, herramientas de revisión detallada, protección de marcadores de nombres y prueba de conexión. No pueden sobrescribirse al importar ni se restauran con los valores predeterminados.

Pulsa «Previsualizar solicitud» para ver los mensajes y herramientas de un ejemplo sintético. La vista previa es local, no usa texto del juego y no envía solicitudes al modelo. El volumen de entrada y el prefijo común continuo se estiman a partir de dos muestras; consulta Estadísticas de uso y la factura de tu proveedor para los aciertos de caché y costes reales. Las preguntas de seguimiento omiten las respuestas intermedias del modelo.

Antes de guardar puedes comparar tu borrador con el texto integrado, global o del proyecto. El JSON exportado incluye el borrador actual; revisa cualquier contenido personalizado. La importación verifica el ID y la versión de la plantilla. Importar o restaurar desde el historial solo reemplaza el editor; pulsa «Guardar» para aplicarlo. Cada plantilla guarda localmente las últimas 10 versiones personalizadas reemplazadas o borradas tanto a nivel global como del proyecto actual. Si otra ventana modificó la plantilla o cambió el proyecto, exporta primero tu borrador y actualiza.

- **Global (todos los proyectos)**: se aplica a todos los proyectos.
- **Este proyecto**: solo se aplica al proyecto actual y tiene prioridad sobre lo global (las entradas no sobrescritas siguen usando lo global).

### Marcadores fijos

Modificar el protocolo puede afectar al análisis y a la caché. Conserva las variables obligatorias y los marcadores fijos antes de guardar.

- `[[x]]` **Inyección pura**: inserta el valor de `x` tal cual. Si está vacío queda en blanco y el texto circundante se envía igual.
- `[[?x]]` indica un párrafo opcional. Si está vacío, desaparece todo el párrafo junto con una línea en blanco.
- `#` línea de comentario: se elimina automáticamente antes de enviarla a la IA.

Los saltos de línea usan los saltos normales de la plantilla; las etiquetas no afectan al formato. Pulsa los botones de marcador inferiores para insertarlos en la posición del cursor. Si eliminas un marcador dejará de inyectarse ese contenido; presta atención a los avisos de validación del borrador.

## 14. Registro de la aplicación

Inicio → Ajustes → Registros de la aplicación

En «Registro de la aplicación» puedes buscar registros dentro del periodo de conservación y filtrar por nivel y módulo. Haz clic en un evento de la línea de tiempo o de la lista para ver los detalles. Activa «Seguir últimos registros» para actualizar automáticamente.

El registro de la aplicación se guarda localmente por día. Por defecto se conserva 30 días y se puede ajustar en «Ajustes de registro».

Acortar el plazo eliminará permanentemente los registros caducados y no se podrá deshacer.

En «Ajustes de registro» puedes ver la carpeta de registros, exportar un paquete de diagnóstico anonimizado o activar temporalmente el registro detallado. El registro detallado se desactiva automáticamente al reiniciar el servicio y no afecta a los registros de llamadas al modelo.

Tanto la línea de tiempo del registro de la aplicación como la del registro de solicitudes admiten zoom con rueda, arrastre para desplazar y desplazamiento con Mayús. Usa las flechas para elegir un evento y pulsa «Localizar» para volver al elemento seleccionado.

## 15. Tareas programadas

Permite ejecutar tareas automáticamente a una hora determinada. El uso típico es traducir por lotes durante la franja barata del proveedor: configúralo antes de dormir y revisa el resultado al día siguiente. Créala en la barra lateral «Inicio → Flujo → Tareas programadas» con los mismos parámetros que la ejecución directa (alcance de traducción, modo de nombres, opciones de exportación, etc.) y asigna el **proyecto objetivo**: al llegar la hora, se ejecuta de forma independiente para ese proyecto, sin depender de qué proyecto esté abierto en la interfaz.

Al cambiar el nombre de un proyecto, sus tareas programadas pasan a usar el nuevo nombre y se ponen en pausa. Puedes reactivarlas después de revisarlas. Si eliminas el proyecto, sus programaciones dejan de ser válidas. Un proyecto nuevo con el mismo nombre no las hereda.

- **Cuenta atrás**: retraso en minutos, horas o días; se ejecuta una vez y se desactiva.
- **Hora exacta**: se dispara una vez a la hora indicada o **diariamente**.
- **Franja horaria**: se ejecuta automáticamente dentro de la ventana diaria HH:MM–HH:MM (admite cruzar medianoche, como 23:00–05:00). **Al terminar la ventana, cancela automáticamente las tareas en curso** (finalizando el lote actual); puede ser una sola vez o diaria.

- Si se pierde la hora o la ventana **no se recupera** (si el equipo está apagado o el servicio no corre, se omite).
- Para consultar las tareas programadas, abre el Centro de tareas desde la barra lateral de Inicio o el panel de tareas desde la barra superior del proyecto. Allí puedes revisar el progreso y los fallos y responder a las solicitudes de confirmación. Las tareas que requieren confirmación manual, como la extracción de texto incrustado, se detienen en «Esperando confirmación».
- Puedes programar 15 tipos de tareas. La detección automática de texto incrustado solo usa reglas locales, sin llamar al modelo ni pedir confirmación. Solo se verifica la copia de seguridad del juego original ya vinculada al proyecto de destino.
- Tipos de tarea admitidos: traducción por lotes de diálogos/UI, traducción de nombres y análisis de personajes por separado o en conjunto, exportación del juego, extracción de texto incrustado, reconstrucción del origen de cadenas UI, construcción de mapa de trama/relaciones, exportación de paquete de proyecto y reintento de entradas fallidas.

Las tareas programadas leen las reglas del proyecto al que pertenecen. Si encuentran una plantilla sin confirmar, no enviarán ninguna solicitud al modelo. Consulta el último estado en el centro de tareas, abre el proyecto correspondiente e inicia manualmente la misma operación para revisar la plantilla.

## 16. Conexión MCP

![Conexión MCP](../screenshots/12-mcp.png)

Actívala en la barra lateral «Ajustes → Conexión MCP». El endpoint tiene esta forma:

```
http://127.0.0.1:7861/mcp/
```

La variable de entorno `PORT` define el puerto local preferido (por defecto, 7861). MCP usa el puerto en el que escucha el servicio local. Si cambia la dirección, copia la nueva URL de MCP con un clic desde los ajustes y actualízala en los clientes externos.

Para clientes MCP genéricos: selecciona transporte Streamable HTTP y usa la URL actual que aparece en los ajustes; si definiste un token, añade el encabezado `Authorization: Bearer <token>`.

```sh
claude mcp add --transport http renpy http://127.0.0.1:7861/mcp/
```

### Alcance de herramientas

Por defecto, «Conjunto seleccionado» ofrece herramientas de flujo de alto nivel. «Completo» permite además invocar las herramientas generadas a partir de la API.

Tras cambiar el alcance, reconecta el cliente para actualizar la lista de herramientas.

`open_project(name)` → `start_translate_texts` → `wait_job(job_id)` → `waiting_input` → `answer_job` → `wait_job(job_id)`

`failed / interrupted` → `retry_failed_texts(job_id)`

`list_texts` → `update_text(content_type, item_id, translated_text, expected_revision, source_version, expected_translation, tl_language)`

### Flujo para tareas largas

1. Llama a una herramienta `start_*` → devuelve `{job_id}`;
2. Llama a `wait_job(job_id)` para esperar (por defecto hasta 60 segundos; puedes volver a esperar);
3. Si devuelve `waiting_input` (por ejemplo, confirmación de traducción integrada o revisión de texto incrustado), construye la respuesta según `question.type` y llama a `answer_job`, y luego sigue con `wait_job`;
4. `succeeded` → `result` → `path` / `download_url`

### Operaciones peligrosas y seguridad

- Eliminar proyectos, importaciones que sobrescriben datos y acciones similares requieren explícitamente `confirm=true`; de lo contrario, la herramienta rechaza la operación y explica las consecuencias.
- El endpoint MCP solo escucha en este equipo (`127.0.0.1`); el token opcional solo valida `/mcp` y **no bloquea `/api`** (la WebUI y otros procesos locales siguen pudiendo acceder directamente a la API, con el mismo nivel de confianza que sin MCP).
- Con un token configurado, las solicitudes sin el encabezado Bearer correcto devuelven 401; las solicitudes que incluyan un encabezado `Origin` de navegador se rechazan siempre (para evitar que páginas web maliciosas accedan al MCP local).

## 17. Fuentes de la aplicación

El programa no incluye fuentes integradas. Añade fuentes que admitan los caracteres del idioma traducido y cuya redistribución esté permitida.

- La lista muestra todas las fuentes del programa: nombre, formato, tamaño y ubicación. La vista previa de cada fuente del sistema usa texto de ejemplo en el idioma actual de la interfaz de la aplicación.
- **Añadir fuente**: elige archivos `.ttf`, `.otf` o `.ttc` en tu equipo (puedes elegir varios a la vez). Se guardan en la carpeta `fonts` dentro de la carpeta de datos.
- **Eliminar**: puedes eliminar las fuentes de la carpeta de datos. Si algún proyecto las usa como reemplazo, se listarán primero y se pedirá confirmación. Las fuentes de la carpeta del programa no se pueden eliminar.
- Si el navegador no puede mostrar directamente una fuente, incluida `.ttc`, se intenta generar una imagen con el motor. No se garantiza que aparezcan todos los glifos. Estas fuentes se pueden seguir usando al exportar.

Para exportar un juego debe haber al menos una fuente en el programa; si no hay ninguna, la exportación se detendrá con un aviso.

## 18. Configuración de fuentes

La configuración de fuentes del proyecto y las vistas previas de exportación con un archivo de fuente muestran el idioma objetivo y el de la interfaz, solo una vez si coinciden. Si se conoce el idioma original del juego y es distinto de ambos, la configuración de fuentes del proyecto también muestra un ejemplo en ese idioma. Las vistas previas solo muestran algunos caracteres. Revisa primero los ejemplos y los avisos de glifos faltantes; tras exportar, prueba dentro del juego los saltos de línea, la dirección de derecha a izquierda, las ligaduras, el recorte de menús y el regreso al idioma original.

Aquí decides por qué fuente reemplazar cada fuente del juego al exportar. La configuración se guarda en el proyecto y debes volver a exportar para que surta efecto.

- **Fuente de reemplazo por defecto**: por defecto, cada fuente detectada se reemplaza por esta al exportar.
- **Fuentes detectadas**: provienen de tres orígenes: fuentes integradas del motor, archivos de fuente en la carpeta del juego y fuentes dentro de paquetes del juego. Cada fila muestra la vista previa original, la opción de reemplazo y la vista previa resultante.
- Para cada fuente puedes elegir una de estas tres opciones:
- **Seguir fuente por defecto**: usa la fuente de reemplazo por defecto de arriba.
- **No reemplazar**: mantiene la fuente original del juego (útil si ya contiene los glifos necesarios).
- **Fuente específica**: usa otra fuente disponible en el programa.
- Aunque el script del juego cite la fuente con mayúsculas distintas o una barra inicial, la exportación sigue reemplazándola correctamente.

Si falta un archivo para la vista previa, la página lo indicará. Para las fuentes que el navegador no puede interpretar directamente, incluida `.ttc`, se intenta mostrar una imagen del motor sin garantizar todos los glifos. El reemplazo no se ve afectado.

## 19. Estadísticas de uso

Inicio → Ajustes → Estadísticas de uso

La actualización automática conserva la página, el orden y la posición de desplazamiento. El informe indica las tarifas que faltan cuando puede identificarlas y cuántas solicitudes afecta cada una.

Elige fechas de inicio y fin, y filtra por proyecto, proveedor, modelo, tarea o estado. Puedes ver tendencias por hora, día, mes o año, coloreadas por modelo, tipo de token o proyecto, pasando el cursor para ver el desglose. Haz clic en una barra para inspeccionar ese periodo.

La línea de tiempo de «Registro de solicitudes» cubre todos los registros conservados que cumplen los filtros. Haz clic en la línea de tiempo o en una fila de la tabla para revisar solicitud, respuesta, uso y duración en un diálogo. Activa «Seguir lo último» para actualizar automáticamente; seleccionar un elemento manualmente pausa el seguimiento.

Los registros de llamadas al modelo se guardan localmente en `app.db`. Los últimos ~500 detalles de solicitud pueden incluir texto del juego y traducciones; compártelos con precaución. Vaciar los detalles elimina las solicitudes y respuestas de todos los proyectos, pero conserva los resúmenes de uso.

La entrada se divide en entrada normal, lectura de caché y escritura de caché. Lo que no pueda atribuirse se muestra como entrada sin desglosar, y las métricas no informadas como desconocidas.

En «Configurar precios», elige la moneda e introduce los precios por millón de tokens para entrada normal, salida, lectura de caché y escritura de caché. Deja en blanco si se desconoce o escribe `0` para indicar gratuito. Las distintas monedas se resumen por separado.

Al activar la tarifación por horario, puedes elegir la hora local de la solicitud o un desplazamiento UTC fijo. Las franjas pueden cruzar la medianoche, incluyen el minuto de inicio, excluyen el de fin y no pueden superponerse. Los horarios no cubiertos usan el precio predeterminado. Si un registro histórico carece de precisión horaria para determinar el precio aplicable, se conserva el coste original.

Por defecto solo se tarifan las solicitudes enviadas tras guardar. Al marcar «Sobrescribir costes históricos» y confirmar, se recalculan con las nuevas tarifas únicamente los registros de la configuración, punto de conexión y modelo actuales que puedan tarifarse con precisión. Los registros inciertos conservan su valor original y los registros de tarifación originales se mantienen.

Tras cambiar de proveedor o URL de API, vuelve a configurar las tarifas.

**Inicio → Ajustes → Estadísticas de uso → Cuotas y presupuestos · Solo acceso local**

- **Límite compartido de solicitudes simultáneas · RPM · TPM** Todos los proyectos comparten los límites. RPM limita las solicitudes por minuto y TPM los tokens por minuto. 0 indica que no hay límite.
- **Límite de gasto diario** El aviso de presupuesto solo informa. Un presupuesto estricto bloquea las solicitudes si falta saldo, no hay tarifas o no se ha verificado el tope de facturación. Fija el límite diario por moneda y desfase UTC. El presupuesto estricto reserva antes de cada intento, incluidos los reintentos, el coste máximo de entrada y salida facturables. También bloquea solicitudes si la moneda no está cubierta o se desconoce el saldo.
- **Entrada facturable máxima por modelo (Token)** Indica el límite por solicitud verificado con el proveedor, incluidos mensajes, herramientas y caché.
- **Pendiente de comprobar → Verificar coste** Usa la factura del proveedor. Si desconoces el coste, no pongas 0. No incluyas claves ni contenido de los mensajes. Si se supera la reserva, verifica el coste en «Liquidado» antes de enviar más solicitudes.

> Tras actualizar desde v0.5.16, los detalles antiguos conservados pueden consultarse, pero no se suman a los resúmenes de uso. Para comprobar costes históricos, consulta la factura de tu proveedor.

## 20. Preferencias

**Preferencias → Servicio de red local** · Desactivado por defecto. Al activarlo, accede por HTTPS. Actívalo solo en redes de confianza. Quienes inicien sesión podrán editar proyectos, ejecutar tareas y usar los modelos de pago configurados.

El servicio local prefiere el puerto 7861 y el servicio de LAN el 7862 de forma predeterminada. Si el puerto preferido está ocupado o reservado por el sistema, el servicio elige automáticamente uno libre y muestra tanto la dirección preferida como la que está usando. La configuración se conserva. La próxima vez que se inicie, el servicio volverá a probar primero el puerto preferido. Consulta la dirección HTTPS actual en los ajustes del servicio de LAN.

Si la dirección anterior deja de funcionar al cambiar de red, comprueba la dirección IPv4 local sugerida para este equipo y haz clic en «Aplicar ajustes». Deja el campo de contraseña en blanco para conservar la contraseña actual.

- Permitir acceso por LAN → LAN IPv4 → Puerto (7862) → Contraseña de acceso (Mínimo 12 caracteres) → Aplicar ajustes
- `https://192.168.1.10:7862` · Usuario `rt` · Comprueba la huella SHA-256 del certificado autofirmado antes de iniciar sesión.
- Gestionado por variables de entorno · `RT_LAN_ENABLED=1` · `RT_LAN_HOST=192.168.1.10` · `RT_LAN_PORT=7862` · `RT_LAN_PASSWORD` (Mínimo 12 caracteres)
- **Seleccionar archivo** · ZIP / APK / XAPK / APKS / OBB / RPA
  - `localhost` + Ruta → Lectura directa sin subir archivos. Puedes seleccionar el paquete principal y sus partes juntos.
  - LAN → HTTPS

El idioma del programa sigue el del sistema por defecto. En Preferencias puedes cambiar el idioma de la interfaz, de los prompts completos y de las nuevas descripciones generadas. El objetivo de traducción predeterminado de nuevos proyectos sigue al programa, pero puedes cambiarlo en Preferencias o al crear el proyecto. Los proyectos existentes mantienen su objetivo fijo. Cambiar la interfaz no reescribe traducciones del juego, análisis históricos ni tareas en curso. Las próximas tareas programadas usarán el idioma actual del programa.

Las preferencias se guardan automáticamente. Si falla el guardado, pulsa «Reintentar guardado». Migrar la carpeta de datos sigue requiriendo confirmación aparte.

Si eres un usuario antiguo y actualizas en un sistema que no está en chino, verifica primero el idioma del programa. Las plantillas personalizadas antiguas en chino simplificado se conservan bajo chino simplificado; para seguir usándolas, vuelve a chino simplificado o cópialas al borrador del idioma actual en Configuración de prompts, revísalas y guarda.

Tras actualizar puedes elegir «Conservar configuración actual» o «Abrir asistente de configuración». Conservar la configuración no activa las copias de seguridad automáticas del juego original.

Los días de conservación del registro se ajustan en «Registro de la aplicación → Ajustes de registro».

## 21. Idiomas del proyecto

Al abrir por primera vez un proyecto antiguo, verifica primero el idioma objetivo y la capa de escritura. Confirmar el idioma no convierte las traducciones. Previsualiza las entradas afectadas antes de decidir si migrar, archivar o restaurar.

Corregir el idioma original detectado no cambia el idioma objetivo. Las actualizaciones de versión, reparaciones e importaciones de paquetes conservan el objetivo original del proyecto. La importación entre proyectos solo funciona entre proyectos con el mismo idioma objetivo; el chino simplificado y el tradicional no se pueden importar directamente entre sí. Si un proyecto antiguo tiene una capa de traducción no reconocida, haz primero una copia de seguridad y luego verifica el idioma de las traducciones existentes en el panel de idiomas del proyecto. Confirmar no convierte las traducciones existentes.

### Modo de idioma original

Detección automática → Especificado manualmente / Desconocido (conservador)

Volver a detectar solo actualiza los resultados y evidencias sin conexión; los idiomas bloqueados manualmente y las anulaciones se conservan. Antes de cambiar de modo o idioma se previsualiza siempre el impacto.

La configuración por línea prevalece sobre la anulación manual por archivo/escena, seguida del ajuste del proyecto o la detección automática local.

### Capa de escritura activa

La capa activa distingue mayúsculas de minúsculas. Las capas antiguas de solo lectura se pueden revisar y migrar, y las capas inactivas permiten previsualizar su archivado y restauración.

- Solo rellena entradas sin traducir en la capa activa, sin sobrescribir traducciones ni vínculos manuales; las entradas exclusivas de la capa origen y los archivos originales fuera de la capa objetivo se conservan en solo lectura.
- Archivar mueve únicamente las filas antiguas confirmadas de capas inactivas fuera de la tabla principal y guarda una instantánea completa de recuperación; la capa activa no se modifica y un reescaneo normal nunca archiva.
- Restaurar devuelve exactamente los ID originales, plantillas, traducciones, confirmaciones manuales y referencias vinculadas según la instantánea del lote, sin sobrescribir datos añadidos después.

## 22. Resumen del proyecto

Abre el Centro de tareas desde la barra lateral de Inicio. En un proyecto, abre el Centro de tareas desde la barra superior. La barra lateral del proyecto no incluye este acceso. Cambia el tema en la barra de pestañas. En Preferencias puedes consultar la versión y buscar actualizaciones.

Comprobación previa a traducir → Revisión de vínculos de nombres / Revisión de texto incrustado

Revisa primero nombres, glosario y estilo, y luego traduce interfaz y diálogos por lotes. Antes de exportar, comprueba fuentes, variables y etiquetas. Tras descomprimir el archivo final, prueba menús, partidas guardadas y ramas dentro del juego.

### Centro de tareas

Las tareas en segundo plano continúan al volver a Inicio o cerrar la pestaña de un proyecto.

Cuando se puede determinar a qué proyecto pertenece una tarea antigua, esta aparece en ese proyecto en modo de solo lectura. Puedes consultar los registros que no se pueden asociar a un proyecto en el Centro de tareas de Inicio.

En los pasos medibles, el estado sobre la barra de progreso general muestra la cantidad procesada y el total, por ejemplo, `12/30` o `80/200 MiB`.

El registro bajo la barra de progreso muestra las etapas, los lotes y los resultados con su hora. La aplicación rechaza las tareas nuevas y las ediciones habituales que entren en conflicto con una tarea en curso. Mientras el modelo traduce, puedes guardar traducciones a mano. Se bloquean las acciones destructivas, como borrar en bloque las traducciones afectadas. Vuelve a intentarlo cuando termine la tarea en curso.

Tras cerrar el navegador, las tareas continúan mientras el servicio en segundo plano siga ejecutándose. Vuelve a abrir la interfaz para ver el progreso. Salir del servicio interrumpirá las tareas.

Si falla o se interrumpe, revisa primero la tarea original en el centro de tareas. Si se puede reintentar, solo completará las entradas sin terminar del alcance original. Si no se puede confirmar el alcance, vuelve a la página original y selecciona de nuevo. Las solicitudes ya enviadas aún pueden facturarse.

### Estadísticas de uso

Los registros de llamadas al modelo se guardan localmente en `app.db`. Los últimos ~500 detalles de solicitud pueden incluir texto del juego y traducciones; compártelos con precaución. Vaciar los detalles elimina las solicitudes y respuestas de todos los proyectos, pero conserva los resúmenes de uso.

### Preguntas frecuentes

- **La lista de proyectos está vacía tras actualizar.** Ve primero a «Configuración de rutas» y comprueba la carpeta de datos y los discos externos. Conserva las carpetas antigua y nueva, y verifica dónde están los proyectos antiguos antes de migrar. No sobrescribas los datos originales con una carpeta vacía.
- **Hay traducciones, pero el juego exportado muestra el texto original.** En «Idiomas del proyecto», compara la capa activa con el identificador de idioma de los scripts (teniendo en cuenta mayúsculas/minúsculas), y revisa las entradas sin ubicar y los avisos de variables o etiquetas. Haz primero una copia de seguridad y previsualiza las entradas afectadas para evitar volver a pagar por traducirlas.
- **Una tarea antigua no muestra el botón de reintentar.** Cuando falta el alcance de la tarea original, el contenido del proyecto cambió o ya no quedan elementos pendientes, revisa primero los resultados guardados y vuelve a la página original para elegir las entradas que aún necesiten traducción.
