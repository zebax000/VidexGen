# VidexGen

Pipeline en desarrollo para crear videos verticales de historias cortas con estética **Roblox R6 / cartoon low-poly**, utilizando Python, Gemini, Edge TTS y Blender.

VidexGen ya cuenta con módulos que generan guiones, narración, subtítulos y una prueba de animación/renderizado. La automatización completa de todos esos pasos todavía está pendiente: el punto de entrada `main.py` y el módulo `scripts/orquestador.py` aún no tienen implementación en esta versión.

---

## Estado actual

| Componente | Estado en esta versión |
|---|---|
| Generación de guiones con Gemini | Implementada |
| Generación de guiones offline de prueba | Implementada mediante `--offline` |
| Voz con Edge TTS | Implementada |
| Subtítulos ASS | Implementados |
| Timeline JSON por escena | Implementado |
| Creación de escena base R6 en Blender | Implementada |
| Apariencia: personajes, ropa, caras y escenario | Implementada como módulo auxiliar |
| Prueba de animación y renderizado | Implementada; actualmente es una prueba de escena |
| Descarga/gestión automática de SFX | Pendiente; `descargar_sfx.py` está vacío |
| Orquestación automática de todo el pipeline | Pendiente; `orquestador.py` está vacío |
| Ejecución completa mediante `python main.py` | Pendiente; `main.py` está vacío |

> **Importante:** el render de animación incluido en esta versión es una prueba de aproximadamente 10 segundos (`prueba_d_color.mp4`), no un render final conectado automáticamente al guion y al audio. El módulo de voz valida que el MP3 esté dentro del rango de duración configurado, pero todavía no existe una integración completa que una todos los módulos en un único video final.

---

## Estructura del proyecto

La siguiente estructura corresponde a los archivos y carpetas incluidos en esta versión del repositorio. Algunas carpetas de trabajo se crean cuando se ejecutan los módulos.

```text
VidexGen/
├── .gitignore
├── LICENSE
├── README.md
├── config.json
├── ideas.txt
├── main.py
├── requirements.txt
│
├── blender/
│   ├── escena_base.blend
│   ├── animaciones/
│   │   └── .gitkeep
│   ├── escenarios/
│   │   └── .gitkeep
│   └── personajes/
│       └── .gitkeep
│
└── scripts/
    ├── apariencia.py
    ├── animar_y_renderizar.py
    ├── crear_escena_base.py
    ├── descargar_sfx.py
    ├── generar_guion.py
    ├── generar_voz_subtitulos.py
    └── orquestador.py
```

### Archivos principales

| Archivo | Función |
|---|---|
| `config.json` | Configuración general del proyecto: video, plataformas, guion, voz, subtítulos, audio, animación, render y rutas. |
| `ideas.txt` | Ideas disponibles. El generador elige aleatoriamente una línea válida. |
| `main.py` | Reservado como punto de entrada; todavía está vacío. |
| `requirements.txt` | Dependencias de Python. |
| `.env` | Archivo local que debes crear para guardar la clave de Gemini. No se incluye en Git. |

### Carpeta `scripts/`

| Módulo | Función |
|---|---|
| `crear_escena_base.py` | Crea y guarda la escena base de Blender con el personaje R6, escenario, cámara e iluminación. |
| `generar_guion.py` | Selecciona una idea de `ideas.txt`, genera un guion con Gemini o usa la plantilla offline solicitada explícitamente, valida el resultado y lo guarda en JSON. |
| `generar_voz_subtitulos.py` | Lee un guion JSON, genera narración MP3 con Edge TTS, valida su duración, crea subtítulos ASS y guarda un timeline JSON por escena. |
| `apariencia.py` | Contiene funciones auxiliares para crear y modificar elementos visuales: personajes, caras, expresiones, ropa, accesorios y escenario. |
| `animar_y_renderizar.py` | Abre la escena base, construye la prueba de animación con personajes, expresiones y cámara, y renderiza un MP4 de prueba. |
| `descargar_sfx.py` | Archivo reservado para la gestión de efectos de sonido; todavía no implementado. |
| `orquestador.py` | Archivo reservado para coordinar los módulos y unir los resultados; todavía no implementado. |

### Carpetas de Blender

- `blender/escena_base.blend`: plantilla 3D que utilizan los scripts de animación.
- `blender/personajes/`: espacio reservado para recursos de personajes.
- `blender/escenarios/`: espacio reservado para recursos de escenarios.
- `blender/animaciones/`: espacio reservado para recursos de animación.

### Carpetas generadas durante el trabajo

Las rutas se definen en `config.json`, dentro de `paths`:

```text
trabajo/
├── guiones/       # Guiones JSON generados
├── audios/        # Narraciones MP3
├── subtitulos/    # Subtítulos ASS y timelines JSON
├── renders/       # Videos renderizados por Blender
└── clips/         # Espacio reservado para clips/procesamiento posterior
```

