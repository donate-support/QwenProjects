import threading
import time
import sys
import struct
import os
import math
import ctypes
import queue
import configparser
import winsound
import wave
import io
import array
from ctypes import windll, wintypes
from PIL import Image, ImageDraw, ImageFont

try:
    from pynput.keyboard import Controller as KeyboardController, Key
    import pystray
    from pystray import MenuItem as item
    import win32gui, win32con, win32api
except ImportError:
    sys.exit("Error: install dependencies with 'pip install pynput pystray pywin32 Pillow'")

try:
    windll.user32.SetProcessDPIAware()
except:
    pass

# ==================== CONFIGURAZIONE E RISORSE ====================
def resource_path(relative_path):
    try:
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.abspath(".")
    return os.path.join(base_path, relative_path)

DOT_COLOR      = (255, 0, 255)
WINDOW_SIZE    = 40
UP_OFFSET      = -60

# --- PARAMETRI FRECCIA A V ---
V_COLOR        = (255, 0, 255)
V_SIZE         = 11
V_ANGLE        = 0.75
V_THICKNESS    = 3
V2_SIZE        = 4
V2_ANGLE       = 1.5
V2_THICKNESS   = 4
V_REF_OFFSET   = -30

# Dimensioni base Ellisse
ELLIPSE_W             = 100
ELLIPSE_H             = 28
ELLIPSE_Y_LABEL_COLOR = (255, 255, 255, 255)
ELLIPSE_Y_LABEL_SIZE  = 21
ELLIPSE_Y_LABEL_OFFSET = -4

# Costanti per Sensibilità Mouse (Windows API)
SPI_GETMOUSESPEED = 0x0070
SPI_SETMOUSESPEED = 0x0071

# --- PARAMETRI RIQUADRI ---
SQUARE_X_START   = 1032
SQUARE_Y_START   = 1302
SQUARE_SIZE      = 75
SQUARE_SPACING   = 10
SQUARE_THICKNESS = 5
SQUARE_COLOR_1   = (255, 102, 102, 255)
SQUARE_COLOR_2   = (102, 102, 255, 255)

VK_SCROLL   = 0x91
VK_W, VK_A, VK_S, VK_D = 0x57, 0x41, 0x53, 0x44
VK_LCONTROL = 0xA2
VK_LBUTTON  = 0x01
VK_Y        = 0x59
VK_C        = 0x43
VK_ESC      = 0x1B
VK_M        = 0x4D
VK_H        = 0x48

ON_CONDITION = ((2450, 15), (136, 129, 119))

OFF_CONDITIONS = [
    ((906,  98),  (204, 185, 152)),
    ((905,  98),  (172, 147, 110)),
    ((43,   942), (191, 173, 136)),
    ((1279, 148), (230, 230, 230)),
    ((1275, 385), (81,  87,  93 )),
    ((1281, 126), (112, 101, 101)),
    ((1278, 1257), (15, 15, 14))
]

BAR_CONDITION     = [((906, 1335), (68, 105, 160))]
DAM_CONDITION     = [((846, 1409), (5, 8, 11))]
SQ_HIDE_CONDITION = ((1066, 1294), (218, 210, 192))
F_CONDITION       = ((806, 1216), (74, 93, 91))
C_CONDITION       = [(40, 241, 7), (5, 25, 243), (30, 239, 215), (191, 140, 3), (2, 9, 141)]
C_PIXELS          = [(119, 748), (119, 693), (119, 637)]

ICON_FILE          = "dot_player_d4s.ico"
ARROW_WIN_SIZE     = 960
CRESCENT_DIST      = 196
CRESCENT_OUTER_R   = 81
CRESCENT_INNER_R   = 75
CRESCENT_INNER_OFF = -16
CRESCENT_INNER_RX  = 105
CRESCENT_COLOR     = (153, 153, 0, 255)
CRESCENT_BAR_COLOR = (0, 191, 255, 255)
CRESCENT_DAM_COLOR = (240, 102, 38, 255)

# Suono di alert quando l'ellisse diventa arancione (DAM_CONDITION attiva)
DAM_ALERT_FREQ1 = 1200
DAM_ALERT_DUR1  = 30
DAM_ALERT_FREQ2 = 600
DAM_ALERT_DUR2  = 30
DAM_ALERT_FREQ3 = 1600
DAM_ALERT_DUR3  = 90

# Area Wide screen per mouse_locked == 2
WIDE_SCREEN_RECT = wintypes.RECT(0, 0, 2560, 1150)

_BLEND = ctypes.c_uint(struct.unpack('I', struct.pack('BBBB', 0, 0, 255, 1))[0])

PIXEL_CHECK_INTERVAL = 0.1
_CRESCENT_ANGLE_STEP = math.radians(2)

# Font cachato globalmente: evita reload da disco ad ogni frame
def _load_font(size):
    try:
        return ImageFont.truetype("seguisym.ttf", size)
    except:
        return ImageFont.load_default()

_FONT_CACHE = {}

def _get_font(size):
    if size not in _FONT_CACHE:
        _FONT_CACHE[size] = _load_font(size)
    return _FONT_CACHE[size]

# ==================== FINESTRA DI LOG AVVIO ====================

_LOG_STEPS = [
    "Loading system resources...",
    "Creating overlay windows...",
    "Starting background services...",
    "Overlay READY!",
]

STEP_STANDBY = 0.6
FINAL_WAIT   = 2.0

def show_startup_toast(log_queue: queue.Queue):
    TOAST_W = 420
    TOAST_H = 210
    MARGIN  = 12

    def _run():
        try:
            import tkinter as tk
        except ImportError:
            while True:
                try:
                    msg = log_queue.get(timeout=30)
                    if msg[0] in ("ready", "close"): break
                except queue.Empty:
                    break
            return

        root = tk.Tk()
        root.overrideredirect(True)
        root.attributes("-topmost", True)
        root.attributes("-alpha", 0.0)
        root.configure(bg="#242424")

        screen_w = root.winfo_screenwidth()
        screen_h = root.winfo_screenheight()
        x_pos   = screen_w - TOAST_W - MARGIN
        y_final = screen_h - TOAST_H - MARGIN - 48
        y_start = screen_h
        root.geometry(f"{TOAST_W}x{TOAST_H}+{x_pos}+{y_start}")

        tk.Frame(root, bg="#ffbb00", height=4).place(x=0, y=0, relwidth=1)
        hf = tk.Frame(root, bg="#242424")
        hf.place(x=0, y=4, relwidth=1)
        tk.Label(hf, text="● DotPlayerD4", font=("Segoe UI", 13, "bold"), fg="#ffbb00", bg="#242424").pack(side="left", padx=14, pady=(10, 4))
        tk.Label(hf, text="dot highlight position", font=("Segoe UI", 9), fg="#555555", bg="#242424").pack(side="right", padx=14, pady=(10, 4))
        tk.Frame(root, bg="#2a2a2a", height=1).place(x=0, y=46, relwidth=1)

        lf = tk.Frame(root, bg="#242424")
        lf.place(x=14, y=58, width=TOAST_W - 28, height=TOAST_H - 64)
        log_labels = []
        for _ in range(len(_LOG_STEPS)):
            lbl = tk.Label(lf, text="", font=("Consolas", 10), fg="#888888", bg="#242424", anchor="w")
            lbl.pack(fill="x", pady=3)
            log_labels.append(lbl)
        root.update()

        anim_steps = 18
        for i in range(1, anim_steps + 1):
            y_cur = int(y_start + (y_final - y_start) * (i / anim_steps))
            root.geometry(f"{TOAST_W}x{TOAST_H}+{x_pos}+{y_cur}")
            root.attributes("-alpha", round(i / anim_steps, 2))
            root.update()
            time.sleep(0.012)

        standby_until = 0.0
        closing = False
        while not closing:
            now = time.time()
            if now < standby_until:
                root.update(); time.sleep(0.02); continue
            try:
                while True:
                    msg  = log_queue.get_nowait()
                    kind = msg[0]
                    if kind == "step":
                        log_labels[msg[1]].config(text=f"⏳  {_LOG_STEPS[msg[1]]}", fg="#ff7b00", font=("Consolas", 10))
                    elif kind == "done":
                        log_labels[msg[1]].config(text=f"✔  {_LOG_STEPS[msg[1]]}", fg="#00e676", font=("Consolas", 10))
                        root.update(); standby_until = time.time() + STEP_STANDBY; break
                    elif kind == "ready":
                        log_labels[-1].config(text=f"✔   {_LOG_STEPS[-1]}", fg="#00c853", font=("Consolas", 10, "bold"))
                        root.update()
                        deadline = time.time() + FINAL_WAIT
                        while time.time() < deadline:
                            root.update(); time.sleep(0.02)
                        closing = True; break
                    elif kind == "close":
                        closing = True; break
            except queue.Empty:
                pass
            root.update(); time.sleep(0.02)

        for i in range(anim_steps, 0, -1):
            y_cur = int(y_final + (y_start - y_final) * ((anim_steps - i) / anim_steps))
            root.geometry(f"{TOAST_W}x{TOAST_H}+{x_pos}+{y_cur}")
            root.attributes("-alpha", round(i / anim_steps, 2))
            root.update(); time.sleep(0.012)
        root.destroy()

    threading.Thread(target=_run, daemon=True).start()

