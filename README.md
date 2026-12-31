# 🎬 VidexGen

Pipeline automatizado en **Python**, **Blender (EEVEE)**, **edge-tts** y **FFmpeg** para generar videos verticales 3D estilo *low poly* (1080x1920) con narración y subtítulos dinámicos listos para publicar en TikTok, Reels y YouTube Shorts.

---

## 📁 Estructura del Proyecto

```text
VidexGen/
├── ideas.txt                  # Lista de ideas (1 idea por línea)
├── config.json                # Configuración de voz, resolución y rutas
├── main.py                    # Punto de entrada principal
├── requirements.txt           # Dependencias de Python
├── scripts/
│   ├── crear_escena_base.py   # Genera el escenario 3D y personaje R6 base
│   ├── generar_guion.py       # Convierte ideas en guiones JSON por escenas
│   ├── generar_voz_subtitulos.py # Genera audios (.mp3) y subtítulos (.ass)
│   ├── animar_y_renderizar.py # Anima cámaras/personajes y renderiza en Blender
│   └── orquestador.py         # Une clips, audio, música y subtítulos con FFmpeg
├── blender/
│   └── escena_base.blend      # Plantilla 3D reutilizable (generada por código)
├── recursos/
│   └── musica_fondo.mp3       # Música de fondo libre de copyright
├── trabajo/                   # Archivos temporales (guiones, audios, renders)
└── salida_videos/             # Videos .mp4 finales listos para subir
```

---

## 🛠️ Requisitos Previos (Instalación única)

1. **Programas del sistema** (instalar en Windows desde PowerShell normal):
   ```powershell
   winget install Python.Python.3.12
   winget install BlenderFoundation.Blender
   winget install Gyan.FFmpeg
   ```
   *(Nota: Asegúrese de que `blender` y `ffmpeg` estén agregados a las variables de entorno `PATH` de Windows).*

2. **Entorno virtual y librerías de Python**:
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```

3. **Recursos iniciales**:
   * Coloque una pista de música sin copyright en `recursos/musica_fondo.mp3`.
   * Genere la plantilla 3D base ejecutando una única vez:
     ```powershell
     blender -b -t 6 -P scripts/crear_escena_base.py
     ```

---

## 🚀 Cómo usar el sistema (Flujo diario)

Una vez configurado el proyecto, generar videos nuevos toma 3 pasos:

1. **Escribir las ideas:**
   Abre `ideas.txt` y escribe una idea por línea. Ejemplo:
   ```text
   En este pueblo, el número sobre tu cabeza indica cuántas mentiras puedes decir.
   ```

2. **Ejecutar el generador:**
   Con el entorno virtual activo en la terminal de PyCharm, ejecuta:
   ```powershell
   python main.py
   ```

3. **Publicar:**
   El sistema generará automáticamente los guiones, voces, animaciones 3D y subtítulos en segundo plano. Al finalizar, recoge los videos `.mp4` terminados en la carpeta `salida_videos/`.