Estas carpetas pueden no aparecer en una copia recién clonada: los módulos las crean cuando las necesitan.

---

## Requisitos

- Windows 10 u 11.
- Python 3.12 recomendado.
- Blender instalado y accesible desde PowerShell mediante el comando `blender`.
- Una conexión a internet para Gemini y Edge TTS.
- Una clave de API de Google Gemini para generar guiones con IA.

Comprueba que los programas estén disponibles:

```powershell
python --version
blender --version
```

Si `blender` no se reconoce, agrega la carpeta de instalación de Blender al `PATH` de Windows o ejecuta Blender utilizando su ruta completa.

---

## Instalación

Abre PowerShell en la carpeta raíz del proyecto.

### 1. Crear y activar el entorno virtual

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

Si PowerShell bloquea la activación de scripts, puedes habilitarla para la sesión actual:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

### 2. Instalar dependencias

```powershell
python -m pip install --upgrade pip
pip install -r requirements.txt
```

Las dependencias declaradas actualmente son:

- `python-dotenv`: carga variables desde `.env`.
- `edge-tts`: genera la narración.
- `google-genai`: permite utilizar Gemini.
- `mutagen`: permite medir la duración real del MP3.

### 3. Configurar la clave de Gemini

Crea un archivo llamado `.env` en la raíz del proyecto, al mismo nivel que `config.json`:

```env
GEMINI_API_KEY=TU_CLAVE_DE_API
```

Sustituye el texto de ejemplo por tu propia clave. No compartas este archivo ni lo subas a GitHub. `.gitignore` ya excluye `.env`.

El generador de guiones carga automáticamente este archivo.

---

## Configuración general

La configuración se centraliza en `config.json`. No necesitas cambiar los scripts para modificar los valores que ya están expuestos allí.

### Video

Dentro de `video` se definen, entre otros:

| Parámetro | Valor actual |
|---|---:|
| Resolución | 1080 × 1920 |
| Relación de aspecto | 9:16 |
| FPS | 30 |
| Formato | MP4 |
| Códec de video | libx264 |
| Duración objetivo | 38 segundos |
| Duración permitida | 30–45 segundos |
| Escenas permitidas | 10–12 |

La configuración también incluye perfiles para Instagram Reels, TikTok y YouTube Shorts. `separate_exports` está en `false`.

### Guiones

Dentro de `script`:

- `mode`: proveedor principal configurado (`gemini`).
- `ai.model`: modelo de Gemini configurado.
- `fallback.offline_enabled`: permite el modo offline.
- `fallback.automatic`: está desactivado; el modo offline no se utiliza automáticamente.
- `structure.target_scenes`: número ideal de escenas.

El guion se valida antes de guardarse: comprueba campos, escenas, narración y duración estimada.

### Voz y subtítulos

Dentro de `voice` se configura Edge TTS, la voz principal, la voz alternativa, velocidad, volumen y tono.

Dentro de `subtitles` se configuran el estilo ASS, fuente, tamaño, contorno, posición y cantidad de palabras por bloque.

La voz y los subtítulos se generan a partir del guion JSON. El módulo también genera un timeline JSON con los tiempos estimados de cada escena, calculados a partir de los eventos de voz.

### Animación y render

Dentro de `animation` se encuentran opciones generales como movimientos exagerados, cámara dinámica, texto e iconos flotantes, transiciones y movimiento de cámara.

Dentro de `render` se encuentran el motor, muestras, formato y códec. La prueba actual de `animar_y_renderizar.py` renderiza al 50 % de la resolución configurada para acelerar la prueba.

> Algunos ajustes de `config.json` están preparados para etapas posteriores. Que una opción exista en el JSON no significa que todos los módulos actuales ya la implementen.

---

## Uso de los módulos disponibles

Ejecuta los comandos desde la raíz del proyecto, con el entorno virtual activado.

### 1. Escribir ideas

Abre `ideas.txt` y escribe una idea por línea:

```text
En este pueblo, cada persona tiene un número sobre la cabeza que indica cuántas mentiras puede decir.
Un personaje encuentra una puerta que solo aparece cuando nadie la está mirando.
Un jugador descubre que todos los objetos de su casa están intentando escapar.
```

Las líneas vacías y las líneas que empiezan con `#` se ignoran. El generador selecciona aleatoriamente una de las ideas válidas.

### 2. Generar un guion con Gemini

```powershell
python scripts/generar_guion.py
```

El programa:

1. Lee `config.json`.
2. Selecciona una idea de `ideas.txt`.
3. Solicita el guion al modelo Gemini configurado.
4. Valida el número de escenas, los campos y la duración estimada.
5. Guarda un JSON en `trabajo/guiones/`.

Para usar explícitamente la plantilla offline:

```powershell
python scripts/generar_guion.py --offline
```

El modo offline es una alternativa de prueba; no utiliza Gemini.

### 3. Generar voz, subtítulos y timeline