# ==================== D4 TIMERS OVERLAY ====================

HELLTIDE_CYCLE_S      = 60 * 60          
HELLTIDE_ACTIVE_S     = 55 * 60          
# Anchor sincronizzato al cambio dell'ora esatta
HELLTIDE_ANCHOR_UTC   = 1704067200       

BOSS_INTERVAL_S       = 210 * 60         # 3 ore e 30 minuti (12600 secondi)
# Ricalibrato per le 16:00 italiane (14:00 UTC) del 22 Maggio 2026
WB_ANCHOR_UTC         = 1779458400       
WB_SHOW_THRESHOLD_S   = 60 * 60          # Mostra il timer a schermo 60 minuti prima dello spawn

LEGION_INTERVAL_S     = 25 * 60          # 25 minuti (1500 secondi)
# Anchor calcolato dall'ultima apparizione alle 19:30 italiane (17:30 UTC) del 25 Maggio 2026
# 19:30 CEST = 17:30 UTC -> 25 Maggio 2026 17:30:00 UTC
LEGION_ANCHOR_UTC     = 1779730200       
LG_SHOW_THRESHOLD_S   = 30 * 60          # Mostra il timer a schermo 30 minuti prima dello spawn

_TIMER_ORANGE = "#FF8C00"
_TIMER_RED    = "#FF3333"
_TIMER_YELLOW = "#FFFF33"
_TRANS_COLOR  = "#1a1a1a"  

def _helltide_status(now_utc: float):
    """Ritorna (secondi_rimanenti, is_attivo) per la fase corrente di Helltide."""
    elapsed = (now_utc - HELLTIDE_ANCHOR_UTC) % HELLTIDE_CYCLE_S
    if elapsed < HELLTIDE_ACTIVE_S:
        return (HELLTIDE_ACTIVE_S - elapsed, True)
    else:
        return (HELLTIDE_CYCLE_S - elapsed, False)

def _wb_next_spawn(now_utc: float):
    """Ritorna i secondi mancanti al prossimo World Boss basato sull'anchor ricalibrato."""
    # L'operatore modulo in Python gestisce correttamente i cicli periodici anche con ancore future
    seconds_since_last = (now_utc - WB_ANCHOR_UTC) % BOSS_INTERVAL_S
    if seconds_since_last == 0:
        return 0
    return BOSS_INTERVAL_S - seconds_since_last

def _lg_next_spawn(now_utc: float):
    """Ritorna i secondi mancanti alla prossima Legions spawn basato sull'anchor."""
    seconds_since_last = (now_utc - LEGION_ANCHOR_UTC) % LEGION_INTERVAL_S
    if seconds_since_last == 0:
        return 0
    return LEGION_INTERVAL_S - seconds_since_last

def _fmt_countdown(seconds: float) -> str:
    seconds = max(0, int(seconds))
    _, rem  = divmod(seconds, 3600)  
    m, s    = divmod(rem, 60)
    return f"{m:02d}:{s:02d}"

def _play_wav_with_volume(filepath, volume_percent):
    """Riproduce un file WAV regolando il volume.
    Usa windll.winmm.PlaySoundW con SND_ASYNC | SND_FILENAME per garantire
    la riproduzione anche quando il focus è su un'altra finestra Windows.
    """
    if volume_percent <= 0: return
    import tempfile, os as _os

    # Flag winmm: SND_FILENAME=0x20001, SND_ASYNC=0x0001, SND_NODEFAULT=0x0002
    SND_FILENAME   = 0x00020000
    SND_ASYNC      = 0x00000001
    SND_NODEFAULT  = 0x00000002

    try:
        factor = volume_percent / 100.0
        with wave.open(filepath, 'rb') as wf:
            p = wf.getparams()
            data = wf.readframes(p.nframes)

        # Regolazione volume
        if abs(factor - 1.0) > 0.01:
            try:
                import audioop
                data = audioop.mul(data, p.sampwidth, factor)
            except ImportError:
                if p.sampwidth == 2:
                    a = array.array('h', data)
                    for i in range(len(a)): a[i] = max(-32768, min(32767, int(a[i] * factor)))
                    data = a.tobytes()
                elif p.sampwidth == 1:
                    a = array.array('B', data)
                    for i in range(len(a)): a[i] = max(0, min(255, int((a[i]-128)*factor+128)))
                    data = a.tobytes()

        # Scrivi su file temporaneo e riproduci con PlaySoundW (SND_ASYNC):
        # questo garantisce l'audio anche senza focus sulla finestra.
        tmp_fd, tmp_path = tempfile.mkstemp(suffix=".wav")
        try:
            with _os.fdopen(tmp_fd, 'wb') as tmp_f:
                buf = io.BytesIO()
                with wave.open(buf, 'wb') as wout:
                    wout.setparams(p)
                    wout.writeframes(data)
                tmp_f.write(buf.getvalue())
            # PlaySoundW con SND_ASYNC: non blocca e suona indipendentemente dal focus
            windll.winmm.PlaySoundW(tmp_path, None, SND_FILENAME | SND_ASYNC | SND_NODEFAULT)
            # Attendi la durata stimata del WAV prima di cancellare il temp file
            duration = p.nframes / p.framerate if p.framerate > 0 else 2.0
            time.sleep(duration + 0.3)
        finally:
            try: _os.unlink(tmp_path)
            except: pass
    except Exception:
        # Fallback: PlaySoundW diretto sul file originale, comunque con SND_ASYNC
        try:
            windll.winmm.PlaySoundW(filepath, None, SND_FILENAME | SND_ASYNC | SND_NODEFAULT)
        except Exception:
            pass

