# Anotador de videos de alta velocidad

Anotación por lotes de videos de cámaras de alta velocidad. El programa lee todos los videos de una carpeta, aplica ajustes de tono y rotación, y escribe videos nuevos con una barra blanca que muestra el tiempo real de cada cuadro (t en ms, a partir de la frecuencia de captura) y una barra de escala (mm o µm). El cuadro que corresponde a t = 0 puede fijarse en cada video. Opcionalmente guarda también los cuadros ajustados como imágenes PNG.

Sirve para videos de cualquier cámara de alta velocidad: el usuario indica la frecuencia de captura. Para la Chronos 1.4 de Kron Technologies hay una detección automática opcional de la frecuencia de captura a partir de la resolución del video.

Escrito por Ulisses J. Gutiérrez-Hernández con ayuda de Claude (Anthropic).

English version: [README.md](README.md). Página del programa: <https://ulissesgh.github.io/programas/highspeed-video-annotator.html>.

![Cuadro anotado de un video sintético: gota de 2 mm 0.8 ms antes del contacto, barra de escala de 1 mm](docs/example_frame.png)

*Cuadro anotado de un video sintético de prueba (gota de 2 mm que cae a cerca de 1 m/s, 640 x 360 px, 5899 fps, 60 px/mm). t = 0 es el cuadro del contacto con la superficie.*

## Qué hace

- Procesa todos los archivos `.mp4`, `.avi`, `.mov` y `.mkv` de una carpeta, en orden alfabético.
- Ajusta brillo, contraste, ganancia, gamma y nitidez, y rota 90°, 180° o 270°.
- Agrega una barra blanca con `t = … ms` y una barra de escala de la longitud elegida. La barra va arriba en cuadros horizontales y a la derecha en cuadros verticales (o cuando el contenido no cabe arriba).
- Fija t = 0 en el primer cuadro de cada video, o en un cuadro elegido por video en la vista previa.
- Escribe la tabla cuadro-tiempo de cada video (CSV) y un registro de todos los parámetros (`parameters.json`).
- Funciona con interfaz gráfica (inglés o español, tema claro u oscuro) o desde la línea de comandos, por ejemplo por SSH en una computadora sin pantalla.

## Instalación

Python 3.9 o posterior (probado con 3.12).

```
git clone https://github.com/UlissesGH/highspeed-video-annotator
cd highspeed-video-annotator
python -m pip install -r requirements.txt
```

En un servidor sin pantalla puede usarse `opencv-python-headless` en lugar de `opencv-python`. tkinter viene con los instaladores de python.org; en Debian o Ubuntu hay que instalar `python3-tk`.

