<div align="center">

<img src="../../.github/assets/logo.png" width="96" height="96" alt="Logotipo de la herramienta de traducción de juegos Ren'Py">

# Herramienta de traducción de juegos Ren'Py

**Un espacio de trabajo integral con IA para localizar novelas visuales al chino**
<br>
<sub>Desde la importación y extracción automática del juego, la traducción cuidada con perfiles de personajes y la reutilización fluida entre versiones hasta la corrección automática de errores de compilación y el empaquetado en un clic</sub>

<br>

[![Última versión](https://img.shields.io/github/v/release/yschdxm/renpy-translator?style=flat-square&color=2563eb&label=%C3%9Altima%20versi%C3%B3n)](https://github.com/yschdxm/renpy-translator/releases)
[![Descargas totales](https://img.shields.io/github/downloads/yschdxm/renpy-translator/total?style=flat-square&color=334155&label=Descargas%20totales)](https://github.com/yschdxm/renpy-translator/releases)
[![Plataformas compatibles](https://img.shields.io/badge/Plataformas%20compatibles-Windows%20%7C%20macOS%20%7C%20Linux-334155?style=flat-square)](https://github.com/yschdxm/renpy-translator/releases)
[![Motor Ren'Py](https://img.shields.io/badge/Ren'Py-7.x%20%7C%208.x-334155?style=flat-square)](https://www.renpy.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-334155?style=flat-square)](../../LICENSE)
[![Afdian](https://img.shields.io/badge/Afdian-Apoya%20el%20desarrollo-784bd1?style=flat-square&logo=afdian&logoColor=white)](https://ifdian.net/a/yschdxm)
[![Patreon](https://img.shields.io/badge/Patreon-FF424D?style=flat-square&logo=patreon&logoColor=white)](https://www.patreon.com/c/yschdxm)

<br>

[Problemas que resuelve](#por-qué-hace-falta) · [Funciones principales](#resumen-de-funciones-principales) · [Flujo de localización al chino](#completa-la-localización-al-chino-en-cinco-pasos) · [Descarga rápida](#inicio-rápido) · [Guía de uso completa](guide.md) · [Desarrollo y arquitectura](#desarrollo-y-arquitectura-técnica) · [Apoya el desarrollo](#-apoya-el-desarrollo)

<br>

[简体中文](../../README.md) · [English](../en/README.md) · [繁體中文](../zh-Hant/README.md) · [日本語](../ja/README.md) · [한국어](../ko/README.md) · [Español](../es/README.md) · [Français](../fr/README.md) · [Deutsch](../de/README.md) · [Italiano](../it/README.md) · [Português](../pt/README.md) · [Nederlands](../nl/README.md)

[Svenska](../sv/README.md) · [Dansk](../da/README.md) · [Norsk](../no/README.md) · [Suomi](../fi/README.md) · [Polski](../pl/README.md) · [Čeština](../cs/README.md) · [Română](../ro/README.md) · [Magyar](../hu/README.md) · [Türkçe](../tr/README.md) · [Ελληνικά](../el/README.md)

[Русский](../ru/README.md) · [Українська](../uk/README.md) · [Български](../bg/README.md) · [Српски](../sr/README.md) · [العربية](../ar/README.md) · [فارسی](../fa/README.md) · [עברית](../he/README.md) · [اردو](../ur/README.md) · [हिन्दी](../hi/README.md) · [বাংলা](../bn/README.md)

[मराठी](../mr/README.md) · [தமிழ்](../ta/README.md) · [తెలుగు](../te/README.md) · [Tiếng Việt](../vi/README.md) · [Bahasa Indonesia](../id/README.md) · [Bahasa Melayu](../ms/README.md) · [Filipino](../fil/README.md) · [ไทย](../th/README.md) · [ខ្មែរ](../km/README.md) · [မြန်မာ](../my/README.md)

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../../.github/assets/hero-showcase-dark.webp">
  <source media="(prefers-color-scheme: light)" srcset="../../.github/assets/hero-showcase.webp">
  <img src="../../.github/assets/hero-showcase.webp" alt="Animación de presentación de la herramienta de traducción de juegos Ren'Py" width="100%">
</picture>

</div>

**Importación**　PC ZIP · macOS .app ZIP · Android APK (+ OBB / Split APK / RPA) · XAPK · APKS · ZIP (ZIP / APK + RPA)

**Exportación**　PC ZIP (Windows + Linux) · macOS .app ZIP · Android APK (Experimental)

Extrae todo el ZIP de Android e instala el APK siguiendo las instrucciones de README.txt. Al iniciar por primera vez, selecciona la carpeta o todos los archivos .rtdata a la vez. La guía de instalación y los avisos de la aplicación para seleccionar las partes usan el idioma de destino del proyecto. El selector de archivos del sistema usa el idioma del dispositivo.

- **ZIP con estructura original**　Si se completa, se reemplaza el archivo del mismo nombre.
- **Por plataforma**　Cada lote conserva los paquetes de cada plataforma.

<br>

## Por qué hace falta

Al localizar al chino una novela visual de Ren'Py con el método tradicional, a menudo el 80 % del esfuerzo se va en **errores de extracción, traducciones automáticas que rompen la inmersión, trabajo repetido tras las actualizaciones y cierres inesperados al exportar**. Esta herramienta rediseña todo el flujo en torno a esos problemas reales.

| Las pesadillas de la localización tradicional de Ren'Py al chino | La solución de la herramienta de traducción de juegos Ren'Py |
| :--- | :--- |
| **El infierno de la extracción y del entorno**<br>Archivos empaquetados en `.rpa`, archivos `.rpyc` sin código fuente y versiones incompatibles del SDK de Ren'Py 7.x y 8.x | **Crea un proyecto en un clic eligiendo una carpeta o arrastrando un zip**. Detecta la versión del motor, prioriza la descarga del SDK que corresponda y extrae y descompila automáticamente. Está lista para usar. |
| **Traducción automática incoherente que rompe la inmersión**<br>Nombres traducidos de forma arbitraria, términos propios que cambian de una escena a otra y personajes que hablan todos igual | **Traducción cuidada con IA y contexto**. Una sola llamada traduce nombres y crea perfiles de personalidad y muletillas. El glosario se enriquece automáticamente y se incorpora con precisión en cada lote para ahorrar tokens. |
| **Textos sin traducir y fallos del motor al exportar**<br>Quedan botones sin traducir si el código fuente no los envuelve en `_()`, los signos `%` sin escapar provocan errores y las fuentes inglesas fijadas en el código muestran cuadrados. | **Detección de texto incrustado y corrección automática al compilar el paquete**. Busca localmente texto incrustado en el código fuente, ofrece revisión opcional con IA, escapa automáticamente los signos `%` sueltos y sustituye las fuentes para las traducciones. Al exportar, usa el SDK para validar e intentar corregir errores de compilación. |
| **Una actualización del juego echa por tierra toda la localización**<br>Cuando el autor publica otra versión, cuesta trasladar y alinear decenas de miles de traducciones anteriores. | **Actualiza la versión en el mismo lugar con un clic**. Reutiliza las traducciones existentes cuando coincide exactamente el original, usa coincidencias aproximadas para rellenar frases con cambios menores y genera una tabla para revisarlas. Si la actualización falla o se cancela, restaura automáticamente la versión anterior. |
| **Traducir miles de líneas en lote agota, y cerrar la ventana interrumpe el trabajo**<br>Cerrar la interfaz corta la tarea, nadie está pendiente de la API a mitad de precio de madrugada y cuesta delegar el trabajo a un asistente de IA. | **Tres interfaces con servicio persistente, tareas programadas y conexión directa por MCP**. La bandeja, el escritorio y la WebUI funcionan con un servicio independiente en segundo plano. Puedes programar lotes que crucen la medianoche y conectar Claude Code o Cursor para que operen directamente. |

---

## Resumen de funciones principales

Al crear un proyecto puedes elegir entre 41 destinos de traducción, incluidos el chino simplificado y el tradicional. Cada proyecto tiene un único destino fijo. Puedes crear varias traducciones del mismo juego a partir de la copia de seguridad del original. La interfaz puede seguir el idioma del sistema o cambiarse manualmente. Los prompts cargan las reglas según el idioma de la interfaz y el destino del proyecto. Las plantillas personalizadas anteriores se pueden conservar tras revisarlas la primera vez que se usen.

<div align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../.github/assets/bento-features-dark.png">
    <source media="(prefers-color-scheme: light)" srcset="../../.github/assets/bento-features.png">
    <img src="../../.github/assets/bento-features.png" alt="Las cinco funciones principales de un vistazo" width="100%">
  </picture>
</div>

<br>

### Mapa de ramas de la trama y mapa de relaciones entre personajes (experimentales)

Además del flujo principal de traducción y exportación, incluye dos vistas auxiliares para novelas visuales grandes.

- **Mapa de ramas de la trama**. Analiza estáticamente los guiones del juego, incluidas las opciones de menú, los saltos, las llamadas y la reconstrucción estática de saltos dinámicos. La IA resume cada escena. Las tarjetas muestran miniaturas y colores según el progreso de traducción (`verde=completa` / `amarillo=parcial` / `gris=sin traducir`). Puedes saltar a los finales, desplegar automáticamente las rutas que coinciden con una búsqueda, filtrar por archivo y aplicar actualizaciones incrementales.
- **Mapa de relaciones entre personajes**. La IA lee todos los diálogos e infiere facciones y relaciones. Puedes filtrar por facción, mostrar u ocultar conexiones entre personajes que aparecen juntos y añadir, eliminar o editar relaciones a mano. Un nuevo cálculo con IA conserva las relaciones manuales. Las tarjetas muestran retratos de los personajes y listas de relaciones.
- **Renderizado con el motor (experimental)**. De forma predeterminada, Pillow compone las miniaturas y los retratos. Al habilitarlo se ejecuta código del juego, así que úsalo solo con juegos de confianza. La aplicación usa el motor Ren'Py del propio juego para reproducir y renderizar las escenas en un entorno aislado. Admite animaciones ATL reales, retratos por capas con layeredimage e ilustraciones CG.

> [!WARNING]
> **Sobre las funciones experimentales**. El mapa de la trama combina el análisis estático de los guiones con resúmenes de IA, y el mapa de relaciones se infiere por IA a partir del diálogo. **Estas funciones no se han validado por completo y no se puede garantizar que reflejen fielmente la trama ni las relaciones reales del juego**. Son vistas de referencia y no afectan al flujo principal de traducción y exportación.
> El renderizado con el motor es especialmente experimental. En juegos con una inicialización muy personalizada, el renderizado puede fallar o quedar incompleto. Si falla, se muestra un error explícito y no se cambia de motor de forma silenciosa. Puedes desactivarlo en cualquier momento para volver a la composición con Pillow.

<details>
<summary><b>📋 Despliega la lista completa de funciones (gestión de proyectos, revisión de traducciones, modelos de IA y diagnóstico de tareas)</b></summary>

<br>

- **Gestión de proyectos**
  - Desde Proyectos en Inicio puedes abrir varios proyectos a la vez y trabajar en cada uno en una pestaña independiente. Para ver dos proyectos en paralelo, arrastra la pestaña de uno de ellos fuera de la ventana o pulsa `Ctrl+Shift+M`. Pulsa `Ctrl+Shift+Alt+M` para devolver la pestaña activa a la ventana principal.
  - Los proyectos usan el modelo global de forma predeterminada. Puedes elegir otra configuración en «Modo de traducción» dentro del proyecto. Si la eliminas, elige otra antes de enviar nuevas solicitudes.
  - Arrastra la pestaña del proyecto a la barra de pestañas de otra ventana para moverla allí. Las ventanas secundarias se cierran automáticamente al mover o cerrar su última pestaña. Los borradores locales se guardan automáticamente. Pulsa Guardar para aplicar los cambios al proyecto.
  - Antes de actualizar, renombrar o eliminar un proyecto, guarda los cambios y cierra su pestaña.
  - Crea un proyecto en un clic desde una carpeta de juego o un zip, extrae automáticamente los archivos `.rpa` y descompila los `.rpyc`. Solo los juegos que traen únicamente rpyc requieren `unrpyc`.
  - Detecta automáticamente Ren'Py 8.x o 7.x y selecciona el SDK de la versión exacta. Lo descarga si falta. Si la versión exacta no está disponible, utiliza otra de la misma versión principal y lo indica en el registro.
  - Detecta si el juego ya incluye una traducción al idioma de destino y muestra un aviso con opciones para evitar una importación duplicada con las plantillas del SDK.
  - Exporta e importa proyectos completos y reutiliza traducciones entre proyectos con el mismo idioma de destino comparando el texto original. Los conflictos se comparan uno a uno.
- **Traducción de nombres y análisis de personajes**
  - Extrae automáticamente las definiciones de personajes, incluidos `DynamicCharacter` y los marcadores de los nombres que el jugador puede cambiar.
  - Si se detecta el nombre predeterminado que se usa al dejar el campo vacío, solo se traduce ese nombre. Se respetan los nombres escritos por el jugador.
  - Una sola llamada a la IA traduce los nombres y analiza la personalidad, el estilo de habla y las sugerencias de traducción. Los diálogos demasiado largos se dividen automáticamente y el tamaño de cada lote se calcula según la ventana de contexto del modelo.
- **Traducción y revisión de cadenas y diálogos**
  - Búsqueda, filtros por estado (todos, sin traducir, traducidos o con errores), paginación, ordenación y filtros por personaje.
  - Editor multilínea para pulir traducciones, vista previa del alcance filtrado y reemplazos en lote. Puedes vaciar traducciones de varias filas o de una sola con un clic para devolverlas al estado sin traducir.
  - Traduce una entrada, las marcadas, la página actual, todas las pendientes, el filtro actual o los personajes elegidos, entre otros alcances. Confirma el alcance antes de empezar y detén la traducción cuando quieras.
  - Cambia en un clic entre tres modos de traducción (profundo con todas las funciones, ligero con términos, nombres y sugerencias y exclusivamente por lotes) y ajusta cinco opciones de contexto.
  - Escribe una guía de estilo a mano o deja que la IA la genere a partir de una muestra de diálogos. Puedes añadir, editar y eliminar términos del glosario en la interfaz, ver el origen del texto y filtrarlos por método de alta.
  - Al extraer texto incrustado, puedes rastrear los textos fijos que se pasan a la interfaz para mostrarlos y revisarlos en su contexto en el código fuente. Cuando los confirmas, se añaden a la tabla de traducción.
- **Exportación del juego**
  - Rellena en un clic las traducciones de diálogos y cadenas, escribe bloques de sobrescritura de nombres `translate python` e incorpora fuentes para la traducción, incluido `font_replacement_map`, y un acceso al selector de idioma.
  - Gestiona automáticamente las particularidades del formato `%` de Ren'Py. Escapa los signos `%` sueltos y conserva `strftime` y `%(name)s`.
  - Elimina automáticamente los archivos `.rpy` generados por la descompilación para que el paquete exportado use el bytecode original del juego. Si un proyecto antiguo carece de copia de seguridad, el paquete exportado incluye bytecode recompilado por el SDK y se avisa en la página de exportación y en el registro de la tarea.
- **Configuración de modelos de IA**
  - Admite interfaces compatibles con OpenAI y protocolos como Anthropic Messages (DeepSeek, GPT, Claude, OpenRouter, OpenCode Go, entre otros). Cambia de configuración en cualquier momento con efecto inmediato y sin interrumpir la tarea actual. Incluye la opción Probar conexión.
  - Control de razonamiento de tres estados (seguir el valor predeterminado, activar o desactivar), compatible con parámetros thinking del mismo formato en DeepSeek V4, GLM y Doubao, entre otros. Si la temperatura se deja en blanco, no se envía.
  - Para OpenCode Go (`opencode.ai`), añade automáticamente la cabecera de sesión estable `x-opencode-session`.
  - En Preferencias puedes abrir «Acerca de» y buscar actualizaciones en GitHub Releases. La aplicación también puede buscarlas automáticamente en segundo plano al iniciarse.
- **Sistema de tareas y diagnóstico**
  - Las tareas largas se guardan en segundo plano con registros SSE en directo. Abre el Centro de tareas desde la barra lateral de Inicio y cambia el tema en la barra de pestañas. Los proyectos tienen un panel de tareas, una barra de estado y un indicador de actividad. Al recargar o reiniciar, se restablece la conexión y se reproducen automáticamente los eventos.
  - Las tareas en segundo plano continúan al volver a Inicio o cerrar la pestaña de un proyecto.
  - El registro bajo la barra de progreso muestra las etapas, los lotes y los resultados con su hora. La aplicación rechaza las tareas nuevas y las ediciones habituales que entren en conflicto con una tarea en curso. Mientras el modelo traduce, puedes guardar traducciones a mano. Se bloquean las acciones destructivas, como borrar en bloque las traducciones afectadas. Vuelve a intentarlo cuando termine la tarea en curso.
  - Puedes programar 15 tipos de tareas. La detección automática de texto incrustado solo usa reglas locales, sin llamar al modelo ni pedir confirmación. Solo se verifica la copia de seguridad del juego original ya vinculada al proyecto de destino.
  - Las tareas interactivas pueden quedar en pausa esperando confirmación, por ejemplo, al detectar una traducción existente o revisar texto incrustado. Al recargar la página, el diálogo vuelve a abrirse.
  - Puedes detener una traducción al terminar el lote o abortarla de inmediato. Los reintentos solo completan entradas pendientes dentro del alcance verificable de la tarea original.
  - Si se corta el flujo de respuesta al traducir diálogos o textos de la interfaz por lotes, la aplicación reintenta la solicitud automáticamente. Hay hasta 3 intentos en total por solicitud y puede haber cargos repetidos. Si se agota el tiempo de espera de la primera respuesta o de la siguiente parte, la tarea se detiene.
  - Las estadísticas de uso muestran tendencias por modelo, tipo de token y proyecto. Admiten tarifas por franja horaria y recálculo de costes históricos. Los detalles se consultan en el registro de solicitudes. El registro de la aplicación se puede filtrar por palabra clave, nivel y módulo y se conserva 30 días de forma predeterminada.
  - **Inicio → Ajustes → Estadísticas de uso → Cuotas y presupuestos · Solo acceso local** El aviso de presupuesto solo informa. Un presupuesto estricto bloquea las solicitudes si falta saldo, no hay tarifas o no se ha verificado el tope de facturación.

</details>

---

## Completa la localización al chino en cinco pasos

<div align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../.github/assets/workflow-pipeline-dark.png">
    <source media="(prefers-color-scheme: light)" srcset="../../.github/assets/workflow-pipeline.png">
    <img src="../../.github/assets/workflow-pipeline.png" alt="Flujo totalmente automatizado de localización al chino en cinco pasos" width="100%">
  </picture>
</div>

<br>

> [!TIP]
> Para una visita detallada de la interfaz, el ajuste de parámetros, la revisión de texto incrustado y la configuración de clientes MCP, consulta la [**Guía de uso**](guide.md) ilustrada y completa.

---

## Inicio rápido

### 1. Descarga e instalación

Ve a la [**página Releases**](https://github.com/yschdxm/renpy-translator/releases) y descarga el instalador o la versión portátil para tu sistema.

| Plataforma | Formato recomendado | Descripción |
| :--- | :--- | :--- |
| **Windows** | `*-setup-*-windows.exe` / `*-portable.zip` | El instalador no requiere permisos de administrador e incluye el entorno de descompilación. La versión portátil se usa directamente tras extraerla. |
| **macOS** | `*.dmg` | Paquete nativo `.app` (consulta la arquitectura en el paquete publicado) |
| **Linux** | `.deb` / `.rpm` / `.AppImage` / `.tar.gz` | Disponible para `x86_64` y `ARM64` |

### 2. Primeros pasos

En Inicio puedes gestionar proyectos, configurar modelos y consultar el uso y los registros de la aplicación.

1. **Inicia la aplicación**. Al ejecutarla, permanece en la bandeja del sistema. Haz clic derecho en su icono para elegir «Abrir interfaz», «Abrir en el navegador» o «Detener servicio». La dirección predeterminada de la WebUI es `http://localhost:7861`. **Preferencias → Servicio de red local** · Desactivado por defecto. Al activarlo, accede por HTTPS.
   El servicio local prefiere el puerto 7861 y el servicio de LAN el 7862 de forma predeterminada. Si el puerto preferido está ocupado o reservado por el sistema, el servicio elige automáticamente uno libre y muestra tanto la dirección preferida como la que está usando. La configuración se conserva. La próxima vez que se inicie, el servicio volverá a probar primero el puerto preferido.
   Consulta la dirección HTTPS actual en los ajustes del servicio de LAN. MCP usa el puerto en el que escucha el servicio local. Si cambia la dirección, copia la nueva URL de MCP con un clic desde los ajustes y actualízala en los clientes externos.
2. **Configura el modelo de IA**. En Configuración del modelo añade un proveedor o una interfaz personalizada compatible con OpenAI (DeepSeek, Claude, GPT, OpenRouter, OpenCode Go, entre otros), comprueba la ventana de contexto y la longitud máxima de salida, pulsa Probar conexión y luego guarda y activa la configuración.
3. **Importa el juego y empieza a traducir**. En Gestión de proyectos, selecciona la carpeta del juego, arrastra un archivo `.zip` o usa una copia de seguridad del original y elige el idioma de destino. Al crear el proyecto se descarga el SDK de Ren'Py correspondiente si hace falta. También puedes descargarlo antes desde Configuración de rutas.

<details>
<summary><b>📁 Migración de la carpeta de datos y dependencias para descompilar juegos con solo rpyc</b></summary>

<br>

#### Carpeta de datos
- **Versión portátil**. Si no hay una ruta personalizada y se puede escribir en la carpeta, los datos se guardan de forma predeterminada junto al ejecutable. Antes de actualizar, comprueba la ruta efectiva, detén el servicio y guarda una copia completa aparte.
- **Versión instalada**. El asistente de Windows usa `%LOCALAPPDATA%\renpy-translator` de forma predeterminada. Puedes cambiarlo en el asistente o en Configuración de rutas → Carpeta de datos dentro de la aplicación. Antes de migrar desde la aplicación, guarda una copia fuera de la carpeta nueva, la antigua y la de instalación. Al volver a ejecutar el instalador, este detecta la versión instalada y permite **actualizar en la misma ruta** conservando la carpeta de datos, o realizar una instalación nueva. Puedes elegir el idioma del instalador. La primera vez se propone el idioma de Windows o, si no está disponible, el inglés. Las actualizaciones proponen la última selección y el desinstalador usa el idioma de instalación. En Windows, la desinstalación conserva los datos de forma predeterminada. En modo interactivo, puedes confirmar la eliminación de los datos de la aplicación en la carpeta indicada, incluidos los proyectos y las copias de seguridad locales. La desinstalación silenciosa siempre conserva los datos.

#### Dependencias de descompilación (solo para juegos con rpyc y sin código fuente)
- El instalador de Windows y el ZIP portátil incluyen `unrpyc` y `python-embed`. Solo se usan si se detectan archivos `.rpyc` sin el código fuente correspondiente.
- En desarrollo o en versiones portátiles antiguas de Windows a las que les falten componentes, descarga el código fuente de [unrpyc v2.0.4](https://github.com/CensoredUsername/unrpyc/releases/tag/v2.0.4), extráelo y renombra la carpeta a `tools/unrpyc/`. En el entorno empaquetado, extrae también [python-3.12-embed-amd64.zip](https://www.python.org/ftp/python/3.12.10/python-3.12.10-embed-amd64.zip) en `tools/python-embed/`. Si falta la configuración y el juego solo trae archivos rpyc, la creación del proyecto indica cómo instalar los componentes.

</details>

---

## Desarrollo y arquitectura técnica

Antes de contribuir, lee la [guía de desarrollo](../../CONTRIBUTING.md). Abarca el arranque aislado, la función de cada carpeta, el [frontend y la interfaz](../../contributing/ui.md), la [matriz de pruebas](../../contributing/testing.md) y las [confirmaciones de cambios y publicaciones](../../contributing/delivery.md).

**Tecnologías**. Backend con `FastAPI + SSE + SQLite (Python 3.12)`, frontend con `Vue 3 + TypeScript + Naive UI + Pinia` y tres interfaces (bandeja del sistema, ventana de escritorio y WebUI en el navegador) con `pywebview + pystray`.

<details>
<summary><b>🛠️ Ejecutar desde el código fuente y hacer pruebas</b></summary>

<br>

```bash
git clone https://github.com/yschdxm/renpy-translator.git
cd renpy-translator
uv sync
cd web && npm ci && npm run build && cd ..
uv run python run.py
```

**Modos de ejecución** (la WebUI usa `http://localhost:7861` por defecto, configurable mediante la variable de entorno `PORT`. Tras modificar el frontend, vuelve a entrar en `web/` y ejecuta `npm run build`).

```bash
uv run python run.py              # Modo de bandeja (predeterminado, abre automáticamente la interfaz e incluye una consola de registro en desarrollo)
uv run python run.py --mode gui   # Solo ventana de escritorio (al cerrarla sale la interfaz y el servicio sigue en segundo plano)
uv run python run.py --mode web   # Abrir solo el navegador
uv run python run.py --mode server # Servicio en primer plano (para depuración)
uv run python run.py --mode stop  # Detener el servicio en segundo plano
```

**Ejecutar las pruebas**

```bash
uv run --locked python -m pytest -q
npm --prefix web run test:coverage
npm --prefix web run build
uv run --locked python scripts/smoke.py --layout
```

</details>

<details>
<summary><b>📦 Empaquetado multiplataforma y publicación mediante CI</b></summary>

<br>

PyInstaller no admite la compilación cruzada. GitHub Actions (`.github/workflows/build.yml`) genera automáticamente los paquetes de la matriz de plataformas al enviar una etiqueta `v*` o al iniciar el flujo manualmente.

```text
renpy-translator-setup-<ver>-windows.exe          Instalador de Windows (Inno Setup)
renpy-translator-<ver>-windows-portable.zip       Windows sin instalador
renpy-translator-<ver>-macos.dmg                  macOS (paquete .app cuya arquitectura figura en el paquete publicado)
renpy-translator-<ver>-linux-amd64.deb            Debian / Ubuntu（x86_64）
renpy-translator-<ver>-linux-arm64.deb            Debian / Ubuntu（ARM64）
renpy-translator-<ver>-linux-amd64.rpm            Fedora / RHEL / openSUSE（x86_64）
renpy-translator-<ver>-linux-arm64.rpm            Fedora / RHEL / openSUSE（ARM64）
renpy-translator-<ver>-linux-x86_64.AppImage      Linux universal sin instalador (x86_64)
renpy-translator-<ver>-linux-aarch64.AppImage     Linux universal sin instalador (ARM64)
renpy-translator-<ver>-linux-amd64.tar.gz         Linux portátil (x86_64)
renpy-translator-<ver>-linux-arm64.tar.gz         Linux portátil (ARM64)
```

> La versión se toma automáticamente de la etiqueta (por ejemplo, enviar `v0.3.0` da `0.3.0`). Las compilaciones de prueba iniciadas manualmente usan `dev` como marcador.

**Compilación local (Windows)**

Prepara `staging/tools/unrpyc` y `staging/tools/python-embed` en un espacio de compilación limpio. No empaquetes desde una carpeta portátil con proyectos, configuración o registros de usuario. Genera primero el instalador y añade después los componentes de análisis al ZIP portátil. Consulta el [flujo de compilación](../../.github/workflows/build.yml) para preparar todas las dependencias y seguir los pasos de cada plataforma.

```powershell
npm --prefix web run build
uv run --locked python installer/make_icon.py
uv run --locked python -m PyInstaller renpy-translator.spec
ISCC.exe installer\renpy-translator.iss
Copy-Item -LiteralPath staging\tools -Destination dist\renpy-translator\tools -Recurse -ErrorAction Stop
Compress-Archive -Path dist\renpy-translator -DestinationPath dist\renpy-translator-dev-windows-portable.zip
uv run --locked python scripts/smoke.py --portable-zip dist/renpy-translator-dev-windows-portable.zip --layout
```

**Dependencias de la ventana de escritorio en Linux**. `python3-gi gir1.2-webkit2-4.1 gir1.2-appindicator3-0.1` (los paquetes `.deb` y `.rpm` las declaran para instalarlas automáticamente. Si faltan, puedes usar el servicio en primer plano y el navegador).

</details>

<details>
<summary><b>🏗️ Diseño principal, árbol de carpetas y esquema de la base de datos</b></summary>

<br>

#### Diseño principal
- **Frontend y backend separados** · FastAPI REST + SSE. Cada ventana usa una conexión SSE para mostrar el progreso y la respuesta del modelo en tiempo real. Al reconectarse, se recuperan los eventos guardados sin reenviar solicitudes al modelo.
- **Servicio persistente en la bandeja**. El servicio, la ventana de escritorio y el navegador funcionan en procesos independientes. Las tareas siguen ejecutándose en segundo plano aunque cierres todas las interfaces.
- **Persistencia de tareas**. Las tareas y los flujos de eventos se guardan en `data/app.db`. Al recargar y reconectar, se reproducen automáticamente. Las tareas incompatibles no pueden ejecutarse a la vez. Los estados de cancelación se normalizan para que `cancelled` no se marque por error como `failed`.
- **Aislamiento con SQLite**. Cada proyecto tiene su propio `project.db`. Se usa el modo WAL y un bloqueo reentrante por instancia para serializar las lecturas y escrituras concurrentes. Las traducciones se guardan una a una.
- **Diagnóstico de errores**. La interfaz muestra los errores y el registro de la aplicación guarda contexto con los datos sensibles ocultos. Puedes exportar un paquete de diagnóstico si lo necesitas.
- **Resolución de la carpeta raíz de datos**. Prioridades de `rt_home`: `RT_HOME` → puntero de la plataforma → puntero junto al programa → carpeta portátil con permiso de escritura o carpeta de datos de la plataforma.

#### Estructura del proyecto

```text
renpy-translator/
├── run.py                     # Punto de entrada común (tray/gui/web/server/stop)
├── renpy-translator.spec      # Configuración de empaquetado con PyInstaller (incluye comentarios sobre la lista de carga diferida)
├── installer/                 # Script de Inno, spec de RPM, desktop y generación de iconos
├── .github/workflows/         # Compilación multiplataforma de CI (las pruebas de humo incluyen la comprobación health/deep de dependencias de carga diferida)
├── tests/                     # Pruebas con pytest (corrección en la exportación, reintentos por lotes y comprobaciones previas a la migración)
├── server/                    # Backend FastAPI
│   ├── app.py / state.py / appdb.py / deps.py / errors.py / version.py
│   ├── jobs/                  # Historial, progreso, confirmaciones, cancelación y exclusión mutua
│   ├── mcp_service/           # Capa de integración MCP (Streamable HTTP @ /mcp y conjuntos de herramientas seleccionado y completo)
│   └── api/                   # Rutas REST (session/projects/texts/names/embedded/export/configs/graph/scheduled/mcp/jobs/logs/system)
├── web/                       # Frontend Vue 3 + Vite + TS + Naive UI
│   └── src/{api,stores,pages,components,composables}/
├── src/                       # Núcleo de lógica pura, independiente de la interfaz
│   ├── db/                    # Base de datos de proyectos (tablas básicas y repositorios de contenido, personajes, términos, texto incrustado, actualizaciones, mapas, etc.)
│   ├── database.py            # Fachada del paquete db (from db import ProjectDatabase)
│   ├── translator.py          # Fachada de traducción con IA (lotes, entradas individuales, nombres y análisis)
│   ├── llm_client.py          # Cliente compatible con OpenAI (reintentos y clasificación de errores)
│   ├── prompts.py / prompt_data.py   # Plantillas de prompts y datos de referencia estáticos
│   ├── token_budget.py        # Cálculo unificado del presupuesto de tokens (lotes, contexto y límite de salida)
│   ├── translation_service.py # Orquestación de la traducción (división en lotes, contexto y persistencia en la base de datos)
│   ├── renpy_parser.py / rpa_extractor.py / rpyc_decompiler.py / tl_parser.py
│   ├── flow_parser.py         # Análisis estático del flujo narrativo (ramas, escenas y reconstrucción de saltos dinámicos, experimental)
│   ├── scene_builder.py / scene_composer.py   # Construcción del mapa narrativo y composición de miniaturas de escenas con Pillow
│   ├── render_sandbox.py      # Entorno aislado de renderizado con el motor Ren'Py (especialmente experimental)
│   ├── ai_screener.py         # Revisión de texto incrustado con IA
│   ├── source_tree.py         # Caché del árbol de código fuente (reutiliza operaciones de E/S entre la preselección y la evaluación detallada)
│   ├── embedded_strings.py    # Extracción y marcado de texto incrustado
│   ├── rt_home.py             # Resolución de la carpeta raíz de datos
│   ├── proc_registry.py       # Registro de subprocesos (al salir termina todo el árbol de procesos para evitar procesos huérfanos)
│   ├── services/              # Capa de servicios (creación, actualización, exportación, nombres, texto incrustado, mapa narrativo y relaciones, con orquestación compartida en game_pipeline)
│   └── project_manager.py / config_manager.py / logger.py / sdk_manager.py
└── data/  projects/  config/  fonts/  logs/  exports/  tools/  backups/   # Datos de usuario (fuera del control de versiones)
```

#### Esquema de las tablas de la base de datos

| Tabla | Descripción |
| :--- | :--- |
| `project_meta` | Metadatos del proyecto (pares clave-valor) |
| `dialogues` | Traducciones de diálogo (incluida la etiqueta label a la que pertenecen) |
| `ui_texts` | Traducciones de cadenas de interfaz |
| `characters` | Información de personajes (nombres, perfiles y número de líneas, con `id` como clave primaria) |
| `glossary` | Glosario |
| `embedded_candidates` | Candidatos a texto incrustado (con los dictámenes de la IA guardados) |
| `story_nodes` / `story_edges` | Nodos de escena y conexiones de salto del mapa narrativo (experimental) |
| `story_scenes` / `story_scene_edges` | Tarjetas de escena, candidatos a miniaturas y sus asociaciones (experimental) |
| `char_relations` / `char_avatars` | Relaciones y retratos de personajes (experimental) |
| `data/app.db: jobs / job_events / settings` | Tareas, flujo de eventos y configuración global |
| `data/app.db: scheduled_tasks / api_log_entries / api_usage_daily` | Tareas programadas, trazas de llamadas a LLM y uso diario |

</details>

---

## Agradecimientos, licencias y declaración de cumplimiento

Este proyecto se publica bajo la **licencia MIT** (véase [LICENSE](../../LICENSE)). Gracias en especial a los siguientes proyectos de código abierto.

- **[Ren'Py](https://github.com/renpy/renpy)** ([sitio oficial](https://www.renpy.org/)). La herramienta usa su SDK para generar plantillas de traducción y su motor para ejecutar los juegos exportados. Se rige principalmente por la licencia MIT e incluye componentes LGPL. Los derechos pertenecen a Tom Rothamel y a los colaboradores. La herramienta no distribuye el SDK y guía al usuario para descargarlo del sitio oficial.
- **[unrpyc](https://github.com/CensoredUsername/unrpyc)**. Descompilador de `.rpyc` (licencia MIT, Copyright © 2012-2024 Yuri K. Schlesner, CensoredUsername, Jackmcbarn). El paquete de distribución incluye el texto íntegro de la licencia en `tools/unrpyc/LICENSE`.
- **Python Embeddable Package** (licencia PSF, `tools/python-embed/LICENSE.txt`). Se incluye solo en los paquetes de Windows y se usa para los subprocesos de descompilación en el entorno empaquetado.

> [!CAUTION]
> **Antes de usar la herramienta, comprueba lo siguiente**
> 1. Esta herramienta se destina exclusivamente al **aprendizaje, la investigación y el uso personal**. Traduce solo juegos sobre los que tengas derechos legales o autorización expresa del autor original. No la uses para distribuciones infractoras ni con fines comerciales.
> 2. Se recomienda hacer una copia de seguridad de los archivos originales del juego antes de traducir o actualizar la versión.
> 3. Al usar la herramienta, declaras haber leído y aceptado el aviso legal completo que figura a continuación y asumes las responsabilidades legales y de uso correspondientes.

<details>
<summary><b>📜 Despliega el aviso legal completo (9 cláusulas legales íntegras)</b></summary>

<br>

#### 1. Finalidad de la herramienta
Esta herramienta (Herramienta de traducción de juegos Ren'Py) se destina exclusivamente al **aprendizaje, la investigación y el uso personal**. Está diseñada para ayudar a traducir juegos **sobre los que el usuario tenga derechos legales** o **para los que haya obtenido autorización expresa del autor original**.

#### 2. Responsabilidad del usuario
Quienes usen la herramienta deben cumplir lo siguiente.
- **Cumplir la legislación y la normativa locales**. Asegúrate de que el uso se ajusta a las leyes y normas vigentes en tu país o región.
- **Respetar la propiedad intelectual**. Traduce solo juegos sobre los que tengas derechos legales o para los que cuentes con autorización.
- **Obtener autorización legal**. Antes de traducir un juego, asegúrate de contar con autorización expresa del autor original o del titular de los derechos.
- **Asumir la responsabilidad por el uso**. El usuario asume toda la responsabilidad por las consecuencias derivadas del uso de la herramienta.

#### 3. Cumplimiento legal
Distintos países y regiones tienen disposiciones diferentes en las siguientes materias.
- **Derechos de autor**. El derecho de traducción forma parte de los derechos de autor y traducir sin autorización puede constituir una infracción.
- **Normativa sobre contenidos**. Cada país regula de forma distinta la difusión de contenidos digitales.
- **Derechos de autor sobre contenidos digitales**. Leyes como la DMCA contienen disposiciones específicas sobre contenido digital.
- **Controles a la exportación**. Ciertos contenidos pueden estar sujetos a restricciones de exportación.

**El usuario es responsable de conocer y cumplir las leyes y normas aplicables en su región.**

#### 4. Exención de responsabilidad del desarrollador
El desarrollador de esta herramienta
- **No produce, almacena ni difunde** contenido de ningún juego.
- **No fomenta ni apoya ninguna forma de infracción.**
- **No asume responsabilidad legal por el uso que hagan los usuarios.**
- **No responde de ninguna pérdida directa o indirecta derivada del uso de la herramienta.**
- **Se reserva el derecho de modificar, actualizar o retirar la herramienta en cualquier momento.**

#### 5. Aviso de derechos de autor
- Los derechos de autor del motor Ren'Py pertenecen a [Tom Rothamel](https://www.renpy.org/).
- Esta herramienta solo facilita la traducción y carece de derechos de autor sobre cualquier juego.
- Los derechos de autor de los juegos traducidos pertenecen a sus autores originales.
- Los usuarios deben respetar la propiedad intelectual y el trabajo de los autores originales.

#### 6. Usos prohibidos
Queda terminantemente prohibido usar la herramienta para lo siguiente.
- Traducir sin autorización obras protegidas por derechos de autor
- Distribuir traducciones sin autorización
- Infringir derechos de propiedad intelectual de terceros
- Difundir contenido ilegal
- Realizar cualquier actividad ilegal

#### 7. Exclusión de responsabilidad
**La herramienta se proporciona «tal cual», sin garantía expresa ni implícita. En ningún caso el desarrollador será responsable de lo siguiente.**
- Daños directos, indirectos, incidentales, especiales, punitivos o consecuentes
- Consecuencias derivadas del incumplimiento de la legislación local
- Reclamaciones derivadas de una infracción de derechos de autor

#### 8. Aceptación mediante el uso
Al usar esta herramienta, declaras lo siguiente.
- Has leído, comprendido y aceptado todas las cláusulas de este aviso legal.
- Confirmas que la herramienta se puede usar en tu región.
- Te comprometes a cumplir todas las leyes y normas aplicables.

#### 9. Ley aplicable
La interpretación y aplicación de este aviso se rigen por la legislación de la jurisdicción del desarrollador. Toda controversia debe resolverse mediante negociación amistosa.

*Recordatorio final. Respeta el trabajo de quienes desarrollan juegos y apoya las copias legítimas. Cumple la normativa local y respeta la propiedad intelectual. La herramienta se destina solo al aprendizaje y la investigación. No la uses con fines comerciales.*

</details>

---

## 💝 Apoya el desarrollo

La herramienta es gratuita y de código abierto. El uso de modelos de terceros puede generar costes. Si te ha ahorrado mucho tiempo al localizar juegos al chino, puedes dejar una **Star** o invitar al autor a un café por alguna de las vías de abajo. Cada contribución se traducirá en nuevas funciones y correcciones.

<div align="center">

<a href="https://whale-star.whale-star.workers.dev/">
  <img src="https://whale-star.whale-star.workers.dev/?repo=yschdxm/renpy-translator" alt="¡Deja una Star!" width="660">
</a>

<sub>🐳 La imagen de apoyo procede de <a href="https://github.com/yschdxm/whale-star"><strong>whale-star</strong></a>, el servicio de imágenes de apoyo de Whale Star para README que sube de nivel automáticamente según el número de estrellas en GitHub. ¡Pon una en tu propio repositorio!</sub>

<br><br>

<a href="https://ifdian.net/a/yschdxm"><img width="660" src="https://raw.githubusercontent.com/yschdxm/renpy-translator/sponsors/sponsors.svg" alt="♥ Afdian"></a>
<br>
<a href="https://www.patreon.com/c/yschdxm"><img width="660" src="https://raw.githubusercontent.com/yschdxm/renpy-translator/sponsors/patreon.svg" alt="Patreon"></a>

<br>

<a href="https://ifdian.net/a/yschdxm"><img width="200" src="https://pic1.afdiancdn.com/static/img/welcome/button-sponsorme.png" alt="Apóyame en Afdian"></a>
<a href="https://www.patreon.com/c/yschdxm"><img width="200" src="https://img.shields.io/badge/Patreon-FF424D?style=for-the-badge&logo=patreon&logoColor=white" alt="Patreon"></a>

<br>

| Alipay | WeChat Pay |
| :---: | :---: |
| <img src="../../.github/assets/alipay.png" alt="Código de cobro de Alipay" height="320"> | <img src="../../.github/assets/wechat-pay.png" alt="Código de cobro de WeChat Pay" height="320"> |

</div>