class D4TimersOverlay:
    def __init__(self):
        self._visible     = False
        self._root        = None
        self._lbl_ht      = None
        self._lbl_wb      = None
        self._lbl_lg      = None
        self._running     = True
        self._show_wb     = False
        self._show_ht     = False   # visibilità label helltide
        self._show_lg     = False   # visibilità label legions
        self._game_active = False   # stato gioco (da set_visible)
        self._alert_played = False
        self.wb_alert_volume = 0
        self.wb_alert_warning = 0
        self.ht_alert_volume  = 0
        self.ht_alert_warning = 0   # secondi: negativo = preavviso (anticipa), positivo = delay (ritarda)
        self.lg_alert_volume = 0
        self.lg_alert_warning = 0   # secondi: negativo = preavviso (anticipa), positivo = delay (ritarda)
        self._ht_alert_played = False
        self._lg_alert_played = False
        threading.Thread(target=self._tk_thread, daemon=True).start()

    def _tk_thread(self):
        import tkinter as tk
        root = tk.Tk()
        self._root = root
        root.overrideredirect(True)
        root.attributes("-topmost", True)
        root.configure(bg=_TRANS_COLOR)
        
        root.wm_attributes("-transparentcolor", _TRANS_COLOR)
        # Larghezza a 280 per garantire spazio di rendering sicuro ai caratteri
        root.geometry("280x60+16+16")
        root.withdraw()  

        PAD_X, PAD_Y = 10, 2
        FONT = ("Consolas", 13, "bold")

        self._lbl_ht = tk.Label(root, text="Helltide:  00:00", font=FONT, fg=_TIMER_RED, bg=_TRANS_COLOR, anchor="w")
        # NON packed at init: _tick gestisce la visibilità in base a ht_alert_volume

        self._lbl_wb = tk.Label(root, text="World Boss: 00:00", font=FONT, fg=_TIMER_ORANGE, bg=_TRANS_COLOR, anchor="w")

        self._lbl_lg = tk.Label(root, text="Legions: 00:00", font=FONT, fg="#FFD700", bg=_TRANS_COLOR, anchor="w")

        def _update_window_visibility():
            """Mostra/nasconde la root in base allo stato gioco E ai timer attivi."""
            any_shown = self._show_ht or self._show_wb or self._show_lg
            want = self._game_active and any_shown
            if want == self._visible:
                return
            self._visible = want
            try:
                if want:
                    root.deiconify()
                    root.attributes("-topmost", True)
                else:
                    root.withdraw()
            except Exception:
                pass

        def _tick():
            if not self._running:
                root.destroy()
                return

            now_utc = time.time()

            # --- Helltide Countdown ---
            ht_secs, is_active = _helltide_status(now_utc)
            ht_text = f"Helltide:  {_fmt_countdown(ht_secs)}"
            self._lbl_ht.config(text=ht_text, fg=_TIMER_RED if is_active else _TIMER_YELLOW)

            # --- Helltide Alert Sound ---
            # ht_alert_warning < 0: PREAVVISO — suona |warning| secondi PRIMA che helltide inizi
            # ht_alert_warning > 0: DELAY     — suona |warning| secondi DOPO che helltide è iniziato
            # ht_alert_warning = 0: suona esattamente all'inizio (elapsed == 0, delay mode)
            if self.ht_alert_volume > 0:
                if is_active:
                    if self.ht_alert_warning < 0:
                        # Modalità preavviso: helltide appena iniziato → resetta flag per prossimo ciclo
                        self._ht_alert_played = False
                    else:
                        # Modalità delay: suona quando elapsed >= ht_alert_warning secondi dall'inizio
                        active_elapsed = HELLTIDE_ACTIVE_S - ht_secs
                        delay_s = self.ht_alert_warning
                        if active_elapsed >= delay_s and active_elapsed < delay_s + 5 and not self._ht_alert_played:
                            self._ht_alert_played = True
                            growl_path = resource_path("ht_growl.wav")
                            if os.path.exists(growl_path):
                                vol = self.ht_alert_volume
                                threading.Thread(target=lambda p=growl_path, v=vol: _play_wav_with_volume(p, v), daemon=True).start()
                else:
                    # Helltide non attivo (pausa)
                    if self.ht_alert_warning >= 0:
                        # Modalità delay: pausa iniziata → resetta flag per prossimo ciclo
                        self._ht_alert_played = False
                    else:
                        # Modalità preavviso: suona quando mancano |warning| secondi all'inizio
                        warning_s = abs(self.ht_alert_warning)
                        if ht_secs <= warning_s and not self._ht_alert_played:
                            self._ht_alert_played = True
                            growl_path = resource_path("ht_growl.wav")
                            if os.path.exists(growl_path):
                                vol = self.ht_alert_volume
                                threading.Thread(target=lambda p=growl_path, v=vol: _play_wav_with_volume(p, v), daemon=True).start()
            else:
                # Volume 0: reset flag
                self._ht_alert_played = False

            # --- Visibilità label Helltide ---
            show_ht = self.ht_alert_volume > 0
            if show_ht != self._show_ht:
                self._show_ht = show_ht
                if show_ht:
                    # Ripack in ordine: HT sopra, WB sotto
                    self._lbl_ht.pack(fill="x", padx=PAD_X, pady=(PAD_Y, 1))
                    if self._show_wb:
                        self._lbl_wb.pack_forget()
                        self._lbl_wb.pack(fill="x", padx=PAD_X, pady=(0, PAD_Y))
                else:
                    self._lbl_ht.pack_forget()
                _update_window_visibility()

            # --- World Boss Countdown ---
            wb_secs = _wb_next_spawn(now_utc)

            # Reset flag quando il timer è lontano dalla soglia
            if wb_secs > (self.wb_alert_warning + 10):
                self._alert_played = False

            # Riproduzione sirena al preavviso impostato (solo se volume > 0)
            if 0 < wb_secs <= self.wb_alert_warning and not self._alert_played and self.wb_alert_volume > 0:
                self._alert_played = True
                siren_path = resource_path("boss_siren.wav")
                if os.path.exists(siren_path):
                    threading.Thread(target=lambda: _play_wav_with_volume(siren_path, self.wb_alert_volume), daemon=True).start()

            # --- Visibilità label World Boss ---
            show_wb = self.wb_alert_volume > 0 and wb_secs <= WB_SHOW_THRESHOLD_S
            wb_text = f"World Boss: {_fmt_countdown(wb_secs)}"

            if show_wb != self._show_wb:
                self._show_wb = show_wb
                if show_wb:
                    self._lbl_wb.pack(fill="x", padx=PAD_X, pady=(0, PAD_Y))
                else:
                    self._lbl_wb.pack_forget()
                _update_window_visibility()

            if show_wb:
                self._lbl_wb.config(text=wb_text)

            # --- Legions Countdown ---
            lg_secs = _lg_next_spawn(now_utc)

            # Reset flag quando il timer è lontano dalla soglia
            if lg_secs > (self.lg_alert_warning + 10):
                self._lg_alert_played = False

            # Riproduzione alert al preavviso impostato (solo se volume > 0)
            if 0 < lg_secs <= self.lg_alert_warning and not self._lg_alert_played and self.lg_alert_volume > 0:
                self._lg_alert_played = True
                lg_alert_path = resource_path("lg_alert.wav")
                if os.path.exists(lg_alert_path):
                    threading.Thread(target=lambda: _play_wav_with_volume(lg_alert_path, self.lg_alert_volume), daemon=True).start()

            # --- Visibilità label Legions ---
            show_lg = self.lg_alert_volume > 0 and lg_secs <= LG_SHOW_THRESHOLD_S
            lg_text = f"Legions: {_fmt_countdown(lg_secs)}"

            if show_lg != self._show_lg:
                self._show_lg = show_lg
                if show_lg:
                    self._lbl_lg.pack(fill="x", padx=PAD_X, pady=(0, PAD_Y))
                else:
                    self._lbl_lg.pack_forget()
                _update_window_visibility()

            if show_lg:
                self._lbl_lg.config(text=lg_text)

            root.after(500, _tick)

        _tick()
        root.mainloop()

    def set_visible(self, visible: bool):
        if self._root is None:
            return
        self._game_active = visible
        any_shown = self._show_ht or self._show_wb or self._show_lg
        want = visible and any_shown
        if want == self._visible:
            return
        self._visible = want
        try:
            if want:
                self._root.deiconify()
                self._root.attributes("-topmost", True)
            else:
                self._root.withdraw()
        except Exception:
            pass

    def stop(self):
        self._running = False
        try:
            if self._root:
                self._root.quit()
        except Exception:
            pass