Después de generar un guion, ejecuta:

```powershell
python scripts/generar_voz_subtitulos.py
```

Sin argumentos, el módulo toma el guion JSON más reciente de `trabajo/guiones/`.

También puedes indicar un archivo concreto:

```powershell
python scripts/generar_voz_subtitulos.py trabajo/guiones/guion_NOMBRE.json
```

Reemplaza `guion_NOMBRE.json` por el nombre real del archivo generado.

El módulo crea:

```text
trabajo/
├── audios/
│   └── guion_NOMBRE_voz.mp3
└── subtitulos/
    ├── guion_NOMBRE.ass
    └── guion_NOMBRE_timeline.json
```

El MP3 se mide y se compara con `video.duration_min` y `video.duration_max`. Si su duración queda fuera del rango configurado, el proceso termina con un error y no crea subtítulos ni timeline para esa ejecución. En ese caso, revisa el mensaje: indica aproximadamente cuántas palabras habría que añadir o quitar para acercarse a la duración objetivo.

### 4. Crear o regenerar la escena base de Blender

Este paso normalmente se realiza una vez, o cuando quieras reconstruir la plantilla:

```powershell
blender -b -t 6 -P scripts/crear_escena_base.py
```

El script crea la escena y la guarda en la ruta configurada en `paths.blender_scene`, actualmente:

```text
blender/escena_base.blend
```

**Advertencia:** al ejecutarlo se reconstruye la escena base. Si has realizado cambios manuales importantes en el archivo `.blend`, haz una copia antes de volver a ejecutar este módulo.

### 5. Ejecutar la prueba de animación y renderizado

```powershell
blender --background --python-exit-code 1 --python scripts/animar_y_renderizar.py
```

La prueba abre `blender/escena_base.blend`, utiliza las funciones de `apariencia.py`, prepara personajes, expresiones, acciones y cortes de cámara, y renderiza el resultado en:

```text
trabajo/renders/prueba_d_color.mp4
```

Para abrir el resultado en Windows:

```powershell
Invoke-Item trabajo/renders/prueba_d_color.mp4
```

Esta prueba tiene una duración definida dentro del script y no está conectada todavía a los tiempos del guion JSON ni a la narración MP3.

---

## Flujo de trabajo disponible actualmente

En esta versión, los pasos se ejecutan manualmente:

```text
ideas.txt
   │
   ▼
generar_guion.py
   │
   ▼
trabajo/guiones/guion_....json
   │
   ▼
generar_voz_subtitulos.py
   ├──► trabajo/audios/....mp3
   └──► trabajo/subtitulos/
          ├── ....ass
          └── ...._timeline.json

crear_escena_base.py
   │
   ▼
blender/escena_base.blend
   │
   ▼
animar_y_renderizar.py + apariencia.py
   │
   ▼
trabajo/renders/prueba_d_color.mp4
```

Los módulos producen sus resultados por separado. La unión automática de narración, animación, música, efectos y subtítulos en un único video final está pendiente de implementar en `orquestador.py`.

---

## Solución de problemas

### `blender` no se reconoce como comando

Comprueba que Blender esté instalado y que su carpeta esté incluida en el `PATH`. Como alternativa, ejecuta el `.exe` usando su ruta completa.

### Error de clave de Gemini

Comprueba que:

- El archivo `.env` esté en la raíz del proyecto.
- La variable se llame exactamente `GEMINI_API_KEY`.
- La clave sea válida.
- Tengas conexión a internet.

No pegues la clave en el código ni la publiques en GitHub.

### No hay ideas utilizables

Comprueba que `ideas.txt` tenga al menos una línea con texto que no empiece por `#`.

### No se encuentran guiones

Ejecuta primero:

```powershell
python scripts/generar_guion.py
```

Después ejecuta el generador de voz.

### La narración queda fuera de la duración permitida

El módulo mide la duración real del MP3. Revisa el error y ajusta la longitud de la narración o los parámetros de voz/configuración. No basta con que la duración estimada del guion parezca correcta: el MP3 debe superar la validación.

### No aparece el video de prueba

Comprueba que Blender haya terminado sin errores y revisa:

```text
trabajo/renders/
```

El archivo esperado por la prueba actual es `prueba_d_color.mp4`.

---

## Estado del desarrollo

VidexGen se está construyendo por módulos para poder probar cada parte antes de conectarlas.

Próximas tareas principales:

1. Conectar la animación con el guion y el timeline de voz.
2. Incorporar la mezcla de narración, música y efectos de sonido.
3. Implementar la unión de clips y subtítulos mediante FFmpeg.
4. Completar `orquestador.py`.
5. Implementar `main.py` como punto de entrada para ejecutar el flujo completo.
6. Validar la exportación final en formato vertical para las plataformas configuradas.

---

## Licencia

Consulta el archivo `LICENSE` para conocer los términos de uso y distribución del proyecto.