`ffprobe` (parte de [FFmpeg](https://ffmpeg.org)) es opcional. La detección de la Chronos 1.4 lo usa para leer el tamaño del cuadro; si no está instalado, usa OpenCV.

La marca de tiempo usa Times New Roman. Si no está, el programa usa Liberation Serif (mismas métricas), FreeSerif o DejaVu Serif, en ese orden, y como último recurso la fuente por defecto de Pillow. La variable `HSVA_OVERLAY_FONT` puede apuntar a otro archivo `.ttf`.

## Interfaz gráfica

```
python run_gui.py
```

![Interfaz](docs/screenshot_es.png)

1. Elige la carpeta con los videos y la carpeta de salida (por defecto: `<entrada>/output`).
2. Escribe la frecuencia de captura de la cámara en cuadros por segundo. Para una Chronos 1.4, **Detectar (Chronos 1.4)** la obtiene de la resolución del video de muestra, o la casilla aplica la detección a cada video al procesar.
3. Escribe la escala en px/mm y la longitud de la barra de escala en mm (0.5 da una barra de 500 µm).
4. Haz clic en la vista previa para abrir un video de muestra, o elige uno de la lista. Recorre los cuadros con el deslizador o con ◀ ▶ y ajusta la imagen. La vista previa muestra la barra tal como saldrá en el video.
5. Para fijar t = 0, ve al cuadro (por ejemplo, el impacto) y haz clic en **Fijar t = 0 en este cuadro**. El modo cambia a **Fijado por video**; los videos sin cuadro elegido usan el cuadro 0.
6. Haz clic en **PROCESAR TODOS LOS VIDEOS**. El mismo botón detiene el procesamiento.

El idioma (EN/ES), el tema y los últimos valores se guardan en `~/.config/highspeed-video-annotator/prefs.json` (Linux y macOS) o `%APPDATA%\highspeed-video-annotator\prefs.json` (Windows).

## Línea de comandos

```
python annotate_folder.py VIDEOS/ --fps-capture 5481 --px-per-mm 16 --scale-mm 5
python -m hsva VIDEOS/ --chronos14 --px-per-mm 42.5 --scale-mm 0.5 \
       --zero toma01.mp4=118 --zero toma02.mp4=97 --rotate 90 --save-frames --lang es
```

| Opción | Significado |
|---|---|
| `INPUT` | carpeta con los videos |
| `-o, --output` | carpeta de salida (por defecto `INPUT/output`) |
| `--fps-capture F` | frecuencia de captura (cuadros/s) |
| `--chronos14` | sólo Chronos 1.4: frecuencia de captura de cada video a partir de su resolución |
| `--fps-out F` | frecuencia del video de salida (por defecto 30) |
| `--px-per-mm S` | escala de la imagen (por defecto 16) |
| `--scale-mm L` | longitud de la barra de escala en mm (por defecto 5) |
| `--brightness`, `--contrast`, `--gain`, `--gamma`, `--sharpen` | ajustes de imagen (por defecto 0, 1, 1, 1, 0) |
| `--rotate {0,90,180,270}` | rotación en sentido horario |
| `--zero NOMBRE=CUADRO` | cuadro de t = 0 de un video (se puede repetir) |
| `--zeros ARCHIVO.json` | `{"nombre.mp4": cuadro, ...}` para muchos videos |
| `--save-frames` | escribir también los cuadros ajustados en PNG |
| `--decimals N` | decimales de t (por defecto: los necesarios para distinguir cuadros consecutivos) |
| `--ext .mp4 .avi` | extensiones a procesar |
| `--lang {en,es}` | idioma de los mensajes |

El código de salida es 0 si se procesaron todos los videos, 1 si alguno falló y 2 si los argumentos no son válidos.

## Cómo se calcula el tiempo

Los cuadros se numeran i = 0, 1, 2, … en el orden en que los entrega el decodificador. Con i0 el cuadro elegido como t = 0 y f la frecuencia de captura,

```
t = (i − i0) / f
```

expresado en milisegundos. El número de decimales es el menor (al menos uno) que da un valor distinto a cuadros consecutivos: un decimal hasta 10 000 fps, dos hasta 100 000 fps. La frecuencia guardada en el archivo es la de reproducción y no se usa para el tiempo. Los videos de salida se reproducen a la frecuencia de `--fps-out` (30 fps por defecto).

El programa no confía en el número de cuadros del encabezado del archivo: lee cuadros hasta que el decodificador se detiene, de modo que no se pierde ni se agrega ningún cuadro. Si el número del encabezado difiere del número de cuadros decodificados, el registro lo indica.

## Frecuencia de captura de la Chronos 1.4

La Chronos 1.4 graba cada resolución a una frecuencia máxima fija. Kron Technologies lista 22 resoluciones en la página de su centro de ayuda [Table: Resolution, Frame Rate, and Record Times for Chronos 1.4](https://support.krontech.ca/en/articles/8858924-table-resolution-frame-rate-and-record-times-for-chronos-1-4). Si el tamaño del video está en esa tabla, usamos el valor listado. Para otros tamaños usamos un modelo empírico del periodo de cuadro:

```
1/f = α·w·h + β·h + γ
α = 6.967488e-10 s   (tiempo por píxel, 1.435 Gpx/s)
β = 2.026169e-08 s   (tiempo por fila, 20.3 ns)
γ = 1.603136e-06 s   (tiempo por cuadro, 1.60 µs)
```

con w y h en píxeles. Los coeficientes son el ajuste lineal por mínimos cuadrados de 1/f a los 22 puntos de la tabla. Frente a la tabla, el modelo tiene un error relativo máximo de 0.83 % (320 x 96 px), un error absoluto medio de 0.17 % y un error cuadrático medio de 0.31 %. Los errores mayores están en 96 y 120 filas con anchos de 320 y 336 px.

| Resolución (px) | Tabla (fps) | Modelo (fps) | Error (%) |
|---|---|---|---|
| 1280 x 1024 | 1069 | 1069 | −0.01 |
| 1280 x 720 | 1519 | 1519 | 0.00 |
| 1280 x 512 | 2134 | 2134 | 0.00 |
| 1280 x 360 | 3030 | 3031 | +0.02 |
| 1280 x 240 | 4532 | 4535 | +0.07 |
| 1280 x 120 | 8986 | 9005 | +0.21 |
| 1280 x 96 | 11184 | 11215 | +0.28 |
| 1024 x 768 | 1770 | 1770 | −0.02 |
| 1024 x 576 | 2357 | 2357 | +0.01 |
| 800 x 600 | 2871 | 2872 | +0.03 |
| 800 x 480 | 3585 | 3586 | +0.02 |
| 640 x 480 | 4434 | 4437 | +0.07 |
| 640 x 360 | 5899 | 5902 | +0.05 |
| 640 x 240 | 8810 | 8812 | +0.02 |
| 640 x 120 | 17391 | 17378 | −0.08 |
| 640 x 96 | 21598 | 21572 | −0.12 |
| 336 x 240 | 15968 | 15961 | −0.04 |
| 336 x 120 | 31294 | 31126 | −0.54 |
| 336 x 96 | 38726 | 38428 | −0.77 |
| 320 x 240 | 16682 | 16673 | −0.05 |
| 320 x 120 | 32667 | 32478 | −0.58 |
| 320 x 96 | 40413 | 40076 | −0.83 |

La detección supone que la cámara grabó a la frecuencia máxima para esa resolución y que el video se guardó con el tamaño grabado (sin recortar, escalar ni rotar). Si se bajó la frecuencia en la cámara, escribe el valor real. Para cualquier otra cámara, escribe la frecuencia de captura.

## Barra de escala

La longitud de la barra en píxeles es round(px/mm × longitud en mm), medida entre los centros de las dos marcas de los extremos. La etiqueta usa unidades SI: `5 mm`, `2.5 mm`, `500 µm`. La rotación en múltiplos de 90° no cambia la escala. Si la barra no cabe en el cuadro, el registro da un aviso.

## Salida

```
<salida>/
  parameters.json                   parámetros, versión y resumen por video
  videos/<nombre>_overlay.mp4       video anotado (MPEG-4 Parte 2, "mp4v")
  videos/<nombre>_overlay_times.csv frame, frame − i0, t_ms de cada cuadro
  figures/<nombre>/frame_00000.png  cuadros ajustados sin la barra (--save-frames)
```

Las dos dimensiones del video de salida son pares; se agrega una fila o columna blanca cuando hace falta. Si dos entradas comparten nombre (`a.mp4`, `a.avi`), la extensión se agrega al nombre de salida (`a_mp4_overlay.mp4`).

## Limitaciones

- El códec de salida es "mp4v" (MPEG-4 Parte 2), que OpenCV escribe sin bibliotecas adicionales. Para H.264, convierte después, por ejemplo `ffmpeg -i in.mp4 -c:v libx264 -crf 18 -pix_fmt yuv420p out.mp4`.
- Los cuadros se procesan en BGR de 8 bits, como los decodifica OpenCV. No se leen los datos crudos de 12 bits de la cámara.
- La vista previa salta a un cuadro con `CAP_PROP_POS_FRAMES`. Con la mayoría de los MP4 esto es exacto; con algunos códecs puede caer en un cuadro cercano. Antes de fijar t = 0 en esos archivos, avanza con ◀ ▶ desde un cuadro conocido. El procesamiento lee todos los cuadros en orden.
- La detección de la Chronos 1.4 sólo sirve para esa cámara y supone la frecuencia máxima para cada resolución.
- El contraste escala alrededor del gris medio (127.5) después de la ganancia; el brillo se suma en niveles de gris (−127 a 127).
- En macOS los botones nativos de Tk pueden ignorar algunos colores del tema.

## Pruebas

```
python -m pip install pytest
python -m pytest tests
```

Las pruebas generan con OpenCV videos sintéticos cortos de una gota que cae (y con FFmpeg para tamaños de cuadro impares) y comprueban: el número de cuadros escritos, el tamaño par de la salida, el tiempo del cuadro k contra (k − i0)/f (en el CSV y en la barra decodificada), la longitud en píxeles de la barra de escala, la tabla y el modelo de la Chronos, y que cada texto exista en los dos idiomas. Las pruebas de la interfaz necesitan pantalla; en Linux usa `xvfb-run -a python -m pytest tests`.

`docs/make_images.py` regenera `docs/example_frame.png` y las capturas.

## Créditos

El Anotador de videos de alta velocidad fue escrito por Ulisses J. Gutiérrez-Hernández (Facultad de Ciencias, UNAM) con ayuda de Claude (Anthropic). Las frecuencias de la Chronos 1.4 son de Kron Technologies.

Para citar el programa, ver [CITATION.cff](CITATION.cff).

## Licencia

MIT. Ver [LICENSE](LICENSE).

Sitio: <https://ulissesgh.github.io>