# ==================== MOTORE DI RENDERING ====================

def _build_dot_canvas(direction, angle_rad=None, color=V_COLOR):
    img  = Image.new('RGBA', (WINDOW_SIZE, WINDOW_SIZE), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    cx, cy = WINDOW_SIZE // 2, WINDOW_SIZE // 2

    final_angle = None
    if angle_rad is not None:
        final_angle = angle_rad
    elif direction:
        final_angle = math.atan2(direction[1], direction[0])

    if final_angle is not None:
        cos_a, sin_a = math.cos(final_angle), math.sin(final_angle)

        def _draw_v(size, angle, thickness):
            tip_x = cx + cos_a * size
            tip_y = cy + sin_a * size
            back_x = cx - cos_a * (size * 0.3)
            back_y = cy - sin_a * (size * 0.3)
            l_x = back_x + math.cos(final_angle + math.pi - angle) * size
            l_y = back_y + math.sin(final_angle + math.pi - angle) * size
            r_x = back_x + math.cos(final_angle + math.pi + angle) * size
            r_y = back_y + math.sin(final_angle + math.pi + angle) * size
            draw.line([(tip_x, tip_y), (l_x, l_y)], fill=color + (255,), width=thickness)
            draw.line([(tip_x, tip_y), (r_x, r_y)], fill=color + (255,), width=thickness)

        _draw_v(V_SIZE,  V_ANGLE,  V_THICKNESS)
        _draw_v(V2_SIZE, V2_ANGLE, V2_THICKNESS)

    return img.tobytes('raw', 'BGRA')

def _build_crescent_frame(angle_rad, color, show_crescent, show_ellipse, ellipse_y_offset, show_y_dot=False, f_active=False):
    margin   = CRESCENT_OUTER_R + abs(CRESCENT_INNER_OFF) + 8
    tmp_size = (CRESCENT_DIST + CRESCENT_OUTER_R + margin) * 2
    bg       = (color[0], color[1], color[2], 0)
    tmp      = Image.new('RGBA', (tmp_size, tmp_size), bg)
    draw     = ImageDraw.Draw(tmp)
    tcx, tcy = tmp_size // 2, tmp_size // 2

    glossy_color = color 

    if show_crescent:
        outer_cx = tcx + CRESCENT_DIST
        inner_cx = outer_cx + CRESCENT_INNER_OFF
        OR, IR, IRY = CRESCENT_OUTER_R, CRESCENT_INNER_R, CRESCENT_INNER_RX
        draw.ellipse([outer_cx - OR, tcy - OR, outer_cx + OR, tcy + OR], fill=color)
        draw.ellipse([outer_cx - OR + 5, tcy - OR + 5, outer_cx + OR - 10, tcy + OR - 10], fill=glossy_color)
        draw.ellipse([inner_cx - IR, tcy - IRY, inner_cx + IR, tcy + IRY], fill=bg)

    rotated = tmp.rotate(-math.degrees(angle_rad), center=(tcx, tcy), resample=Image.BILINEAR)
    half    = ARROW_WIN_SIZE // 2
    cropped = rotated.crop((tcx - half, tcy - half, tcx + half, tcy + half))

    if show_ellipse and ellipse_y_offset != 0:
        draw_final = ImageDraw.Draw(cropped)
        e_cx = half
        e_cy = half + (ellipse_y_offset - UP_OFFSET)
        w2, h2 = ELLIPSE_W // 2, ELLIPSE_H // 2
        left, top    = e_cx - w2, e_cy - h2
        right, bottom = e_cx + w2, e_cy + h2
        draw_final.ellipse([left, top, right, bottom], fill=color)
        draw_final.ellipse([left + 20, top, right - 20, bottom], fill=(0, 0, 0, 0))

        letter_to_draw  = None
        letter_color    = ELLIPSE_Y_LABEL_COLOR
        letter_offset   = ELLIPSE_Y_LABEL_OFFSET
        letter_size     = ELLIPSE_Y_LABEL_SIZE

        if show_y_dot:
            letter_to_draw = " ⏩"
            letter_offset  = ELLIPSE_Y_LABEL_OFFSET - 6
            letter_size    = ELLIPSE_Y_LABEL_SIZE + 3
            letter_color   = (204, 0, 102, 255) if f_active else ELLIPSE_Y_LABEL_COLOR
        elif f_active:
            letter_to_draw = "⛨"
            letter_color   = (204, 0, 102, 255)
        else:
            letter_to_draw = "☖"
            letter_offset  = ELLIPSE_Y_LABEL_OFFSET - 5
            letter_size    = ELLIPSE_Y_LABEL_SIZE + 3
            letter_color   = (255, 255, 255, 255)

        if letter_to_draw:
            font = _get_font(letter_size)
            bbox = draw_final.textbbox((0, 0), letter_to_draw, font=font)
            tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
            draw_final.text((e_cx - tw // 2, e_cy - th // 2 + letter_offset),
                            letter_to_draw, fill=letter_color, font=font)

    return cropped.tobytes('raw', 'BGRA')

def _build_squares_canvas(width, height, count):
    img = Image.new('RGBA', (width, height), (0, 0, 0, 0))
    if count <= 0:
        return img.tobytes('raw', 'BGRA')
    draw = ImageDraw.Draw(img)
    for i in range(min(count, 4)):
        x0 = i * (SQUARE_SIZE + SQUARE_SPACING)
        x1, y1 = x0 + SQUARE_SIZE - 1, SQUARE_SIZE - 1
        current_color = SQUARE_COLOR_1 if i == 0 else SQUARE_COLOR_2
        for t in range(SQUARE_THICKNESS):
            draw.rectangle([x0 + t, t, x1 - t, y1 - t], outline=current_color)
    return img.tobytes('raw', 'BGRA')

# ==================== LOGICA FINESTRE ====================

def _ulw(hwnd, img_data, win_x, win_y, size_w, size_h=None):
    if not img_data: return
    if size_h is None: size_h = size_w
    hdc_screen = win32gui.GetDC(0)
    hdc_mem    = windll.gdi32.CreateCompatibleDC(hdc_screen)
    bmi      = struct.pack('<IiiHHIIiiII', 40, size_w, -size_h, 1, 32, 0, len(img_data), 0, 0, 0, 0)
    bits_ptr = ctypes.c_void_p()
    hbmp     = windll.gdi32.CreateDIBSection(hdc_mem, bmi, 0, ctypes.byref(bits_ptr), None, 0)
    old_bmp  = win32gui.SelectObject(hdc_mem, hbmp)
    ctypes.memmove(bits_ptr, img_data, len(img_data))
    windll.user32.UpdateLayeredWindow(
        hwnd, hdc_screen,
        ctypes.byref(wintypes.POINT(win_x, win_y)),
        ctypes.byref(wintypes.SIZE(size_w, size_h)),
        hdc_mem, ctypes.byref(wintypes.POINT(0, 0)),
        0, ctypes.byref(_BLEND), 2)
    win32gui.SelectObject(hdc_mem, old_bmp)
    win32gui.DeleteObject(hbmp)
    win32gui.DeleteDC(hdc_mem)
    win32gui.ReleaseDC(0, hdc_screen)

def _make_window(win_x, win_y, size_w, size_h=None):
    if size_h is None: size_h = size_w
    class_name = f"Overlay_{win_x}_{win_y}_{size_w}"
    wc = win32gui.WNDCLASS()
    wc.lpfnWndProc   = win32gui.DefWindowProc
    wc.lpszClassName = class_name
    wc.hInstance     = win32api.GetModuleHandle(None)
    # Background brush NULL: impedisce il ridisegno bianco al cambio di focus
    wc.hbrBackground = 0
    try: win32gui.RegisterClass(wc)
    except: pass
    return win32gui.CreateWindowEx(
        win32con.WS_EX_LAYERED | win32con.WS_EX_TOPMOST |
        win32con.WS_EX_TRANSPARENT | win32con.WS_EX_NOACTIVATE |
        win32con.WS_EX_TOOLWINDOW,  # nasconde la finestra dalla taskbar e dal ciclo di focus
        class_name, None, win32con.WS_POPUP,
        win_x, win_y, size_w, size_h, 0, 0, wc.hInstance, None)

# ==================== HELPERS ====================

def _send_mouse_button(press: bool):
    windll.user32.mouse_event(0x0002 if press else 0x0004, 0, 0, 0, 0)

def _angles_close(a, b, tol):
    if a is None or b is None: return a is b
    diff = abs(a - b) % (2 * math.pi)
    return min(diff, 2 * math.pi - diff) < tol

# ==================== CLASSE PRINCIPALE ====================

class DotController:
    def __init__(self, log_queue: queue.Queue):
        log_queue.put(("step", 0))
        windll.winmm.timeBeginPeriod(1)

        self.running             = True
        self.confine_active      = False
        self._was_on             = False
        self._y_down             = False
        self._lbutton_latched    = False
        self._macro_activation_time = 0.0
        self._logic_ok           = False
        self._bar_active         = False
        self._dam_active         = False
        self._last_dam_active    = False
        self._sq_hide            = False
        self._f_condition_active = False
        self._arrow_current_color = V_COLOR

        self.ellipse_y_off    = -230
        self.crescent_enabled = 0
        self.dam_volume       = 100
        self.mouse_locked     = 0
        self.macro_main_vk        = None
        self.macro_keys_to_press  = []
        self._macro_trigger_active = False
        self.macro_enabled        = False
        self.press_keys_count     = 0

        self._original_mouse_speed = 10
        self.low_sensitivity       = 10
        self._current_speed_is_low = False
        self._get_system_mouse_speed()

        self._last_dot_key      = None
        self._last_dot_frame    = None
        self._last_cres_angle   = None
        self._last_cres_color   = None
        self._last_cres_show    = None
        self._last_ellipse_show = None
        self._last_cres_frame   = None
        self._last_sq_count     = -1
        self._last_ellipse_off  = None
        self._last_show_y_dot   = None
        self._last_f_active     = None

        self.kb_ctrl = KeyboardController()
        self._load_macro_config()

        self._d4_timers = D4TimersOverlay()
        self._d4_timers.wb_alert_volume  = self.wb_alert_volume
        self._d4_timers.wb_alert_warning = self.wb_alert_warning
        self._d4_timers.ht_alert_volume  = self.ht_alert_volume
        self._d4_timers.ht_alert_warning = self.ht_alert_warning

        sw = win32api.GetSystemMetrics(win32con.SM_CXSCREEN)
        sh = win32api.GetSystemMetrics(win32con.SM_CYSCREEN)
        self.dot_x,  self.dot_y  = (sw - WINDOW_SIZE) // 2, (sh - WINDOW_SIZE) // 2 + UP_OFFSET
        self.dot_cx, self.dot_cy = self.dot_x + WINDOW_SIZE // 2, self.dot_y + WINDOW_SIZE // 2
        self.screen_cx = sw // 2
        self.screen_cy = sh // 2 + V_REF_OFFSET
        self.cres_x, self.cres_y = self.dot_cx - ARROW_WIN_SIZE // 2, self.dot_cy - ARROW_WIN_SIZE // 2

        half = ARROW_WIN_SIZE // 2
        self._clip_rect_circle = wintypes.RECT(
            self.dot_cx - half, self.dot_cy - half,
            self.dot_cx + half, self.dot_cy + half
        )

        self.sq_win_w = (SQUARE_SIZE * 4) + (SQUARE_SPACING * 3)
        self.sq_win_h = SQUARE_SIZE

        self.empty_dot  = bytes(WINDOW_SIZE * WINDOW_SIZE * 4)
        self.empty_cres = bytes(ARROW_WIN_SIZE * ARROW_WIN_SIZE * 4)
        self.empty_sq   = bytes(self.sq_win_w * self.sq_win_h * 4)

        log_queue.put(("done", 0))
        log_queue.put(("step", 1))

        self.hwnd_dot  = _make_window(self.dot_x,  self.dot_y,  WINDOW_SIZE)
        self.hwnd_cres = _make_window(self.cres_x, self.cres_y, ARROW_WIN_SIZE)
        self.hwnd_sq   = _make_window(SQUARE_X_START, SQUARE_Y_START, self.sq_win_w, self.sq_win_h)

        _ulw(self.hwnd_dot,  self.empty_dot,  self.dot_x,  self.dot_y,  WINDOW_SIZE)
        _ulw(self.hwnd_cres, self.empty_cres, self.cres_x, self.cres_y, ARROW_WIN_SIZE)
        _ulw(self.hwnd_sq,   self.empty_sq,   SQUARE_X_START, SQUARE_Y_START, self.sq_win_w, self.sq_win_h)

        win32gui.ShowWindow(self.hwnd_dot,  win32con.SW_SHOWNOACTIVATE)
        win32gui.ShowWindow(self.hwnd_cres, win32con.SW_SHOWNOACTIVATE)
        win32gui.ShowWindow(self.hwnd_sq,   win32con.SW_SHOWNOACTIVATE)

        log_queue.put(("done", 1))

    def _get_system_mouse_speed(self):
        speed = ctypes.c_int()
        windll.user32.SystemParametersInfoW(SPI_GETMOUSESPEED, 0, ctypes.byref(speed), 0)
        self._original_mouse_speed = speed.value

    def _set_mouse_speed(self, speed_value):
        windll.user32.SystemParametersInfoW(SPI_SETMOUSESPEED, 0, int(speed_value), 0)

    def _play_dam_alert(self, filepath):
        _play_wav_with_volume(filepath, self.dam_volume)

    def _load_macro_config(self):
        config_path = os.path.join(os.path.abspath("."), "dot_config.ini")

        self.macro_main_vk        = None
        self.macro_keys_to_press  = []
        self.macro_enabled        = False
        self.press_keys_count     = 0
        self.mouse_locked         = 0
        self.low_sensitivity      = self._original_mouse_speed
        self.ellipse_y_off        = -230
        self.crescent_enabled     = 0
        self.dam_volume           = 100
        self.wb_alert_volume      = 0
        self.wb_alert_warning     = 0
        self.ht_alert_volume      = 0
        self.ht_alert_warning     = 0
        self.lg_alert_volume      = 0
        self.lg_alert_warning     = 0

        if os.path.exists(config_path):
            try:
                config = configparser.ConfigParser()
                config.read(config_path)
                if config.has_section("Settings"):
                    def _get_int(key, default):
                        try: return int(config.get("Settings", key, fallback=str(default)))
                        except: return default

                    self.mouse_locked     = _get_int("mouse_locked", 0)
                    if self.mouse_locked not in (0, 1, 2): self.mouse_locked = 0
                    self.low_sensitivity  = _get_int("mouse_speed", self._original_mouse_speed)
                    self.ellipse_y_off    = _get_int("ellipse_yoffset", -230)
                    self.crescent_enabled = 1 if _get_int("crescent_dot", 0) == 1 else 0
                    self.dam_volume       = max(0, min(200, _get_int("dam_volume", 100)))
                    self.wb_alert_volume  = max(0, min(200, _get_int("wb_alert_volume", 0)))
                    self.wb_alert_warning = _get_int("wb_alert_warning", 0) * 60
                    self.ht_alert_volume  = max(0, min(200, _get_int("ht_alert_volume", 0)))
                    self.ht_alert_warning = _get_int("ht_alert_warning", 0) * 60
                    self.lg_alert_volume  = max(0, min(200, _get_int("lg_alert_volume", 0)))
                    self.lg_alert_warning = _get_int("lg_alert_warning", 0) * 60

                    main_key_str   = config.get("Settings", "macro_main_key",   fallback="").lower().strip()
                    press_keys_str = config.get("Settings", "macro_press_keys", fallback="").lower().strip()

                    if main_key_str:
                        self.macro_enabled = True
                        vk_map = {
                            "shift-left": 0xA0, "shift-right": 0xA1,
                            "ctrl-left":  0xA2, "ctrl-right":  0xA3,
                            "alt-left":   0xA4, "alt-right":   0xA5,
                            "space": 0x20, "tab": 0x09
                        }
                        pynput_map = {
                            "f1": Key.f1, "f2": Key.f2, "f3": Key.f3,  "f4":  Key.f4,
                            "f5": Key.f5, "f6": Key.f6, "f7": Key.f7,  "f8":  Key.f8,
                            "f9": Key.f9, "f10": Key.f10, "f11": Key.f11, "f12": Key.f12,
                            "shift": Key.shift, "ctrl": Key.ctrl, "alt": Key.alt, "space": Key.space
                        }
                        if main_key_str in vk_map:
                            self.macro_main_vk = vk_map[main_key_str]
                        keys = [k.strip() for k in press_keys_str.split(",") if k.strip()]
                        self.press_keys_count = len(keys)
                        for k in keys:
                            self.macro_keys_to_press.append(pynput_map.get(k, k))
            except:
                pass

        if hasattr(self, '_d4_timers'):
            self._d4_timers.wb_alert_volume  = self.wb_alert_volume
            self._d4_timers.wb_alert_warning = self.wb_alert_warning
            self._d4_timers.ht_alert_volume  = self.ht_alert_volume
            self._d4_timers.ht_alert_warning = self.ht_alert_warning
            self._d4_timers.lg_alert_volume  = self.lg_alert_volume
            self._d4_timers.lg_alert_warning = self.lg_alert_warning

        self._last_sq_count    = -1
        self._last_ellipse_off = None

    def _save_ini(self, key: str, value, attr: str):
        setattr(self, attr, value)
        config_path = os.path.join(os.path.abspath("."), "dot_config.ini")
        try:
            config = configparser.ConfigParser()
            if os.path.exists(config_path): config.read(config_path)
            if not config.has_section("Settings"): config.add_section("Settings")
            config.set("Settings", key, str(value))
            with open(config_path, "w") as f: config.write(f)
        except: pass

    def _toggle_alert(self, ini_key: str, attr: str):
        """Toggling: se il volume corrente è > 0 lo azzera, altrimenti ripristina 100."""
        current = getattr(self, attr, 0)
        new_val = 0 if current > 0 else 100
        self._save_ini(ini_key, new_val, attr)
        # Propaga ai timer se è un alert di helltide, world boss o legions
        if hasattr(self, '_d4_timers'):
            if attr == 'ht_alert_volume':
                self._d4_timers.ht_alert_volume = new_val
            elif attr == 'wb_alert_volume':
                self._d4_timers.wb_alert_volume = new_val
            elif attr == 'lg_alert_volume':
                self._d4_timers.lg_alert_volume = new_val

    def _pixel_check_loop(self):
        TOL = 15
        while self.running:
            hdc = None
            try:
                hdc = win32gui.GetDC(0)

                # --- ON CONDITION ---
                (ox, oy), (tr, tg, tb) = ON_CONDITION
                px_on = win32gui.GetPixel(hdc, ox, oy)
                if (px_on & 0xFF, (px_on >> 8) & 0xFF, (px_on >> 16) & 0xFF) != (tr, tg, tb):
                    self._logic_ok = False
                    self._d4_timers.set_visible(False)
                    time.sleep(PIXEL_CHECK_INTERVAL)
                    continue  # il blocco finally rilascerà hdc prima di ripetere il loop

                # --- OFF CONDITIONS ---
                ok = True
                for (fx, fy), (fr, fg, fb) in OFF_CONDITIONS:
                    px_off = win32gui.GetPixel(hdc, fx, fy)
                    if (px_off & 0xFF, (px_off >> 8) & 0xFF, (px_off >> 16) & 0xFF) == (fr, fg, fb):
                        ok = False
                        break

                # --- COLOR CONDITIONS ---
                if ok:
                    bar_match = False
                    for (bx, by), (br, bg, bb) in BAR_CONDITION:
                        px = win32gui.GetPixel(hdc, bx, by)
                        pr, pg, pb = (px & 0xFF), ((px >> 8) & 0xFF), ((px >> 16) & 0xFF)
                        if abs(pr-br) <= TOL and abs(pg-bg) <= TOL and abs(pb-bb) <= TOL:
                            bar_match = True; break

                    dam_match = False
                    for (dx, dy), (dr, dg, db) in DAM_CONDITION:
                        px = win32gui.GetPixel(hdc, dx, dy)
                        pr, pg, pb = (px & 0xFF), ((px >> 8) & 0xFF), ((px >> 16) & 0xFF)
                        if abs(pr-dr) <= TOL and abs(pg-dg) <= TOL and abs(pb-db) <= TOL:
                            dam_match = True; break

                    (shx, shy), (shr, shg, shb) = SQ_HIDE_CONDITION
                    px = win32gui.GetPixel(hdc, shx, shy)
                    pr, pg, pb = (px & 0xFF), ((px >> 8) & 0xFF), ((px >> 16) & 0xFF)
                    sq_hide = abs(pr-shr) <= TOL and abs(pg-shg) <= TOL and abs(pb-shb) <= TOL

                    (ffx, ffy), (ffr, ffg, ffb) = F_CONDITION
                    px = win32gui.GetPixel(hdc, ffx, ffy)
                    pr, pg, pb = (px & 0xFF), ((px >> 8) & 0xFF), ((px >> 16) & 0xFF)
                    f_match = abs(pr-ffr) <= TOL and abs(pg-ffg) <= TOL and abs(pb-ffb) <= TOL

                    matched_color = None
                    for px_x, px_y in C_PIXELS:
                        px_arrow = win32gui.GetPixel(hdc, px_x, px_y)
                        apr, apg, apb = (px_arrow & 0xFF), ((px_arrow >> 8) & 0xFF), ((px_arrow >> 16) & 0xFF)

                        for target_r, target_g, target_b in C_CONDITION:
                            if abs(apr - target_r) <= TOL and abs(apg - target_g) <= TOL and abs(apb - target_b) <= TOL:
                                matched_color = (target_r, target_g, target_b)
                                break

                        if matched_color:
                            break  # Esci anche dal loop esterno se hai già trovato un match

                    self._bar_active         = bar_match
                    self._dam_active         = dam_match
                    self._sq_hide            = sq_hide
                    self._f_condition_active = f_match
                    if matched_color:
                        self._arrow_current_color = matched_color
                    else:
                        self._arrow_current_color = V_COLOR

                self._logic_ok = ok
                self._d4_timers.set_visible(ok)
            except Exception:
                self._logic_ok = False
                self._d4_timers.set_visible(False)
            finally:
                # Garantisce il rilascio dell'HDC in ogni caso:
                # percorso normale, eccezione, o continue nel ramo ON_CONDITION
                if hdc is not None:
                    win32gui.ReleaseDC(0, hdc)
            time.sleep(PIXEL_CHECK_INTERVAL)

    def _is_scroll_lock_on(self):
        return bool(windll.user32.GetKeyState(VK_SCROLL) & 0x0001)

    def _handle_hardware_input(self, active):
        w, a, s, d = [bool(win32api.GetAsyncKeyState(k) & 0x8000) for k in (VK_W, VK_A, VK_S, VK_D)]
        dx, dy = (1 if d else 0) - (1 if a else 0), (1 if s else 0) - (1 if w else 0)
        direction_vec = (dx, dy) if (dx or dy) else None
        any_movement  = w or a or s or d

        if self.macro_main_vk and self.confine_active:
            trigger = bool(win32api.GetAsyncKeyState(self.macro_main_vk) & 0x8000)
            if trigger:
                if not self._macro_trigger_active:
                    for k in self.macro_keys_to_press:
                        self.kb_ctrl.press(k); self.kb_ctrl.release(k)
                    self._macro_trigger_active = True
            else:
                self._macro_trigger_active = False

        if active and (win32api.GetAsyncKeyState(VK_C) & 0x8000):
            win32api.SetCursorPos((self.dot_cx, self.dot_cy + 10))

        return direction_vec, any_movement

    def _render_loop(self):
        while self.running:
            if (win32api.GetAsyncKeyState(VK_ESC) & 0x8000) or (win32api.GetAsyncKeyState(VK_M) & 0x8000):
                self._lbutton_latched = False

            y_state   = bool(win32api.GetAsyncKeyState(VK_Y) & 0x8000)
            lctrl     = bool(win32api.GetAsyncKeyState(VK_LCONTROL) & 0x8000)
            y_clicked = y_state and not self._y_down
            self._y_down = y_state

            active   = self._logic_ok and not lctrl
            slock_on = self._is_scroll_lock_on()

            if not active:
                self._lbutton_latched = False
                if self._was_on:
                    _ulw(self.hwnd_dot,  self.empty_dot,  self.dot_x,  self.dot_y,  WINDOW_SIZE)
                    _ulw(self.hwnd_cres, self.empty_cres, self.cres_x, self.cres_y, ARROW_WIN_SIZE)
                    _ulw(self.hwnd_sq,   self.empty_sq,   SQUARE_X_START, SQUARE_Y_START, self.sq_win_w, self.sq_win_h)
                    self._was_on = False
                    self.confine_active = False
                    self._last_dot_key = self._last_cres_angle = self._last_cres_color = None
                    self._last_cres_show = self._last_ellipse_show = self._last_ellipse_off = None
                    self._last_show_y_dot = self._last_f_active = None
                    self._last_sq_count = -1
                    self._arrow_current_color = V_COLOR
                    if self._current_speed_is_low:
                        self._set_mouse_speed(self._original_mouse_speed)
                        self._current_speed_is_low = False
                time.sleep(0.015); continue

            self._was_on = True
            if y_clicked and slock_on:
                self._lbutton_latched = not self._lbutton_latched
                if self._lbutton_latched:
                    self._macro_activation_time = time.time()

            direction_vec, is_moving = self._handle_hardware_input(active)
            
            if self._lbutton_latched and not y_state:
                if is_moving or lctrl: self._lbutton_latched = False

            lbtn = bool(win32api.GetAsyncKeyState(VK_LBUTTON) & 0x8000)
            m_angle = None
            if lbtn or self._lbutton_latched:
                mx, my = win32api.GetCursorPos()
                mdx, mdy = mx - self.screen_cx, my - self.screen_cy
                if mdx != 0 or mdy != 0:
                    m_angle = math.atan2(mdy, mdx)

            q_angle = (round(m_angle / _CRESCENT_ANGLE_STEP) * _CRESCENT_ANGLE_STEP
                       if m_angle is not None else None)

            arrow_color = self._arrow_current_color
            dot_key = (direction_vec, q_angle, arrow_color)
            if dot_key != self._last_dot_key:
                self._last_dot_frame = _build_dot_canvas(direction_vec, q_angle, arrow_color)
                self._last_dot_key   = dot_key
                _ulw(self.hwnd_dot, self._last_dot_frame, self.dot_x, self.dot_y, WINDOW_SIZE)

            show_cres = lbtn and slock_on
            cres_angle = q_angle if q_angle is not None else 0.0

            if show_cres:
                if not self._current_speed_is_low:
                    self._set_mouse_speed(self.low_sensitivity)
                    self._current_speed_is_low = True
            else:
                if self._current_speed_is_low:
                    self._set_mouse_speed(self._original_mouse_speed)
                    self._current_speed_is_low = False

            cres_color = (CRESCENT_DAM_COLOR if self._dam_active
                          else CRESCENT_BAR_COLOR if self._bar_active
                          else CRESCENT_COLOR)

            show_y_dot          = self._lbutton_latched
            f_active            = self._f_condition_active
            visual_show_cres    = show_cres and (self.crescent_enabled == 1)
            visual_show_ellipse = show_cres  

            self.confine_active = visual_show_ellipse

            DAM_ALERT_WAV = resource_path("dam_alert.wav")
            if self._dam_active and not self._last_dam_active and visual_show_ellipse and self.dam_volume > 0:
                if os.path.exists(DAM_ALERT_WAV):
                    threading.Thread(
                        target=lambda p=DAM_ALERT_WAV: self._play_dam_alert(p),
                        daemon=True
                    ).start()
            self._last_dam_active = self._dam_active

            if (not _angles_close(cres_angle, self._last_cres_angle, _CRESCENT_ANGLE_STEP) or
                cres_color          != self._last_cres_color  or
                visual_show_cres    != self._last_cres_show   or
                visual_show_ellipse != self._last_ellipse_show or
                self.ellipse_y_off  != self._last_ellipse_off or
                show_y_dot          != self._last_show_y_dot  or
                f_active            != self._last_f_active):

                self._last_cres_frame   = _build_crescent_frame(
                    cres_angle, cres_color, visual_show_cres,
                    visual_show_ellipse, self.ellipse_y_off, show_y_dot, f_active)
                self._last_cres_angle   = cres_angle
                self._last_cres_color   = cres_color
                self._last_cres_show    = visual_show_cres
                self._last_ellipse_show = visual_show_ellipse
                self._last_ellipse_off  = self.ellipse_y_off
                self._last_show_y_dot   = show_y_dot
                self._last_f_active     = f_active
                _ulw(self.hwnd_cres, self._last_cres_frame, self.cres_x, self.cres_y, ARROW_WIN_SIZE)

            current_sq_count = (
                (1 + self.press_keys_count)
                if (slock_on and self.macro_enabled and not self._sq_hide and visual_show_ellipse)
                else 0
            )
            if current_sq_count != self._last_sq_count:
                sq_data = (_build_squares_canvas(self.sq_win_w, self.sq_win_h, current_sq_count)
                           if current_sq_count > 0 else self.empty_sq)
                _ulw(self.hwnd_sq, sq_data, SQUARE_X_START, SQUARE_Y_START, self.sq_win_w, self.sq_win_h)
                self._last_sq_count = current_sq_count

            self.confine_active = show_cres
            time.sleep(0.015)

    def _latch_loop(self):
        was_l = was_h = False
        while self.running:
            l_l = self._lbutton_latched
            h_l = l_l and self._is_scroll_lock_on()
            
            if l_l:
                _send_mouse_button(True)
                was_l = True
            elif was_l:
                _send_mouse_button(False)
                was_l = False
                
            if h_l:
                self.kb_ctrl.press('h')
                was_h = True
            elif was_h:
                self.kb_ctrl.release('h')
                was_h = False
                
            time.sleep(0.001 if (l_l or h_l or was_l or was_h) else 0.010)

    def _confine_loop(self):
        radius    = ARROW_WIN_SIZE // 2
        radius_sq = radius * radius
        cx        = self.dot_cx
        cy        = self.dot_cy
        while self.running:
            ml = self.mouse_locked
            if self.confine_active and ml == 1:
                windll.user32.ClipCursor(ctypes.byref(self._clip_rect_circle))
                px, py = win32api.GetCursorPos()
                dx, dy = px - cx, py - cy
                if dx * dx + dy * dy > radius_sq:
                    dist = math.sqrt(dx * dx + dy * dy)
                    windll.user32.SetCursorPos(
                        int(cx + dx / dist * radius),
                        int(cy + dy / dist * radius)
                    )
            elif self.confine_active and ml == 2:
                windll.user32.ClipCursor(ctypes.byref(WIDE_SCREEN_RECT))
            else:
                windll.user32.ClipCursor(None)
                time.sleep(0.010)
                continue
            time.sleep(0.001)

    def run(self, log_queue: queue.Queue):
        log_queue.put(("step", 2))
        threading.Thread(target=self._pixel_check_loop, daemon=True).start()
        threading.Thread(target=self._render_loop,      daemon=True).start()
        threading.Thread(target=self._latch_loop,       daemon=True).start()
        threading.Thread(target=self._confine_loop,     daemon=True).start()

        path_icona = resource_path(ICON_FILE)
        try: img_tray = Image.open(path_icona)
        except: img_tray = Image.new('RGBA', (64, 64), (255, 0, 255, 255))

        def _close():
            windll.user32.ClipCursor(None)
            self._set_mouse_speed(self._original_mouse_speed)
            self._d4_timers.stop()
            os._exit(0)

        def calc_v(p): return max(1, round(self._original_mouse_speed * (p / 100.0)))

        menu = pystray.Menu(
            item('DotPlayerD4', lambda: None, enabled=False),
            pystray.Menu.SEPARATOR,
            item('Alerts', pystray.Menu(
                item('Helltide',    lambda icon, it: self._toggle_alert("ht_alert_volume",  "ht_alert_volume"),  checked=lambda it: self.ht_alert_volume  > 0),
                item('World Boss',  lambda icon, it: self._toggle_alert("wb_alert_volume",  "wb_alert_volume"),  checked=lambda it: self.wb_alert_volume  > 0),
                item('Legions',     lambda icon, it: self._toggle_alert("lg_alert_volume",  "lg_alert_volume"),  checked=lambda it: self.lg_alert_volume  > 0),
                pystray.Menu.SEPARATOR,
                item('Hit Damage',  lambda icon, it: self._toggle_alert("dam_volume",        "dam_volume"),        checked=lambda it: self.dam_volume        > 0),
            )),
            item('Ellipse dot', pystray.Menu(
                item('Off',  lambda: self._save_ini("ellipse_yoffset", 0,    "ellipse_y_off"), checked=lambda it: self.ellipse_y_off == 0,    radio=True),
                item('High', lambda: self._save_ini("ellipse_yoffset", -230, "ellipse_y_off"), checked=lambda it: self.ellipse_y_off == -230, radio=True),
                item('Mid',  lambda: self._save_ini("ellipse_yoffset", -150, "ellipse_y_off"), checked=lambda it: self.ellipse_y_off == -150, radio=True),
                item('Low',  lambda: self._save_ini("ellipse_yoffset", 50,   "ellipse_y_off"), checked=lambda it: self.ellipse_y_off == 50,   radio=True),
            )),
            item('Crescent dot', pystray.Menu(
                item('Off', lambda icon, it: self._save_ini("crescent_dot", 0, "crescent_enabled"), checked=lambda it: self.crescent_enabled == 0, radio=True),
                item('On',  lambda icon, it: self._save_ini("crescent_dot", 1, "crescent_enabled"), checked=lambda it: self.crescent_enabled == 1, radio=True),
            )),
            item('Mouse speed', pystray.Menu(
                item('100%', lambda: self._save_ini("mouse_speed", calc_v(100), "low_sensitivity"), checked=lambda it: self.low_sensitivity == calc_v(100), radio=True),
                item('90%',  lambda: self._save_ini("mouse_speed", calc_v(90),  "low_sensitivity"), checked=lambda it: self.low_sensitivity == calc_v(90),  radio=True),
                item('80%',  lambda: self._save_ini("mouse_speed", calc_v(80),  "low_sensitivity"), checked=lambda it: self.low_sensitivity == calc_v(80),  radio=True),
                item('70%',  lambda: self._save_ini("mouse_speed", calc_v(70),  "low_sensitivity"), checked=lambda it: self.low_sensitivity == calc_v(70),  radio=True),
                item('60%',  lambda: self._save_ini("mouse_speed", calc_v(60),  "low_sensitivity"), checked=lambda it: self.low_sensitivity == calc_v(60),  radio=True),
                item('50%',  lambda: self._save_ini("mouse_speed", calc_v(50),  "low_sensitivity"), checked=lambda it: self.low_sensitivity == calc_v(50),  radio=True),
            )),
            item('Mouse locked', pystray.Menu(
                item('Off',           lambda icon, it: self._save_ini("mouse_locked", 0, "mouse_locked"), checked=lambda it: self.mouse_locked == 0, radio=True),
                item('Center circle', lambda icon, it: self._save_ini("mouse_locked", 1, "mouse_locked"), checked=lambda it: self.mouse_locked == 1, radio=True),
                item('Wide screen',   lambda icon, it: self._save_ini("mouse_locked", 2, "mouse_locked"), checked=lambda it: self.mouse_locked == 2, radio=True),
            )),
            pystray.Menu.SEPARATOR,
            item('Reload settings', lambda: self._load_macro_config()),
            pystray.Menu.SEPARATOR,
            item('Close', lambda: _close()),
        )

        icon = pystray.Icon("D4DotSmall", img_tray, "DotPlayerD4", menu=menu)
        log_queue.put(("done", 2)); log_queue.put(("ready",))
        icon.run()

if __name__ == "__main__":
    _MUTEX = windll.kernel32.CreateMutexW(None, True, "Global\\DotPlayerD4_SingleInstance")
    if windll.kernel32.GetLastError() == 183:
        windll.user32.MessageBoxW(0, "DotPlayerD4 already running.", "DotPlayerD4", 0x1000)
        sys.exit(0)
    _log_q = queue.Queue()
    show_startup_toast(_log_q)
    DotController(_log_q).run(_log_q)