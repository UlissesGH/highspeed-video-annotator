"""English and Spanish strings of the interface, the log and the CLI."""

LANGS = ("en", "es")

# key: (English, Spanish)
STRINGS = {
    # ---------------------------------------------------------------- window
    "app_title": ("High-Speed Video Annotator",
                  "Anotador de videos de alta velocidad"),
    "theme_dark": ("Dark theme", "Tema oscuro"),
    "theme_light": ("Light theme", "Tema claro"),
    # ---------------------------------------------------------------- folders
    "sec_folders": ("FOLDERS", "CARPETAS"),
    "lbl_input": ("Input videos:", "Videos de entrada:"),
    "lbl_output": ("Output:", "Salida:"),
    "dlg_input": ("Folder with the videos", "Carpeta con los videos"),
    "dlg_output": ("Output folder", "Carpeta de salida"),
    "dlg_sample": ("Sample video", "Video de muestra"),
    "dlg_detect": ("Chronos 1.4 video to detect the frame rate",
                   "Video de la Chronos 1.4 para detectar la frecuencia"),
    # ---------------------------------------------------------------- camera
    "sec_camera": ("CAMERA AND SCALE", "CÁMARA Y ESCALA"),
    "lbl_fps_capture": ("Capture frame rate (fps):",
                        "Frecuencia de captura (fps):"),
    "btn_detect": ("Detect (Chronos 1.4)", "Detectar (Chronos 1.4)"),
    "chk_per_video": ("Chronos 1.4: detect the frame rate of each video from "
                      "its resolution",
                      "Chronos 1.4: detectar la frecuencia de cada video a "
                      "partir de su resolución"),
    "det_note": ("Automatic detection only applies to the Kron Technologies "
                 "Chronos 1.4. It reads the frame size and assumes the "
                 "maximum frame rate for that size. For any other camera, "
                 "type the capture frame rate.",
                 "La detección automática sólo sirve para la Chronos 1.4 de "
                 "Kron Technologies. Lee el tamaño del cuadro y supone la "
                 "frecuencia máxima para ese tamaño. Para cualquier otra "
                 "cámara, escribe la frecuencia de captura."),
    "det_busy": ("Reading the frame size...", "Leyendo el tamaño del cuadro..."),
    "det_fail": ("Could not read the frame size of the video.",
                 "No se pudo leer el tamaño del cuadro del video."),
    "det_ok": ("{w} x {h} px -> {fps} fps ({method}, read with {reader}). "
               "Valid only if the video comes from a Chronos 1.4 at maximum "
               "frame rate.",
               "{w} x {h} px -> {fps} fps ({method}, leído con {reader}). "
               "Válido sólo si el video viene de una Chronos 1.4 a la "
               "frecuencia máxima."),
    "method_table": ("Kron Technologies table", "tabla de Kron Technologies"),
    "method_model": ("model fitted to the table, error < 1 %",
                     "modelo ajustado a la tabla, error < 1 %"),
    "lbl_fps_out": ("Output video frame rate (fps):",
                    "Frecuencia del video de salida (fps):"),
    "lbl_px_mm": ("Scale (px/mm):", "Escala (px/mm):"),
    "lbl_scale_mm": ("Scale bar length (mm):",
                     "Longitud de la barra de escala (mm):"),
    # ---------------------------------------------------------------- adjust
    "sec_adjust": ("IMAGE ADJUSTMENTS", "AJUSTES DE IMAGEN"),
    "adj_brightness": ("Brightness:", "Brillo:"),
    "adj_contrast": ("Contrast:", "Contraste:"),
    "adj_gain": ("Gain:", "Ganancia:"),
    "adj_gamma": ("Gamma:", "Gamma:"),
    "adj_sharpen": ("Sharpening:", "Nitidez:"),
    "btn_reset": ("Reset adjustments", "Restablecer ajustes"),
    "chk_save_png": ("Also save the adjusted frames as PNG images",
                     "Guardar también los cuadros ajustados como imágenes PNG"),
    "btn_run": ("PROCESS ALL VIDEOS", "PROCESAR TODOS LOS VIDEOS"),
    "btn_stop": ("STOP", "DETENER"),
    "status_ready": ("Ready.", "Listo."),
    "status_processing": ("Processing...", "Procesando..."),
    "status_done": ("Finished.", "Terminado."),
    "status_done_errors": ("Finished with errors (see the log).",
                           "Terminado con errores (ver el registro)."),
    "status_cancelled": ("Stopped.", "Detenido."),
    "status_error": ("Error (see the log).", "Error (ver el registro)."),
    "err_title": ("Error", "Error"),
    "err_input": ("Choose a valid input folder.",
                  "Elige una carpeta de entrada válida."),
    "err_numbers": ("Check the numeric parameters: frame rates, px/mm and "
                    "bar length must be positive numbers.",
                    "Revisa los parámetros numéricos: las frecuencias, px/mm "
                    "y la longitud de la barra deben ser números positivos."),
    # ---------------------------------------------------------------- preview
    "sec_preview": ("PREVIEW", "VISTA PREVIA"),
    "hint_preview": ("Click here to open a sample video",
                     "Haz clic aquí para abrir un video de muestra"),
    "prev_bad_params": ("No annotation: invalid frame rate or scale.",
                        "Sin anotación: frecuencia o escala no válidas."),
    "lbl_video": ("Video:", "Video:"),
    "frame_label": ("Frame {i} / {last}     {t}", "Cuadro {i} / {last}     {t}"),
    "lbl_rotation": ("Rotation:", "Rotación:"),
    "btn_rot_ccw": ("⟲ 90°", "⟲ 90°"),
    "btn_rot_cw": ("90° ⟳", "90° ⟳"),
    "btn_mark_zero": ("Set t = 0 at this frame",
                      "Fijar t = 0 en este cuadro"),
    "btn_clear_zero": ("Clear t = 0", "Quitar t = 0"),
    "zero_first": ("t = 0 at the first frame (frame 0)",
                   "t = 0 en el primer cuadro (cuadro 0)"),
    "zero_manual_set": ("t = 0 at frame {i} (this video)",
                        "t = 0 en el cuadro {i} (este video)"),
    "zero_manual_unset": ("t = 0 not set for this video: frame 0 is used",
                          "t = 0 sin fijar en este video: se usa el cuadro 0"),
    "rb_zero_first": ("First frame (all videos)",
                      "Primer cuadro (todos los videos)"),
    "rb_zero_manual": ("Set per video", "Fijado por video"),
    "btn_refresh": ("Refresh preview", "Actualizar vista previa"),
    "sec_log": ("LOG", "REGISTRO"),
    # ---------------------------------------------------------------- log
    "log_zero_set": ("t = 0 set: {name} -> frame {i}",
                     "t = 0 fijado: {name} -> cuadro {i}"),
    "log_zero_cleared": ("t = 0 cleared: {name}", "t = 0 quitado: {name}"),
    "log_mode_manual": ("t = 0: set per video.", "t = 0: fijado por video."),
    "log_mode_first": ("t = 0: first frame of every video.",
                       "t = 0: primer cuadro de cada video."),
    "log_zero_missing": ("[WARNING] {n} video(s) without t = 0 will use frame "
                         "0: {names}",
                         "[AVISO] {n} video(s) sin t = 0 usarán el cuadro 0: "
                         "{names}"),
    "log_error": ("[ERROR] {err}", "[ERROR] {err}"),
    "log_no_videos": ("[WARNING] No video files ({exts}) in the folder.",
                      "[AVISO] No hay videos ({exts}) en la carpeta."),
    "log_found": ("{n} video(s) found.", "{n} video(s) encontrados."),
    "log_detect_video": ("{name}: {w} x {h} px -> {fps} fps ({method})",
                         "{name}: {w} x {h} px -> {fps} fps ({method})"),
    "log_detect_fail": ("[ERROR] {name}: could not read the frame size; "
                        "video skipped.",
                        "[ERROR] {name}: no se pudo leer el tamaño del "
                        "cuadro; video omitido."),
    "log_open_fail": ("[ERROR] Could not open: {path}",
                      "[ERROR] No se pudo abrir: {path}"),
    "log_read_fail": ("[ERROR] Could not read frames from: {path}",
                      "[ERROR] No se pudieron leer cuadros de: {path}"),
    "log_video_head": ("> {name} | {n} frames (header) | {w} x {h} px | "
                       "t = 0 at frame {zero} | rotation {rot}°",
                       "> {name} | {n} cuadros (encabezado) | {w} x {h} px | "
                       "t = 0 en el cuadro {zero} | rotación {rot}°"),
    "log_bad_params": ("[ERROR] Invalid parameters: {err}",
                       "[ERROR] Parámetros no válidos: {err}"),
    "log_bar_too_long": ("[WARNING] The scale bar ({px} px) does not fit in "
                         "the frame; reduce its length.",
                         "[AVISO] La barra de escala ({px} px) no cabe en el "
                         "cuadro; reduce su longitud."),
    "log_writer_fail": ("[ERROR] Could not create the video: {path}",
                        "[ERROR] No se pudo crear el video: {path}"),
    "log_size_change": ("[ERROR] The frame size changes at frame {i}; "
                        "the video stops there.",
                        "[ERROR] El tamaño del cuadro cambia en el cuadro {i}; "
                        "el video termina ahí."),
    "log_cancelled": ("   Stopped by the user.", "   Detenido por el usuario."),
    "log_count_mismatch": ("   Note: the header gives {header} frames, "
                           "{n} were decoded and written.",
                           "   Nota: el encabezado indica {header} cuadros; "
                           "se decodificaron y escribieron {n}."),
    "log_zero_beyond": ("[WARNING] t = 0 (frame {zero}) is after the last "
                        "frame ({n} frames).",
                        "[AVISO] t = 0 (cuadro {zero}) está después del "
                        "último cuadro ({n} cuadros)."),
    "log_video_ok": ("   OK video -> {path} ({n} frames, {w} x {h} px)",
                     "   OK video -> {path} ({n} cuadros, {w} x {h} px)"),
    "log_frames_ok": ("   OK frames -> {path}/ ({n} PNG)",
                      "   OK cuadros -> {path}/ ({n} PNG)"),
    "log_done": ("Finished: {ok} of {n} video(s) processed.",
                 "Terminado: {ok} de {n} video(s) procesados."),
    # ---------------------------------------------------------------- CLI
    "cli_progress": ("{pct:5.1f} %", "{pct:5.1f} %"),
    "cli_output": ("Output folder: {path}", "Carpeta de salida: {path}"),
    "cli_bad_zero": ("Invalid --zero value: {val} (expected NAME=FRAME)",
                     "Valor de --zero no válido: {val} (se espera "
                     "NOMBRE=CUADRO)"),
    "cli_bad_input": ("Input folder not found: {path}",
                      "No existe la carpeta de entrada: {path}"),
    "cli_need_fps": ("Give --fps-capture or --chronos14.",
                     "Indica --fps-capture o --chronos14."),
}


def tr(key, lang="en", **kw):
    """Translated string; falls back to English, then to the key itself."""
    pair = STRINGS.get(key)
    if pair is None:
        return key
    s = pair[1] if lang == "es" else pair[0]
    return s.format(**kw) if kw else s
