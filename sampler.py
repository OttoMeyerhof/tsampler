"""
τSAMPLER
=======
A 27-pad sampler. Work is organised in projects: on start-up the home page lets you
create a new project or open an existing one. A project is a folder (inside "tSampler Projects"
in your Documents folder) that contains one folder per pad (A1 ... C9) and a project.json
file with its keys, modes and mix. Drop audio files (.wav / .mp3 / .ogg) into a pad's folder
and that pad plays them. The "Home" button brings you back to the home page.

Layout: 3 rows (A, B, C) x 9 columns (1-9), shown as three 3x3 blocks, each with its own colour.
The top two-thirds of the window are the pads, the bottom third is the keymap.

Each pad has one of three modes (click the mode button in the keymap to change it):
  One-shot : plays only while the key is held. Release = stop. Never repeats by itself.
  Sustain  : one press plays the whole sound, even if you let go.
  Loop     : press to start looping, press again to stop.

Several pads can share the same key - they all play together (useful for groups).

The "Mix" button (top right) opens the Mix page: volume, decay (fade-out time) and
overlap for every pad.

Metronome (top right): a red light always blinks on the beat; the button turns the click
sound on/off. Quantize snaps what you play while live looping to the beat grid.

Live looping (pads in the right 3x3 block only): right-click a pad > Live looping.
After a 4-click count-in it records what you play, until you press Left Ctrl. The result
is saved in that pad's folder as loop1.wav, loop2.wav ... (up to 5) and the pad uses it.
On the Mix page, right-click a right-block pad to set its End quantisation (where the
loop ends after your last trigger) and its End mode ("on" or "post").

Sections you may want to edit are marked:   >>> EDIT HERE <<<
Everything below the line "DO NOT NEED TO EDIT" is the program itself.
"""

import array
import collections
import json
import math
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import tkinter as tk
import wave
import webbrowser
from tkinter import filedialog, messagebox
from tkinter import font as tkfont

import numpy as np
import pygame


# =============================================================================
# >>> EDIT HERE <<<   SETTINGS
# =============================================================================

APP_TITLE = "\u03c4Sampler"      # shown in window titles and on the home page (tau + Sampler)
# Name used for files and folders on disk (kept to plain letters so every Windows setup copes).
APP_FILE_NAME = "tSampler"

# Version shown on the home page and in Settings > About. Change it for every release.
APP_VERSION = "0.1.0-alpha"
APP_VERSION_LABEL = "v0.1.0 alpha"
# Where the project lives on GitHub (shown in Settings > About). Put your own address here.
PROJECT_URL = "https://github.com/OttoMeyerhof/tsampler"

# Rows (top to bottom) and columns (left to right).
# Pad names are made from these, e.g. "A1", "C8".
ROW_LETTERS = ["A", "B", "C"]
COLUMN_NUMBERS = [1, 2, 3, 4, 5, 6, 7, 8, 9]

# Every 3 columns form one coloured block.
BLOCK_WIDTH = 3

# Colours of the three blocks, left to right. ONE shade each - it is used everywhere:
# the pad glow, the keymap outlines, the Mix page outlines and faders.
BLOCK_COLORS = ["#2f6fe0",   # block 1: blue
                "#2faa5a",   # block 2: green
                "#e0872f"]   # block 3: orange

# ---- Look and feel ----
# Which colours the program starts in: "light", "dark" or "auto" (follow Windows).
# You can change it any time with the cog button (Settings > General).
DEFAULT_THEME_MODE = "auto"

# Program-wide settings (the chosen theme) are kept in this file next to the program.
APP_SETTINGS_FILE_NAME = "app_settings.json"

# In "auto" mode the program checks the Windows setting this often (milliseconds).
THEME_WATCH_MS = 3000

# Fonts. (If a font is not installed Windows quietly uses another one.)
UI_FONT_FAMILY = "Segoe UI"
HEADING_FONT_FAMILY = "Segoe UI"

# How round the corners are, in pixels (0 = square).
PAD_RADIUS = 18          # pads on the main page
KEYMAP_RADIUS = 12       # keymap cells
MIX_RADIUS = 12          # boxes on the Mix page
BUTTON_RADIUS = 8        # buttons
HOME_RADIUS = 8         # cards on the home page

# The coloured glow around the pads on the main page.
GLOW_LAYERS = 8          # more layers = smoother glow
GLOW_SIZE_RATIO = 0.11   # glow size compared to the pad (0.11 = 11 %)
GLOW_MAX_PX = 16         # biggest glow, in pixels
GLOW_FALLOFF = 1.7       # higher = the glow fades faster towards the outside
GLOW_EMPTY = 0.14        # glow strength of a pad with no sound   (0 = none, 1 = full)
GLOW_IDLE = 0.55         # glow strength of a pad with a sound
GLOW_ACTIVE = 1.0        # glow strength while the pad is playing
KEYMAP_OUTLINE_THICKNESS = 2   # outline of the keymap cells (pixels)

# Size of the home page and Settings windows.
HOME_WIDTH = 1000
HOME_HEIGHT = 640
HOME_MIN_WIDTH = 860
HOME_MIN_HEIGHT = 560
HOME_SIDEBAR_WIDTH = 250
SETTINGS_WIDTH = 720
SETTINGS_HEIGHT = 600

# The two colour themes. Every colour in the program is one of these names, so you can
# restyle everything here.
#   Dark  - inspired by FL Studio:  charcoal panels, orange accent.
#   Light - inspired by Ableton Live: a family of mid greys, orange accent.
THEME_MODES = ("light", "dark", "auto")

THEME_DARK = {
    # window, bars and panels
    "bg": "#2a2e33", "bar": "#353a40", "cell": "#23272b", "menu_bg": "#2f343a",
    "field": "#1d2023", "field_line": "#444b53", "line": "#1c1f22",
    # buttons and text
    "btn": "#454c54", "btn_hover": "#525a63", "btn_hi": "#5b646e", "btn_text": "#e3e7eb",
    "accent": BLOCK_COLORS[2], "accent_hover": "#eb9a4a", "accent_text": "#1a1208",
    "text": "#d8dde2", "muted": "#8a929a",
    "listen": "#8a6410", "listen_text": "#ffffff",
    # pads on the main page
    "pad_body": "#0b0c0d", "pad_text": "#f1f3f5", "pad_muted": "#8f979f",
    # Mix page
    "mix_box": "#000000", "mix_text": "#d8dde2", "mix_muted": "#8a929a",
    "mix_field": "#161616", "mix_btn": "#1c1c1c", "mix_btn_hover": "#2a2a2a",
    "slider_slot": "#2a2f34", "slider_cap": "#e4e7ea", "slider_edge": "#ffffff",
    "slider_ridge": "#8a9097",
    # beat light, messages
    "led_on": "#ff3b3b", "led_off": "#4a1a1a", "led_ring": "#1c1f22",
    "good": "#6fcf97", "bad": "#ff7a7a", "warn": "#ffb347", "rec": "#ff5252",
    # home page (same family of colours as the sampler)
    "home_bg": "#2a2e33", "home_side": "#23272b", "home_card": "#353a40",
    "home_card_hover": "#3e444b", "home_line": "#444b53", "home_field": "#1d2023",
    "home_text": "#e3e7eb", "home_muted": "#8a929a",
    "home_accent": "#2457b8", "home_accent_hover": "#2f6fe0", "home_accent_text": "#ffffff",
}

THEME_LIGHT = {
    "bg": "#cbcbcb", "bar": "#dcdcdc", "cell": "#e4e4e4", "menu_bg": "#ececec",
    "field": "#f4f4f4", "field_line": "#a3a3a3", "line": "#a4a4a4",
    "btn": "#bcbcbc", "btn_hover": "#adadad", "btn_hi": "#a2a2a2", "btn_text": "#161616",
    "accent": BLOCK_COLORS[2], "accent_hover": "#eb9a4a", "accent_text": "#1a1208",
    "text": "#1b1b1b", "muted": "#5a5a5a",
    "listen": "#e8b84a", "listen_text": "#1a1208",
    "pad_body": "#121212", "pad_text": "#f1f3f5", "pad_muted": "#8f979f",
    "mix_box": "#f3f3f3", "mix_text": "#1b1b1b", "mix_muted": "#5a5a5a",
    "mix_field": "#ffffff", "mix_btn": "#dadada", "mix_btn_hover": "#cbcbcb",
    "slider_slot": "#2a2a2a", "slider_cap": "#1a1a1a", "slider_edge": "#000000",
    "slider_ridge": "#7a7a7a",
    "led_on": "#ff3b3b", "led_off": "#7a3b3b", "led_ring": "#6a6a6a",
    "good": "#2e7d4f", "bad": "#b3261e", "warn": "#b45f00", "rec": "#c62828",
    "home_bg": "#cbcbcb", "home_side": "#dcdcdc", "home_card": "#e4e4e4",
    "home_card_hover": "#ececec", "home_line": "#a4a4a4", "home_field": "#f4f4f4",
    "home_text": "#1b1b1b", "home_muted": "#5a5a5a",
    "home_accent": "#2457b8", "home_accent_hover": "#2f6fe0", "home_accent_text": "#ffffff",
}

# File types a pad folder may contain.
AUDIO_EXTENSIONS = (".wav", ".mp3", ".ogg")

# ---- Projects ----
# Every project is a folder inside this folder, which is created inside your Documents folder.
# The project folder is named after the project and contains the pad folders A1 ... C9.
PROJECTS_FOLDER_NAME = APP_FILE_NAME + " Projects"
# Earlier versions kept projects in a folder with this name next to the program. If it is found,
# the home page offers to copy those projects into the new place.
OLD_PROJECTS_FOLDER_NAME = "projects"

# File inside each project folder that remembers its keys, modes, mix, tempo ...
PROJECT_FILE_NAME = "project.json"

# Longest project name allowed (number of characters).
MAX_PROJECT_NAME_LENGTH = 60

# Old versions kept everything in a "samples" folder and a "keymap.json" file next to the
# program. If they exist, the home page offers to import them as a project.
LEGACY_SAMPLES_FOLDER_NAME = "samples"
LEGACY_KEYMAP_FILE_NAME = "keymap.json"

# How many sounds can play at the same time.
MAX_SIMULTANEOUS_SOUNDS = 96   # how many sounds can play at the same moment.
                               # When they are all in use, the OLDEST one is cut off.

# If a sound is still 'playing' this many seconds after it should have finished, the program
# decides the sound card stopped working and restarts the audio by itself.
STALL_GRACE_SECONDS = 2.0
# How many copies of the SAME pad may sound at once (they build up when Overlap is ticked and
# you hit a pad again before its sound has ended). A new copy fades out the pad's oldest one.
# Short drum sounds end before this matters; raise it for long, layered sounds.
MAX_COPIES_PER_PAD = 8
COPY_FADE_MS = 30        # how quickly the oldest copy fades out (milliseconds)

# The silent heartbeat stream must move at least this often (seconds), or audio is restarted.
STALL_SECONDS = 1.0

# Window: starts at 16:9. Everything stretches to fill the window at any size.
WINDOW_WIDTH = 1280
WINDOW_HEIGHT = 720          # 1280 x 720 = 16:9
MIN_WIDTH = 1120
MIN_HEIGHT = 630             # 1120 x 630 = 16:9 (wide enough for the top bar buttons)

# How the window is split: pads get 2 parts, keymap gets 1 part (= two-thirds / one-third).
PAD_AREA_WEIGHT = 2
KEYMAP_AREA_WEIGHT = 1

# Key that switches fullscreen on/off (Esc also leaves fullscreen).
FULLSCREEN_KEY = "f11"

# Live reload: when switched on, the samples are re-checked this often (milliseconds).
# 1000 = every 1 second. Sounds that are currently playing are NOT interrupted.
LIVE_RELOAD_INTERVAL_MS = 1000

# ---- Mix page defaults (each pad can be changed individually on the Mix page) ----
# Volume of every pad, in percent (0 - 100).
DEFAULT_VOLUME = 100

# Decay = how long a sound takes to fade out after it is turned off (key released in
# One-shot, or pressed again in Loop). In milliseconds. 0 = cut instantly; a tiny
# value like 40 avoids clicks.
DEFAULT_DECAY_MS = 40

# Right end of the decay slider and the largest decay you can type in (milliseconds).
DECAY_MAX_MS = 5000

# Overlap (Sustain mode only): True = pressing again while the sound is still playing
# plays a second copy on top. False = the old copy is stopped and the sound restarts.
DEFAULT_OVERLAP = True

# Right-click on a pad shows the audio files in its folder so you can pick one.
# This is the most files it lists (the first ones in alphabetical order).
MAX_SOUND_CHOICES = 6

# ---- Metronome and live looping ----
# Tempo the metronome starts at, and the range you may type in (beats per minute).
DEFAULT_BPM = 120
BPM_MIN = 30
BPM_MAX = 300

# The metronome click sound.
CLICK_FREQ_HZ = 1000
CLICK_LENGTH_MS = 30
CLICK_VOLUME = 0.6

# How long the red beat light stays bright on each beat (milliseconds).
BEAT_FLASH_MS = 90

# Live looping: how many clicks you hear before recording starts (recording begins on
# the beat after the last click), and whether those clicks sound even if the metronome is off.
COUNT_IN_BEATS = 4
COUNT_IN_CLICKS_ALWAYS = True

# Which 3x3 block may live loop: 0 = left, 1 = middle, 2 = right.
LIVE_LOOP_BLOCK = 2

# Loops are saved in the pad's folder as loop1.wav, loop2.wav ... up to this many per pad.
# (5 loops + the pad's original sound = the 6 choices in the right-click list.)
MAX_LOOPS_PER_PAD = 5
LOOP_FILE_PREFIX = "loop"

# Key that stops live-loop recording (lower-case key name). It cannot be assigned to a pad.
STOP_RECORDING_KEY = "control_l"

# Quantize choices, measured in beats: "1" = a whole beat, "1/2" = half a beat,
# "1/4" = a quarter of a beat ... "Off" = no quantizing.
# Each entry is (text shown, fraction of a beat).
QUANTIZE_CHOICES = [("Off", 0), ("1", 1), ("1/2", 1 / 2), ("1/4", 1 / 4),
                    ("1/8", 1 / 8), ("1/16", 1 / 16), ("1/32", 1 / 32)]
DEFAULT_QUANTIZE = "1/4"

# End quantisation of every live-loop pad until you change it on the Mix page
# (right-click the pad). It decides where a loop ends after your last trigger.
DEFAULT_END_QUANTIZE = "1"

# End mode of every live-loop pad until you change it on the Mix page (right-click the pad):
#   "post" = the loop always ends at the first end-quantisation point AFTER your last trigger.
#   "on"   = if your last trigger is exactly on an end-quantisation point, the loop ends right
#            there (that last trigger then sounds at the very start of the loop, on the repeat).
#            If it is not on a point, the loop ends at the next one, like "post".
DEFAULT_END_MODE = "on"

# Audio output: the sample rate (Hz) the mixer asks your sound card for, and its buffer size.
# If your sound card is set to 48000 Hz, 48000 may suit it better.
AUDIO_FREQUENCY = 44100
AUDIO_BUFFER = 512

# Windows has several audio systems. The program tries them in this order and uses the first
# that works ("" = let the program choose by itself). If one of them gives you trouble, move
# it to the end of the list or delete it.
AUDIO_DRIVERS = ["", "directsound", "winmm", "wasapi"]

# True = the program reads the sample rate written inside each .wav file itself and converts
# it exactly to the mixer's rate, so every sound plays at its correct pitch.
# False = leave the conversion to the sound library.
CONVERT_SAMPLE_RATE = True

# Beat timing precision: the beat clock wakes up this many milliseconds early and then
# waits exactly. Larger = more precise, a little more CPU. 0 = off.
TIMING_SPIN_MS = 12

# Mix page look: boxes have an outline in their block colour (no glow).
MIX_OUTLINE_THICKNESS = 2   # pixels

# The three modes, in the order the mode button cycles through them.
# (internal name, text shown on screen)
MODES = [
    ("oneshot", "One-shot"),
    ("sustain", "Sustain"),
    ("loop", "Loop"),
]

# Look of the mode button for each mode (see BUTTON_VARIANTS): grey, lighter grey, orange.
MODE_VARIANTS = {"oneshot": "normal", "sustain": "hi", "loop": "on"}

# Spacing (in pixels) between pads, and the extra gap between the three blocks.
PAD_SPACING = 2
BLOCK_SPACING = 18

# Text sizes: smallest and largest allowed (they grow with the window).
PAD_FONT_MIN = 9
PAD_FONT_MAX = 30
KEYMAP_FONT_MIN = 8
KEYMAP_FONT_MAX = 16

# =============================================================================
# DO NOT NEED TO EDIT BELOW THIS LINE
# =============================================================================


def program_folder():
    """Folder next to the .exe (or next to this script when run as Python)."""
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


def documents_folder():
    """The user's Documents folder (also when Windows has moved it, e.g. to OneDrive)."""
    if sys.platform.startswith("win"):
        try:
            import ctypes
            buffer = ctypes.create_unicode_buffer(260)
            if ctypes.windll.shell32.SHGetFolderPathW(0, 5, 0, 0, buffer) == 0 and buffer.value:
                return buffer.value
        except Exception:
            pass
    folder = os.path.join(os.path.expanduser("~"), "Documents")
    return folder if os.path.isdir(folder) else os.path.expanduser("~")


def data_folder():
    """Where the program keeps its own settings and log (not your projects)."""
    if sys.platform.startswith("win") and os.environ.get("APPDATA"):
        folder = os.path.join(os.environ["APPDATA"], APP_FILE_NAME)
    else:
        folder = os.path.join(os.path.expanduser("~"), ".tsampler")
    try:
        os.makedirs(folder, exist_ok=True)
    except OSError:
        return program_folder()
    return folder


BASE_DIR = program_folder()
DATA_DIR = data_folder()
PROJECTS_DIR = os.path.join(documents_folder(), PROJECTS_FOLDER_NAME)
OLD_PROJECTS_DIR = os.path.join(BASE_DIR, OLD_PROJECTS_FOLDER_NAME)
LEGACY_SAMPLES_DIR = os.path.join(BASE_DIR, LEGACY_SAMPLES_FOLDER_NAME)
LEGACY_KEYMAP_PATH = os.path.join(BASE_DIR, LEGACY_KEYMAP_FILE_NAME)
APP_SETTINGS_PATH = os.path.join(DATA_DIR, APP_SETTINGS_FILE_NAME)
OLD_APP_SETTINGS_PATH = os.path.join(BASE_DIR, APP_SETTINGS_FILE_NAME)   # earlier versions

PAD_NAMES = [f"{r}{c}" for r in ROW_LETTERS for c in COLUMN_NUMBERS]
MODE_NAMES = [m[0] for m in MODES]
MODE_TEXT = dict(MODES)

# Keys that can never be assigned to a pad (lower case key names).
RESERVED_KEYS = ("shift_l", STOP_RECORDING_KEY)
RESERVED_NAMES = {"shift_l": "Left Shift", "control_l": "Left Ctrl"}

QUANT_VALUES = dict(QUANTIZE_CHOICES)                                  # "1/4" -> 0.25
QUANT_LABELS = [label for label, _ in QUANTIZE_CHOICES]
END_QUANT_LABELS = [label for label, value in QUANTIZE_CHOICES if value > 0]

# Matches loop files such as loop1.wav
LOOP_FILE_RE = re.compile(rf"^{re.escape(LOOP_FILE_PREFIX)}(\d+)\.[^.]+$", re.IGNORECASE)


def block_of(pad_name):
    """Which colour block (0, 1, 2) a pad belongs to."""
    column = int(pad_name[1:])
    return (COLUMN_NUMBERS.index(column)) // BLOCK_WIDTH


def key_label(keysym):
    """Nice text for a key, e.g. 'q' -> 'Q', 'space' -> 'Space'."""
    if not keysym:
        return "-"
    if len(keysym) == 1:
        return keysym.upper()
    return keysym.replace("_", " ").title()


def open_folder(path):
    """Open a folder in the file explorer."""
    try:
        if sys.platform.startswith("win"):
            os.startfile(path)  # noqa
        elif sys.platform == "darwin":
            subprocess.Popen(["open", path])
        else:
            subprocess.Popen(["xdg-open", path])
    except Exception:
        pass


# =============================================================================
# LIVE LOOP ENGINE  (turns what you played into one looping audio file)
# =============================================================================
# LOOK AND FEEL  (colour themes and the rounded widgets everything is built from)
# =============================================================================

def hex_to_rgb(color):
    color = color.lstrip("#")
    return tuple(int(color[i:i + 2], 16) for i in (0, 2, 4))


def rgb_to_hex(rgb):
    return "#%02x%02x%02x" % tuple(max(0, min(255, int(round(v)))) for v in rgb)


def blend(color_a, color_b, amount):
    """Mix two colours. amount 0 = color_a, 1 = color_b."""
    a, b = hex_to_rgb(color_a), hex_to_rgb(color_b)
    return rgb_to_hex([a[i] + (b[i] - a[i]) * amount for i in range(3)])


def system_prefers_dark():
    """True when the operating system is set to a dark theme (this is what 'Auto' follows)."""
    try:
        if sys.platform.startswith("win"):
            import winreg
            key = winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                                 r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize")
            value, _kind = winreg.QueryValueEx(key, "AppsUseLightTheme")
            winreg.CloseKey(key)
            return value == 0
        if sys.platform == "darwin":
            out = subprocess.run(["defaults", "read", "-g", "AppleInterfaceStyle"],
                                 capture_output=True, text=True, timeout=2)
            return "dark" in out.stdout.lower()
    except Exception:
        pass
    return True


def set_titlebar_dark(window, dark):
    """Windows 10/11 only: makes the window's title bar dark or light to match the theme."""
    if not sys.platform.startswith("win"):
        return
    try:
        import ctypes
        window.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(window.winfo_id())
        value = ctypes.c_int(1 if dark else 0)
        for attribute in (20, 19):   # 20 = Windows 11 / newer Windows 10, 19 = older Windows 10
            ctypes.windll.dwmapi.DwmSetWindowAttribute(
                hwnd, attribute, ctypes.byref(value), ctypes.sizeof(value))
    except Exception:
        pass


class Theme:
    """The colours currently in use. Look a colour up with THEME["name"]."""

    def __init__(self):
        self.mode = DEFAULT_THEME_MODE      # what the user chose: "light", "dark" or "auto"
        self.name = "dark"                  # what is actually shown: "light" or "dark"
        self.tokens = dict(THEME_DARK)
        self.set_mode(self.mode)

    @staticmethod
    def resolve(mode):
        if mode == "light":
            return "light"
        if mode == "dark":
            return "dark"
        return "dark" if system_prefers_dark() else "light"

    def set_mode(self, mode):
        """Choose a mode. Returns True when the colours on screen have to change."""
        if mode not in THEME_MODES:
            mode = DEFAULT_THEME_MODE
        self.mode = mode
        name = self.resolve(mode)
        changed = name != self.name
        self.name = name
        self.tokens = dict(THEME_DARK if name == "dark" else THEME_LIGHT)
        return changed

    def __getitem__(self, key):
        return self.tokens[key]

    def color(self, value):
        """A colour name from the theme, or a plain #rrggbb colour passed through."""
        return value if value.startswith("#") else self.tokens[value]


class Skin:
    """Remembers which widgets use which theme colours, so that a theme change can
    repaint every one of them while the program is running."""

    def __init__(self):
        self.painted = {}    # widget path -> (widget, {option: colour name})
        self.hooks = []      # (widget, function that redraws it)
        self.windows = {}    # window path -> window (for the dark title bar)

    @staticmethod
    def alive(widget):
        try:
            return bool(widget.winfo_exists())
        except tk.TclError:
            return False

    def paint(self, widget, **options):
        """Colour a normal Tk widget:  SKIN.paint(label, bg="bar", fg="muted")"""
        self.painted[str(widget)] = (widget, options)
        self.configure(widget, options)
        return widget

    @staticmethod
    def configure(widget, options):
        try:
            widget.configure(**{k: THEME.color(v) for k, v in options.items()})
        except tk.TclError:
            pass

    def hook(self, widget, redraw):
        """Register a widget that draws itself: redraw() is called on every theme change."""
        self.hooks.append((widget, redraw))

    def watch_window(self, window):
        self.windows[str(window)] = window
        set_titlebar_dark(window, THEME.name == "dark")

    def apply(self):
        """Repaint everything with the current theme."""
        for path, (widget, options) in list(self.painted.items()):
            if self.alive(widget):
                self.configure(widget, options)
            else:
                del self.painted[path]
        keep = []
        for widget, redraw in self.hooks:
            if self.alive(widget):
                keep.append((widget, redraw))
                try:
                    redraw()
                except tk.TclError:
                    pass
        self.hooks = keep
        for path, window in list(self.windows.items()):
            if self.alive(window):
                set_titlebar_dark(window, THEME.name == "dark")
            else:
                del self.windows[path]


THEME = Theme()
SKIN = Skin()


def style_window(window):
    """Give a window the theme background and a matching title bar."""
    SKIN.paint(window, bg="bg")
    SKIN.watch_window(window)


def make_menu(parent):
    """A right-click / drop-down menu in the current theme."""
    return tk.Menu(parent, tearoff=0, bd=0, relief="flat", bg=THEME["menu_bg"],
                   fg=THEME["text"], activebackground=THEME["accent"],
                   activeforeground=THEME["accent_text"], disabledforeground=THEME["muted"],
                   font=(UI_FONT_FAMILY, 9))


def rounded_points(x1, y1, x2, y2, r):
    """Corner points of a rounded rectangle (draw with create_polygon(..., smooth=True))."""
    r = max(0, min(r, (x2 - x1) / 2, (y2 - y1) / 2))
    return [x1 + r, y1, x1 + r, y1, x2 - r, y1, x2 - r, y1, x2, y1, x2, y1 + r, x2, y1 + r,
            x2, y2 - r, x2, y2 - r, x2, y2, x2 - r, y2, x2 - r, y2, x1 + r, y2, x1 + r, y2,
            x1, y2, x1, y2 - r, x1, y2 - r, x1, y1 + r, x1, y1 + r, x1, y1]


def cog_points(cx, cy, radius, teeth=8):
    """The outline of a cog wheel."""
    step = 2 * math.pi / teeth
    r_in = radius * 0.74
    points = []
    for k in range(teeth):
        a = k * step
        for da, r in ((-0.30 * step, r_in), (-0.17 * step, radius),
                      (0.17 * step, radius), (0.30 * step, r_in)):
            points += [cx + r * math.cos(a + da), cy + r * math.sin(a + da)]
    return points


def draw_pad_mark(canvas, cx, cy, cell, gap, colors):
    """A small 3x3 grid of rounded squares (the program's logo)."""
    total = cell * 3 + gap * 2
    for row in range(3):
        for col in range(3):
            x = cx - total / 2 + col * (cell + gap)
            y = cy - total / 2 + row * (cell + gap)
            canvas.create_polygon(rounded_points(x, y, x + cell, y + cell, cell * 0.3),
                                  smooth=True, fill=colors[(row * 3 + col) % len(colors)],
                                  outline="")


# What each button style looks like: (fill, fill when hovered, text, outline or None).
# Every entry is a colour name from the theme.
BUTTON_VARIANTS = {
    "normal": ("btn", "btn_hover", "btn_text", None),
    "hi": ("btn_hi", "btn_hover", "btn_text", None),
    "on": ("accent", "accent_hover", "accent_text", None),
    "field": ("field", "btn_hover", "text", "field_line"),
    "listen": ("listen", "listen", "listen_text", None),
    "mixbtn": ("mix_btn", "mix_btn_hover", "mix_text", None),
    "side": ("bar", "btn", "text", None),
    "side_on": ("btn", "btn", "text", None),
    "nav": ("home_side", "home_card_hover", "home_text", None),
    "nav_on": ("home_accent", "home_accent", "home_accent_text", None),
    "home_primary": ("home_accent", "home_accent_hover", "home_accent_text", None),
    "home_secondary": ("home_card", "home_card_hover", "home_text", "home_line"),
}


class RoundButton(tk.Canvas):
    """A rounded button. Its colours come from the current theme and change with it."""

    def __init__(self, parent, text="", command=None, variant="normal", icon=None, font=None,
                 radius=None, padx=12, pady=6, anchor="center", stretch=False, height=None,
                 texts=None, size=None, fg=None, bg_token="bar", press=None, release=None):
        super().__init__(parent, width=1, height=1, highlightthickness=0, bd=0, cursor="hand2")
        self._text = text
        self.command = command
        self.variant = variant
        self.icon = icon
        self.font = font or (UI_FONT_FAMILY, 9)
        self.radius = BUTTON_RADIUS if radius is None else radius
        self.padx, self.pady = padx, pady
        self.anchor = anchor
        self.stretch = stretch          # True: the button fills the space its grid cell gives it
        self.fixed_height = height
        self.texts = texts              # all texts the button may show (reserves the widest)
        self.size = size                # square icon button of this many pixels
        self.fg = fg
        self.bg_token = bg_token
        self.press, self.release = press, release
        self.enabled = True
        self._hover = False
        self._down = False
        self._fit()
        self.bind("<Configure>", lambda e: self.redraw())
        self.bind("<Enter>", self._enter)
        self.bind("<Leave>", self._leave)
        self.bind("<ButtonPress-1>", self._press)
        self.bind("<ButtonRelease-1>", self._release)
        SKIN.hook(self, self.redraw)

    # ---- size
    def _fit(self):
        if self.stretch:
            font = tkfont.Font(font=self.font)
            tk.Canvas.configure(self, height=self.fixed_height or font.metrics("linespace") + 4)
            return
        font = tkfont.Font(font=self.font)
        candidates = self.texts or [self._text]
        text_w = max((font.measure(t) for t in candidates), default=0)
        icon_w = 16 if self.icon else 0
        gap = 7 if (self.icon and text_w) else 0
        height = font.metrics("linespace") + 2 * self.pady
        width = text_w + icon_w + gap + 2 * self.padx
        if self.size:
            width = height = self.size
        tk.Canvas.configure(self, width=width, height=height)

    # ---- changing the button afterwards:  button.config(text="...", variant="on")
    def configure(self, cnf=None, **kw):
        if cnf:
            kw.update(cnf)
        refit = False
        if "text" in kw:
            self._text = kw.pop("text")
            refit = True
        if "font" in kw:
            self.font = kw.pop("font")
            refit = True
        if "variant" in kw:
            self.variant = kw.pop("variant")
        if "fg" in kw:
            self.fg = kw.pop("fg")
        if "state" in kw:
            self.enabled = kw.pop("state") != "disabled"
        if "command" in kw:
            self.command = kw.pop("command")
        for ignored in ("bg", "activebackground", "activeforeground"):
            kw.pop(ignored, None)
        if kw:
            tk.Canvas.configure(self, **kw)
        if refit:
            self._fit()
        self.redraw()

    config = configure

    # ---- drawing
    def redraw(self):
        w, h = self.winfo_width(), self.winfo_height()
        if w <= 2 or h <= 2:
            return
        self.delete("all")
        fill_name, hover_name, text_name, outline_name = BUTTON_VARIANTS[self.variant]
        fill = THEME[hover_name] if (self._hover and self.enabled) else THEME[fill_name]
        if self._down and self.enabled:
            fill = blend(fill, "#000000", 0.18)
        outline = THEME[outline_name] if outline_name else fill
        text_color = self.fg or THEME[text_name]
        if not self.enabled:
            text_color = THEME["muted"]
        tk.Canvas.configure(self, bg=THEME[self.bg_token])
        self.create_polygon(rounded_points(1, 1, w - 1, h - 1, self.radius), smooth=True,
                            fill=fill, outline=outline, width=1)

        icon_r = 7
        cy = h / 2
        if self.icon and not self._text:
            self._draw_icon(w / 2, cy, icon_r + 1, text_color, fill)
        elif self.icon:
            self._draw_icon(self.padx + icon_r, cy, icon_r, text_color, fill)
            self.create_text(self.padx + 2 * icon_r + 7, cy, text=self._text, anchor="w",
                             fill=text_color, font=self.font)
        elif self._text:
            if self.anchor == "w":
                self.create_text(self.padx, cy, text=self._text, anchor="w",
                                 fill=text_color, font=self.font)
            else:
                self.create_text(w / 2, cy, text=self._text, anchor="center",
                                 fill=text_color, font=self.font)

    def _draw_icon(self, cx, cy, radius, color, hole):
        if self.icon == "cog":
            self.create_polygon(cog_points(cx, cy, radius), fill=color, outline=color)
            hole_r = radius * 0.36
            self.create_oval(cx - hole_r, cy - hole_r, cx + hole_r, cy + hole_r,
                             fill=hole, outline=hole)

    # ---- mouse
    def _enter(self, _event):
        self._hover = True
        self.redraw()

    def _leave(self, _event):
        self._hover = False
        self._down = False
        self.redraw()

    def _press(self, _event):
        if not self.enabled:
            return
        self._down = True
        self.redraw()
        if self.press:
            self.press()

    def _release(self, event):
        was_down = self._down
        self._down = False
        self.redraw()
        if not self.enabled:
            return
        if self.release:
            self.release()
        inside = 0 <= event.x <= self.winfo_width() and 0 <= event.y <= self.winfo_height()
        if was_down and inside and self.command:
            self.command()


class DropDown(RoundButton):
    """A button that opens a menu of choices and shows the one picked."""

    ARROW = "  ▾"

    def __init__(self, parent, values, value, on_change, **kw):
        self.values = list(values)
        self.value = value
        self.on_change = on_change
        super().__init__(parent, text=f"{value}{self.ARROW}",
                         texts=[f"{v}{self.ARROW}" for v in self.values],
                         command=self.open_menu, **kw)

    def open_menu(self):
        menu = make_menu(self)
        for v in self.values:
            mark = "✓  " if v == self.value else "      "
            menu.add_command(label=mark + str(v), command=lambda v=v: self.choose(v))
        try:
            menu.tk_popup(self.winfo_rootx(), self.winfo_rooty() + self.winfo_height())
        finally:
            menu.grab_release()

    def choose(self, value):
        self.set(value)
        self.on_change(value)

    def set(self, value):
        self.value = value
        self.config(text=f"{value}{self.ARROW}")


class RoundedBox(tk.Canvas):
    """A rounded panel. Put widgets in  box.inner .
    fit=True : the box is as big as what is inside it.
    fit=False: the box fills the space it is given and the inside stretches with it."""

    def __init__(self, parent, fill="cell", outline=None, thickness=1, radius=10, pad=6,
                 fit=False, outer="bg", height=None):
        # A fit box starts big enough for its contents to be shown (tk only shows a canvas
        # window that is inside the canvas), then shrinks to exactly fit them.
        super().__init__(parent, width=300 if fit else 1, height=height or (300 if fit else 1),
                         highlightthickness=0, bd=0)
        self.fill, self.outline = fill, outline
        self.thickness, self.radius, self.pad = thickness, radius, pad
        self.fit, self.outer = fit, outer
        self.box_w, self.box_h = 1, 1
        self.inner = tk.Frame(self, bd=0, highlightthickness=0)
        self.window = self.create_window(pad, pad, window=self.inner, anchor="nw")
        if fit:
            self.inner.bind("<Configure>", self._on_inner_resize)
        else:
            self.bind("<Configure>", self._on_resize)
        SKIN.hook(self, self.redraw)
        self.redraw()

    def _on_inner_resize(self, _event):
        self.box_w = self.inner.winfo_reqwidth() + 2 * self.pad
        self.box_h = self.inner.winfo_reqheight() + 2 * self.pad
        tk.Canvas.configure(self, width=self.box_w, height=self.box_h)
        self.redraw()

    def _on_resize(self, event):
        self.box_w, self.box_h = event.width, event.height
        self.itemconfigure(self.window, width=max(1, event.width - 2 * self.pad),
                           height=max(1, event.height - 2 * self.pad))
        self.redraw()

    def redraw(self):
        self.delete("box")
        fill = THEME.color(self.fill)
        outline = THEME.color(self.outline) if self.outline else fill
        half = self.thickness / 2
        self.create_polygon(rounded_points(half, half, self.box_w - half, self.box_h - half,
                                           self.radius),
                            smooth=True, fill=fill, outline=outline, width=self.thickness,
                            tags="box")
        self.tag_lower("box")
        tk.Canvas.configure(self, bg=THEME[self.outer])
        self.inner.configure(bg=fill)


class PadButton(tk.Canvas):
    """One pad on the main page: a black rounded square with a glow of its block colour."""

    def __init__(self, parent, color):
        super().__init__(parent, width=1, height=1, highlightthickness=0, bd=0, cursor="hand2")
        self.color = color
        self.pad_state = "empty"          # "empty" (no sound) / "idle" / "active" (playing)
        self.info = ("", "", "", "")      # pad name, key, mode, file
        self.font_size = 12
        self.bind("<Configure>", lambda e: self.redraw())
        SKIN.hook(self, self.redraw)

    def set_state(self, state):
        if state != self.pad_state:
            self.pad_state = state
            self.redraw()

    def set_info(self, name, key_text, mode_text, file_text):
        info = (name, key_text, mode_text, file_text)
        if info != self.info:
            self.info = info
            self.redraw()

    def set_font_size(self, size):
        if size != self.font_size:
            self.font_size = size
            self.redraw()

    def redraw(self):
        w, h = self.winfo_width(), self.winfo_height()
        if w < 24 or h < 24:
            return
        self.delete("all")
        page = THEME["bg"]
        tk.Canvas.configure(self, bg=page)

        glow = max(4, min(GLOW_MAX_PX, int(min(w, h) * GLOW_SIZE_RATIO)))
        strength = {"empty": GLOW_EMPTY, "idle": GLOW_IDLE, "active": GLOW_ACTIVE}[self.pad_state]
        x1, y1, x2, y2 = glow, glow, w - glow, h - glow

        # The glow: rounded outlines from the outside in, each one a little brighter.
        for i in range(GLOW_LAYERS):
            reach = glow * (GLOW_LAYERS - i) / GLOW_LAYERS
            amount = strength * ((i + 1) / (GLOW_LAYERS + 1)) ** GLOW_FALLOFF
            self.create_polygon(
                rounded_points(x1 - reach, y1 - reach, x2 + reach, y2 + reach,
                               PAD_RADIUS + reach),
                smooth=True, fill=blend(page, self.color, amount), outline="")

        body = THEME["pad_body"]
        if self.pad_state == "active":
            body = blend(body, self.color, 0.20)
        edge = blend(body, self.color, {"empty": 0.22, "idle": 0.6, "active": 1.0}[self.pad_state])
        self.create_polygon(rounded_points(x1, y1, x2, y2, PAD_RADIUS), smooth=True,
                            fill=body, outline=edge, width=2 if self.pad_state == "active" else 1)

        # Text: name, then key and mode, then file name.
        name, key_text, mode_text, file_text = self.info
        s = self.font_size
        small = max(7, s - 3)
        tiny = max(7, s - 4)
        heights = (int(s * 1.8), int(small * 1.7), int(tiny * 1.7))
        top = h / 2 - sum(heights) / 2
        name_color = THEME["pad_muted"] if self.pad_state == "empty" else THEME["pad_text"]
        rows = ((name, (UI_FONT_FAMILY, s, "bold"), name_color),
                (f"[{key_text}]  {mode_text}" if name else "", (UI_FONT_FAMILY, small),
                 THEME["pad_text"]),
                (file_text, (UI_FONT_FAMILY, tiny), THEME["pad_muted"]))
        y = top
        for (text, font, color), height in zip(rows, heights):
            if text:
                self.create_text(w / 2, y + height / 2, text=text, font=font, fill=color)
            y += height


class FaderSlider(tk.Canvas):
    """A horizontal fader: a slot with a filled part and a rounded cap with grip lines.
    Drag the cap. Click in the slot and the cap drifts towards the click; Shift+click jumps."""

    CAP_W = 18

    def __init__(self, parent, maximum, value, command, color, width=120, height=24,
                 bg_token="mix_box"):
        super().__init__(parent, width=width, height=height, highlightthickness=0, bd=0,
                         cursor="hand2")
        self.maximum = maximum
        self.value = max(0, min(maximum, int(value)))
        self.command = command          # called with the new number when the user moves the fader
        self.color = color
        self.bg_token = bg_token
        self.dragging = False
        self.grab = 0
        self.target = 0
        self.drift_job = None
        self.bind("<Configure>", lambda e: self.redraw())
        self.bind("<ButtonPress-1>", self._press)
        self.bind("<B1-Motion>", self._motion)
        self.bind("<ButtonRelease-1>", self._release)
        SKIN.hook(self, self.redraw)

    # ---- maths
    def _size(self):
        w, h = self.winfo_width(), self.winfo_height()
        if w <= 1:
            w = int(self.cget("width"))
        if h <= 1:
            h = int(self.cget("height"))
        return w, h

    def _span(self):
        w, _h = self._size()
        half = self.CAP_W / 2 + 2
        return half, w - half

    def _value_to_x(self, value):
        lo, hi = self._span()
        return lo + (hi - lo) * (value / self.maximum if self.maximum else 0)

    def _x_to_value(self, x):
        lo, hi = self._span()
        fraction = (x - lo) / (hi - lo) if hi > lo else 0
        return int(round(max(0.0, min(1.0, fraction)) * self.maximum))

    # ---- drawing
    def redraw(self):
        w, h = self._size()
        self.delete("all")
        tk.Canvas.configure(self, bg=THEME[self.bg_token])
        cy = h / 2
        slot = 8
        x = self._value_to_x(self.value)
        self.create_polygon(rounded_points(2, cy - slot / 2, w - 2, cy + slot / 2, slot / 2),
                            smooth=True, fill=THEME["slider_slot"], outline="")
        if x - 2 > slot:
            self.create_polygon(rounded_points(3, cy - slot / 2 + 1, x, cy + slot / 2 - 1,
                                               slot / 2 - 1),
                                smooth=True, fill=self.color, outline="")
        cap_h = h - 2
        self.create_polygon(
            rounded_points(x - self.CAP_W / 2, cy - cap_h / 2, x + self.CAP_W / 2, cy + cap_h / 2, 6),
            smooth=True, fill=THEME["slider_cap"], outline=THEME["slider_edge"], width=1)
        for dx in (-4, 0, 4):
            self.create_line(x + dx, cy - 5, x + dx, cy + 5, fill=THEME["slider_ridge"], width=1)

    # ---- changing the value
    def set(self, value):
        """Move the fader without calling the command."""
        value = max(0, min(self.maximum, int(value)))
        if value != self.value:
            self.value = value
            self.redraw()

    def _apply(self, value):
        if value != self.value:
            self.value = value
            self.redraw()
            self.command(value)

    # ---- mouse
    def _press(self, event):
        cap_x = self._value_to_x(self.value)
        if event.state & 0x0001:                     # Shift: jump straight to the click
            self.dragging, self.grab = True, 0
            self._apply(self._x_to_value(event.x))
        elif abs(event.x - cap_x) <= self.CAP_W / 2 + 1:   # on the cap: drag it
            self.dragging, self.grab = True, event.x - cap_x
        else:                                         # in the slot: drift towards the click
            self.dragging = False
            self.target = self._x_to_value(event.x)
            self._drift(first=True)

    def _motion(self, event):
        if self.dragging:
            self._apply(self._x_to_value(event.x - self.grab))

    def _release(self, _event):
        self.dragging = False
        if self.drift_job is not None:
            self.after_cancel(self.drift_job)
            self.drift_job = None

    def _drift(self, first=False):
        self.drift_job = None
        step = max(1, round(self.maximum / 10))
        if self.value < self.target:
            new = min(self.target, self.value + step)
        elif self.value > self.target:
            new = max(self.target, self.value - step)
        else:
            return
        self._apply(new)
        if new != self.target:
            self.drift_job = self.after(300 if first else 60, self._drift)


class RoundCheck(tk.Canvas):
    """A tick box with a rounded square."""

    def __init__(self, parent, text, value, command, bg_token="mix_box", text_token="mix_text"):
        font = tkfont.Font(font=(UI_FONT_FAMILY, 9))
        super().__init__(parent, width=24 + font.measure(text) + 2,
                         height=font.metrics("linespace") + 8, highlightthickness=0, bd=0,
                         cursor="hand2")
        self.text, self.value, self.command = text, bool(value), command
        self.bg_token, self.text_token = bg_token, text_token
        self.bind("<Configure>", lambda e: self.redraw())
        self.bind("<ButtonRelease-1>", self._toggle)
        SKIN.hook(self, self.redraw)

    def _toggle(self, _event):
        self.value = not self.value
        self.redraw()
        self.command(self.value)

    def redraw(self):
        h = self.winfo_height() if self.winfo_height() > 1 else int(self.cget("height"))
        self.delete("all")
        tk.Canvas.configure(self, bg=THEME[self.bg_token])
        cy = h / 2
        x1, y1, x2, y2 = 1, cy - 7, 15, cy + 7
        if self.value:
            self.create_polygon(rounded_points(x1, y1, x2, y2, 4), smooth=True,
                                fill=THEME["accent"], outline=THEME["accent"])
            self.create_line(4.5, cy, 7.5, cy + 3, 11.5, cy - 3.5, fill=THEME["accent_text"],
                             width=2, capstyle="round", joinstyle="round")
        else:
            self.create_polygon(rounded_points(x1, y1, x2, y2, 4), smooth=True,
                                fill=THEME["field"], outline=THEME["slider_ridge"])
        self.create_text(22, cy, text=self.text, anchor="w", fill=THEME[self.text_token],
                         font=(UI_FONT_FAMILY, 9))


# =============================================================================

def quantize_time(t, step):
    """Move time t (seconds) to the closest multiple of step. step <= 0 means no change."""
    if step <= 0:
        return t
    return round(t / step) * step


def prepare_events(raw_events, rec_start, step):
    """Turns the recorded presses/releases into a clean, quantized list.

    raw_events : (clock time, "press" or "release", pad name, snapshot) in the order they happened
    rec_start  : clock time at which recording began (a beat)
    step       : quantize step in seconds (0 = off)
    Returns a list of (time in seconds from the loop start, kind, pad, snapshot).

    Only the START of each note is snapped to the grid. A held note keeps the length you
    played, so its release moves by the same amount."""
    pre_window = min(0.5 * step, 0.25) if step > 0 else 0.05   # a hair early still counts as beat 1
    events = []
    shift = {}   # pad -> how far its last press was moved
    for when, kind, name, snap in raw_events:
        t = when - rec_start
        if kind == "press":
            if t < -pre_window:
                shift.pop(name, None)      # played during the count-in: not part of the loop
                continue
            q = max(0.0, quantize_time(t, step))
            shift[name] = q - t
            events.append((q, 1, "press", name, snap))
        else:
            if name not in shift:
                continue
            events.append((t + shift.pop(name), 0, "release", name, None))
    events.sort(key=lambda e: (e[0], e[1]))   # at the same time, releases come before presses
    return [(t, kind, name, snap) for t, _order, kind, name, snap in events]


def loop_length_seconds(events, end_step, on_the_beat=False):
    """Where the loop ends, in seconds.
    on_the_beat False ("post"): the first end-quantize point strictly AFTER your last trigger.
    on_the_beat True  ("on")  : your last trigger's own point if it is exactly on one,
                                otherwise the next point."""
    last = max(e[0] for e in events)
    if on_the_beat:
        steps = max(1, math.ceil(last / end_step - 1e-9))   # never a zero-length loop
    else:
        steps = math.floor(last / end_step + 1e-9) + 1
    return steps * end_step


def render_loop(events, length_sec, freq, channels):
    """Mixes the recorded events into audio (a numpy array of 16-bit samples).

    This repeats what the pads do live: One-shot plays while held and fades out over its
    decay, Sustain plays fully (Overlap decides if copies stack), Loop toggles on/off.
    Anything still ringing past the loop end wraps around to the start, so the loop is seamless."""
    loop_len = max(1, int(round(length_sec * freq)))
    cache = {}

    def sample_of(sound):
        if id(sound) not in cache:
            raw = np.frombuffer(sound.get_raw(), dtype=np.int16)
            usable = (len(raw) // channels) * channels
            cache[id(sound)] = raw[:usable].astype(np.float32).reshape(-1, channels)
        return cache[id(sound)]

    voices = []
    active = {}    # pad -> its voices
    looping = {}   # pad -> its running loop voice (Loop mode)

    def cut_all(name, pos):
        for v in active.get(name, []):
            if v["cut"] is None:
                v["cut"] = pos

    for t, kind, name, snap in events:
        pos = int(round(t * freq))
        if kind == "release":
            for v in active.get(name, []):
                if v["off"] is None:
                    v["off"] = pos
            continue
        mode = snap["mode"]
        if mode == "loop":
            running = looping.get(name)
            if running is not None and running["off"] is None:
                running["off"] = pos       # second press: fade out
                looping.pop(name)
                continue
            cut_all(name, pos)
        elif mode == "sustain":
            if not snap["overlap"]:
                cut_all(name, pos)
        else:
            cut_all(name, pos)
        voice = {"start": pos, "sample": sample_of(snap["sound"]), "loop": mode == "loop",
                 "kind": mode, "vol": snap["volume"] / 100.0,
                 "fade": int(snap["decay"] * freq / 1000.0), "off": None, "cut": None}
        active.setdefault(name, []).append(voice)
        voices.append(voice)
        if mode == "loop":
            looping[name] = voice

    # Work out where every voice ends, and how it fades.
    total = loop_len
    for v in voices:
        if v["off"] is None and v["kind"] in ("oneshot", "loop"):
            v["off"] = max(loop_len, v["start"])   # still held / looping at the end: ends there
        end = float("inf") if v["loop"] else v["start"] + len(v["sample"])
        if v["off"] is not None:
            end = min(end, v["off"] + v["fade"])
        if v["cut"] is not None:
            end = min(end, v["cut"])
        v["end"] = int(end)
        total = max(total, v["end"])

    buf = np.zeros((total, channels), dtype=np.float32)
    for v in voices:
        n = v["end"] - v["start"]
        if n <= 0 or len(v["sample"]) == 0:
            continue
        sample = v["sample"]
        if v["loop"]:
            data = np.tile(sample, (n // len(sample) + 1, 1))[:n]
        else:
            data = sample[:n]
        gain = np.full(len(data), v["vol"], dtype=np.float32)
        if v["off"] is not None and v["fade"] > 0:
            ramp = np.arange(len(data)) - (v["off"] - v["start"])
            fade = np.where(ramp >= 0, np.clip(1.0 - ramp / v["fade"], 0.0, 1.0), 1.0)
            gain = gain * fade.astype(np.float32)
        buf[v["start"]:v["start"] + len(data)] += data * gain[:, None]

    # Fold everything that rings past the loop end back onto the start.
    out = buf[:loop_len].copy()
    k = loop_len
    while k < total:
        chunk = buf[k:k + loop_len]
        out[:len(chunk)] += chunk
        k += loop_len
    return np.clip(out, -32768, 32767).astype(np.int16)


def write_wav(path, audio, freq, channels):
    with wave.open(path, "wb") as f:
        f.setnchannels(channels)
        f.setsampwidth(2)
        f.setframerate(freq)
        f.writeframes(audio.astype("<i2").tobytes())


def read_wav_info(path):
    """Sample rate, channels and bit depth written in a WAV file's header (None if unreadable)."""
    try:
        with open(path, "rb") as f:
            head = f.read(12)
            if head[:4] != b"RIFF" or head[8:12] != b"WAVE":
                return None
            while True:
                chunk = f.read(8)
                if len(chunk) < 8:
                    return None
                tag, size = chunk[:4], struct.unpack("<I", chunk[4:])[0]
                if tag == b"fmt ":
                    data = f.read(size)
                    fmt, channels, rate, _bytes_s, _block, bits = struct.unpack("<HHIIHH", data[:16])
                    if fmt == 0xFFFE and size >= 26:   # "extensible" files keep the real type further in
                        fmt = struct.unpack("<H", data[24:26])[0]
                    return {"rate": rate, "channels": channels, "bits": bits, "format": fmt}
                f.seek(size + (size % 2), 1)
    except Exception:
        return None


def describe_sound(path):
    """One line for the right-click menu: what the file is, and what the mixer runs at."""
    mixer = pygame.mixer.get_init()
    mixer_text = f"Mixer: {mixer[0]} Hz" if mixer else "Mixer: ?"
    info = read_wav_info(path)
    if info is None:
        return f"File: {os.path.splitext(path)[1].lstrip('.').upper()}  |  {mixer_text}"
    depth = "float" if info["format"] == 3 else f"{info['bits']}-bit"
    return f"File: {info['rate']} Hz, {depth}, {info['channels']} ch  |  {mixer_text}"


# =============================================================================
# PROJECTS  (create / list / open - the home page uses these)
# =============================================================================

INVALID_NAME_CHARS = '<>:"/\\|?*'
RESERVED_WINDOWS_NAMES = ({"CON", "PRN", "AUX", "NUL"}
                          | {f"COM{i}" for i in range(1, 10)}
                          | {f"LPT{i}" for i in range(1, 10)})


def existing_names_in(folder):
    """Lower-case names of everything in a folder (two names that differ only in capital
    letters count as the same, because Windows treats them as the same folder)."""
    try:
        return {n.lower() for n in os.listdir(folder)}
    except OSError:
        return set()


def check_project_name(name, existing_names):
    """Is this a usable name for a new project? Returns (ok, message to show)."""
    name = name.strip()
    if not name:
        return False, "Type a name for the new project."
    if len(name) > MAX_PROJECT_NAME_LENGTH:
        return False, f"That name is too long (the limit is {MAX_PROJECT_NAME_LENGTH} characters)."
    if any(ord(c) < 32 for c in name):
        return False, "A project name can't contain tabs or line breaks."
    bad = sorted({c for c in name if c in INVALID_NAME_CHARS})
    if bad:
        return False, "A project name can't contain:   " + "  ".join(bad)
    if name.endswith("."):
        return False, "A project name can't end with a dot."
    if name.split(".")[0].upper() in RESERVED_WINDOWS_NAMES:
        return False, f"\"{name}\" is a name Windows keeps for itself. Try another."
    if name.lower() in existing_names:
        return False, f"A project called \"{name}\" already exists. Choose another name."
    return True, "This name is available."


def looks_like_project(path):
    """A project folder has a project.json file and/or pad folders (A1, A2 ... C9) inside."""
    if not os.path.isdir(path):
        return False
    if os.path.isfile(os.path.join(path, PROJECT_FILE_NAME)):
        return True
    return any(os.path.isdir(os.path.join(path, pad)) for pad in PAD_NAMES)


def list_projects(projects_dir):
    """Projects inside the projects folder: (name, path, last used time), newest first."""
    found = []
    try:
        entries = list(os.scandir(projects_dir))
    except OSError:
        return found
    for entry in entries:
        if entry.is_dir() and looks_like_project(entry.path):
            settings = os.path.join(entry.path, PROJECT_FILE_NAME)
            try:
                when = os.path.getmtime(settings if os.path.isfile(settings) else entry.path)
            except OSError:
                when = 0
            found.append((entry.name, entry.path, when))
    found.sort(key=lambda p: p[2], reverse=True)
    return found


def create_project(projects_dir, name):
    """Makes the project folder with all pad folders. Raises FileExistsError if the name is taken."""
    path = os.path.join(projects_dir, name.strip())
    os.makedirs(projects_dir, exist_ok=True)
    os.makedirs(path)   # fails if a folder (or file) with this name is already there
    for pad in PAD_NAMES:
        os.makedirs(os.path.join(path, pad), exist_ok=True)
    return path


def import_legacy_project(projects_dir, name):
    """Copies the old "samples" folder (and keymap.json) into a new project. The originals stay."""
    path = os.path.join(projects_dir, name.strip())
    os.makedirs(projects_dir, exist_ok=True)
    shutil.copytree(LEGACY_SAMPLES_DIR, path)   # fails if the project name is already taken
    if os.path.isfile(LEGACY_KEYMAP_PATH):
        shutil.copy2(LEGACY_KEYMAP_PATH, os.path.join(path, PROJECT_FILE_NAME))
    return path


def write_json_safely(path, data):
    """Saves a .json file so that a crash or power cut can never leave it half written:
    it is written to a temporary file first, the previous version is kept as  name.bak ,
    and only then is the new file put in place."""
    temporary = path + ".tmp"
    with open(temporary, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
        f.flush()
        os.fsync(f.fileno())
    if os.path.isfile(path):
        try:
            shutil.copy2(path, path + ".bak")
        except OSError:
            pass
    os.replace(temporary, path)


def read_json_safely(path):
    """Reads a .json file; if it is missing or damaged, tries the .bak copy. Returns {} if both fail."""
    for candidate in (path, path + ".bak"):
        try:
            with open(candidate, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict):
                return data
        except Exception:
            continue
    return {}


def load_app_settings():
    """Program-wide settings (they belong to the program, not to one project)."""
    if not os.path.isfile(APP_SETTINGS_PATH) and os.path.isfile(OLD_APP_SETTINGS_PATH):
        try:                                    # settings from an earlier version
            shutil.copy2(OLD_APP_SETTINGS_PATH, APP_SETTINGS_PATH)
        except OSError:
            pass
    return read_json_safely(APP_SETTINGS_PATH)


def save_app_settings(data):
    try:
        write_json_safely(APP_SETTINGS_PATH, data)
    except Exception:
        pass


def old_projects_to_copy():
    """Projects found next to the program (earlier versions) that are not in Documents yet."""
    if os.path.abspath(OLD_PROJECTS_DIR) == os.path.abspath(PROJECTS_DIR):
        return []
    have = existing_names_in(PROJECTS_DIR)
    return [(name, path) for name, path, _when in list_projects(OLD_PROJECTS_DIR)
            if name.lower() not in have]


def copy_old_projects():
    """Copies those projects into the Documents projects folder. The originals stay where they are."""
    copied = 0
    os.makedirs(PROJECTS_DIR, exist_ok=True)
    for name, path in old_projects_to_copy():
        shutil.copytree(path, os.path.join(PROJECTS_DIR, name))
        copied += 1
    return copied


class ProjectRow(tk.Canvas):
    """One project in the home page list: a rounded card with its name and last-used date."""

    HEIGHT = 64

    def __init__(self, parent, name, when_text, on_click):
        super().__init__(parent, width=1, height=self.HEIGHT, highlightthickness=0, bd=0,
                         cursor="hand2")
        self.name, self.when_text, self.on_click = name, when_text, on_click
        self.hover = False
        self.bind("<Configure>", lambda e: self.redraw())
        self.bind("<Enter>", lambda e: self.set_hover(True))
        self.bind("<Leave>", lambda e: self.set_hover(False))
        self.bind("<ButtonRelease-1>", lambda e: self.on_click())
        SKIN.hook(self, self.redraw)

    def set_hover(self, hover):
        self.hover = hover
        self.redraw()

    def redraw(self):
        w, h = self.winfo_width(), self.HEIGHT
        if w <= 2:
            return
        self.delete("all")
        tk.Canvas.configure(self, bg=THEME["home_bg"])
        fill = THEME["home_card_hover"] if self.hover else THEME["home_card"]
        self.create_polygon(rounded_points(1, 1, w - 1, h - 1, HOME_RADIUS), smooth=True,
                            fill=fill, outline=THEME["home_line"], width=1)
        # little tile with the logo pattern
        tile = blend(fill, THEME["home_accent"], 0.16)
        self.create_polygon(rounded_points(16, h / 2 - 20, 56, h / 2 + 20, 10), smooth=True,
                            fill=tile, outline="")
        draw_pad_mark(self, 36, h / 2, 7, 3,
                      [THEME["home_accent"], blend(tile, THEME["home_accent"], 0.45)])
        self.create_text(74, h / 2 - 10, text=self.name, anchor="w", fill=THEME["home_text"],
                         font=(UI_FONT_FAMILY, 12, "bold"))
        self.create_text(74, h / 2 + 12, text=self.when_text, anchor="w",
                         fill=THEME["home_muted"], font=(UI_FONT_FAMILY, 9))
        self.create_text(w - 26, h / 2 - 1, text="›", anchor="center",
                         fill=THEME["home_muted"], font=(UI_FONT_FAMILY, 20))


class HomePage:
    """The first screen: start a new project or open an existing one."""

    def __init__(self, root, on_open, on_mode_change=None):
        self.root = root
        self.on_open = on_open          # called with the project folder when one is chosen
        self.on_mode_change = on_mode_change
        self.settings_panel = None
        self.paths = []                 # project folder behind each row of the list

        root.title(APP_TITLE)
        root.resizable(True, True)
        root.minsize(HOME_MIN_WIDTH, HOME_MIN_HEIGHT)
        root.geometry(f"{HOME_WIDTH}x{HOME_HEIGHT}")
        root.protocol("WM_DELETE_WINDOW", root.destroy)
        SKIN.paint(root, bg="home_bg")

        self.frame = tk.Frame(root, bd=0)
        SKIN.paint(self.frame, bg="home_bg")
        self.frame.pack(fill="both", expand=True)
        self.frame.columnconfigure(2, weight=1)
        self.frame.rowconfigure(0, weight=1)

        self.build_sidebar()
        divider = tk.Frame(self.frame, width=1, bd=0)
        SKIN.paint(divider, bg="home_line")
        divider.grid(row=0, column=1, sticky="ns")
        self.build_main()
        self.build_settings_view()

        self.refresh_list()
        self.check_name()
        if not self.paths:
            self.show_new_card()

    # ------------------------------------------------------------------ layout
    def build_sidebar(self):
        side = tk.Frame(self.frame, width=HOME_SIDEBAR_WIDTH, bd=0)
        SKIN.paint(side, bg="home_side")
        side.grid(row=0, column=0, sticky="ns")
        side.pack_propagate(False)

        brand = tk.Frame(side, bd=0)
        SKIN.paint(brand, bg="home_side")
        brand.pack(anchor="w", padx=22, pady=(32, 0))

        logo = tk.Canvas(brand, width=42, height=42, highlightthickness=0, bd=0)
        SKIN.paint(logo, bg="home_side")

        def draw_logo():
            logo.delete("all")
            logo.create_polygon(rounded_points(0, 0, 41, 41, 11), smooth=True,
                                fill=THEME["home_accent"], outline="")
            draw_pad_mark(logo, 21, 21, 8, 3,
                          [THEME["home_accent_text"],
                           blend(THEME["home_accent"], THEME["home_accent_text"], 0.55)])

        SKIN.hook(logo, draw_logo)
        draw_logo()
        logo.grid(row=0, column=0, rowspan=2)

        title = tk.Label(brand, text=APP_TITLE, font=(HEADING_FONT_FAMILY, 16, "bold"))
        SKIN.paint(title, bg="home_side", fg="home_text")
        title.grid(row=0, column=1, padx=(12, 0), sticky="sw")
        tagline = tk.Label(brand, text=APP_VERSION_LABEL, font=(UI_FONT_FAMILY, 9))
        SKIN.paint(tagline, bg="home_side", fg="home_muted")
        tagline.grid(row=1, column=1, padx=(12, 0), sticky="nw")

        nav = dict(anchor="w", stretch=True, height=40, radius=7, bg_token="home_side",
                   padx=16)
        self.nav_buttons = {}
        for key, text, icon in (("projects", "Projects", None), ("settings", "Settings", "cog")):
            button = RoundButton(side, text=text, icon=icon, variant="nav",
                                 font=(UI_FONT_FAMILY, 10), command=lambda k=key: self.show_view(k),
                                 **nav)
            button.pack(fill="x", padx=14, pady=(36 if key == "projects" else 4, 0))
            self.nav_buttons[key] = button
        self.current_view = "projects"
        self.nav_buttons["projects"].config(variant="nav_on")

    def build_main(self):
        main = tk.Frame(self.frame, bd=0)
        SKIN.paint(main, bg="home_bg")
        main.grid(row=0, column=2, sticky="nsew", padx=44, pady=(36, 24))
        main.columnconfigure(0, weight=1)
        main.rowconfigure(5, weight=1)
        self.main = main

        # ---- heading and the two main buttons
        head = tk.Frame(main, bd=0)
        SKIN.paint(head, bg="home_bg")
        head.grid(row=0, column=0, sticky="ew")
        head.columnconfigure(0, weight=1)
        heading = tk.Label(head, text="Projects", anchor="w",
                           font=(HEADING_FONT_FAMILY, 22, "bold"))
        SKIN.paint(heading, bg="home_bg", fg="home_text")
        heading.grid(row=0, column=0, sticky="w")

        buttons = tk.Frame(head, bd=0)
        SKIN.paint(buttons, bg="home_bg")
        buttons.grid(row=0, column=1, sticky="e")
        big = dict(bg_token="home_bg", padx=18, pady=9, radius=10, font=(UI_FONT_FAMILY, 10))
        RoundButton(buttons, text="Open folder…", variant="home_secondary",
                    command=self.browse, **big).pack(side="left", padx=(0, 8))
        RoundButton(buttons, text="+  New project", variant="home_primary",
                    command=self.toggle_new_card,
                    **dict(big, font=(UI_FONT_FAMILY, 10, "bold"))).pack(side="left")

        subtitle = tk.Label(main, text="Pick up where you left off, or start something new.",
                            anchor="w", font=(UI_FONT_FAMILY, 11))
        SKIN.paint(subtitle, bg="home_bg", fg="home_muted")
        subtitle.grid(row=1, column=0, sticky="ew", pady=(2, 20))

        # ---- the "new project" card (hidden until asked for)
        self.new_card = RoundedBox(main, fill="home_card", outline="home_line", thickness=1,
                                   radius=HOME_RADIUS, pad=18, outer="home_bg", height=142)
        self.new_card.grid(row=2, column=0, sticky="ew", pady=(0, 18))
        inner = self.new_card.inner
        inner.columnconfigure(0, weight=1)
        label = tk.Label(inner, text="Name your project", anchor="w",
                         font=(UI_FONT_FAMILY, 11, "bold"))
        SKIN.paint(label, bg="home_card", fg="home_text")
        label.grid(row=0, column=0, columnspan=3, sticky="ew", pady=(0, 8))

        self.name_var = tk.StringVar()
        self.name_entry = tk.Entry(inner, textvariable=self.name_var, relief="flat", bd=0,
                                   highlightthickness=1, font=(UI_FONT_FAMILY, 12))
        SKIN.paint(self.name_entry, bg="home_field", fg="home_text",
                   insertbackground="home_text", highlightbackground="home_line",
                   highlightcolor="home_accent")
        self.name_entry.grid(row=1, column=0, sticky="ew", ipady=7)
        self.create_button = RoundButton(inner, text="Create", variant="home_primary",
                                         bg_token="home_card", padx=20, pady=8, radius=10,
                                         font=(UI_FONT_FAMILY, 10, "bold"),
                                         command=self.create)
        self.create_button.grid(row=1, column=1, padx=(10, 0))
        RoundButton(inner, text="Cancel", variant="home_secondary", bg_token="home_card",
                    padx=16, pady=8, radius=10, font=(UI_FONT_FAMILY, 10),
                    command=self.hide_new_card).grid(row=1, column=2, padx=(8, 0))
        self.name_message = tk.Label(inner, text="", anchor="w", font=(UI_FONT_FAMILY, 9))
        SKIN.paint(self.name_message, bg="home_card")
        self.name_message.grid(row=2, column=0, columnspan=3, sticky="ew", pady=(8, 0))
        self.name_var.trace_add("write", lambda *_: self.check_name())
        self.name_entry.bind("<Return>", lambda e: self.create())
        self.name_entry.bind("<Escape>", lambda e: self.hide_new_card())
        self.new_card.grid_remove()

        # ---- offer to import the old "samples" folder
        notices = tk.Frame(main, bd=0)
        SKIN.paint(notices, bg="home_bg")
        notices.grid(row=3, column=0, sticky="ew")
        self.import_row = tk.Frame(notices, bd=0)
        SKIN.paint(self.import_row, bg="home_bg")
        self.import_row.grid(row=0, column=0, sticky="ew", pady=(0, 14))
        note = tk.Label(self.import_row, anchor="w", font=(UI_FONT_FAMILY, 10),
                        text="Found the \"samples\" folder from an earlier version.")
        SKIN.paint(note, bg="home_bg", fg="home_muted")
        note.pack(side="left")
        RoundButton(self.import_row, text="Import as a project", variant="home_secondary",
                    bg_token="home_bg", padx=14, pady=5, radius=9, command=self.import_old
                    ).pack(side="left", padx=(12, 0))

        self.old_row = tk.Frame(notices, bd=0)
        SKIN.paint(self.old_row, bg="home_bg")
        self.old_row.grid(row=1, column=0, sticky="ew", pady=(0, 14))
        self.old_note = tk.Label(self.old_row, anchor="w", font=(UI_FONT_FAMILY, 10))
        SKIN.paint(self.old_note, bg="home_bg", fg="home_muted")
        self.old_note.pack(side="left")
        RoundButton(self.old_row, text="Copy to Documents", variant="home_secondary",
                    bg_token="home_bg", padx=14, pady=5, radius=9, command=self.copy_old
                    ).pack(side="left", padx=(12, 0))

        caption = tk.Label(main, text="RECENT", anchor="w", font=(UI_FONT_FAMILY, 9, "bold"))
        SKIN.paint(caption, bg="home_bg", fg="home_muted")
        caption.grid(row=4, column=0, sticky="ew", pady=(0, 8))

        # ---- the scrolling list of projects
        holder = tk.Frame(main, bd=0)
        SKIN.paint(holder, bg="home_bg")
        holder.grid(row=5, column=0, sticky="nsew")
        holder.columnconfigure(0, weight=1)
        holder.rowconfigure(0, weight=1)
        self.canvas = tk.Canvas(holder, highlightthickness=0, bd=0, yscrollincrement=24)
        SKIN.paint(self.canvas, bg="home_bg")
        self.canvas.grid(row=0, column=0, sticky="nsew")
        self.rows_frame = tk.Frame(self.canvas, bd=0)
        SKIN.paint(self.rows_frame, bg="home_bg")
        self.rows_window = self.canvas.create_window(0, 0, window=self.rows_frame, anchor="nw")
        self.rows_frame.bind("<Configure>", lambda e: self.canvas.configure(
            scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfigure(
            self.rows_window, width=e.width))
        self.canvas.bind("<MouseWheel>", self.on_wheel)

        self.message = tk.Label(main, text="", anchor="w", justify="left", wraplength=620,
                                font=(UI_FONT_FAMILY, 10))
        SKIN.paint(self.message, bg="home_bg")
        self.message.grid(row=6, column=0, sticky="ew", pady=(10, 0))

    # ----------------------------------------------------------------- helpers
    def destroy(self):
        self.frame.destroy()

    def build_settings_view(self):
        """The Settings page (same pages as the Settings window in the sampler)."""
        view = tk.Frame(self.frame, bd=0)
        SKIN.paint(view, bg="home_bg")
        view.grid(row=0, column=2, sticky="nsew", padx=44, pady=(36, 24))
        view.columnconfigure(0, weight=1)
        view.rowconfigure(1, weight=1)
        heading = tk.Label(view, text="Settings", anchor="w",
                           font=(HEADING_FONT_FAMILY, 22, "bold"))
        SKIN.paint(heading, bg="home_bg", fg="home_text")
        heading.grid(row=0, column=0, sticky="w", pady=(0, 14))
        holder = tk.Frame(view, bd=0)
        SKIN.paint(holder, bg="home_bg")
        holder.grid(row=1, column=0, sticky="nsew")
        self.settings_panel = SettingsWindow(self.root, self.on_mode_change, embed=holder)
        self.settings_view = view
        view.grid_remove()

    def show_view(self, name):
        """Switch between the Projects list and the Settings page."""
        self.current_view = name
        if name == "settings":
            self.main.grid_remove()
            self.settings_view.grid()
        else:
            self.settings_view.grid_remove()
            self.main.grid()
        for key, button in self.nav_buttons.items():
            button.config(variant="nav_on" if key == name else "nav")

    def refresh_settings(self):
        if self.settings_panel is not None:
            self.settings_panel.refresh_general()

    def on_wheel(self, event):
        self.canvas.yview_scroll(-1 if event.delta > 0 else 1, "units")

    def show_message(self, text, bad=True):
        self.message.config(text=text, fg=THEME["bad"] if bad else THEME["good"])

    def show_new_card(self):
        self.new_card.grid()
        self.name_entry.focus_set()

    def hide_new_card(self):
        self.new_card.grid_remove()
        self.name_var.set("")
        self.root.focus_set()

    def toggle_new_card(self):
        if self.new_card.winfo_ismapped():
            self.hide_new_card()
        else:
            self.show_new_card()

    def refresh_list(self):
        for child in self.rows_frame.winfo_children():
            child.destroy()
        projects = list_projects(PROJECTS_DIR)
        self.paths = [path for _name, path, _when in projects]
        for name, path, when in projects:
            used = time.strftime("%d %b %Y, %H:%M", time.localtime(when)) if when else ""
            row = ProjectRow(self.rows_frame, name, f"Last used {used}" if used else "",
                             lambda p=path: self.open_path(p))
            row.pack(fill="x", pady=(0, 8))
            row.bind("<MouseWheel>", self.on_wheel)
        if not projects:
            empty = tk.Label(self.rows_frame, anchor="w", justify="left",
                             font=(UI_FONT_FAMILY, 11),
                             text="No projects yet. Create your first one above.")
            SKIN.paint(empty, bg="home_bg", fg="home_muted")
            empty.pack(anchor="w", pady=6)
        if os.path.isdir(LEGACY_SAMPLES_DIR):
            self.import_row.grid()
        else:
            self.import_row.grid_remove()
        old = old_projects_to_copy()
        if old:
            self.old_note.config(text=f"Found {len(old)} project{'s' if len(old) != 1 else ''} "
                                      "from an earlier version next to the program.")
            self.old_row.grid()
        else:
            self.old_row.grid_remove()

    def check_name(self):
        """Live check while typing: tells you at once if the name is unusable or taken."""
        name = self.name_var.get()
        if not name.strip():
            self.name_message.config(text="Type a name, then press Create.", fg=THEME["home_muted"])
            self.create_button.config(state="disabled")
            return False
        ok, text = check_project_name(name, existing_names_in(PROJECTS_DIR))
        self.name_message.config(text=text, fg=THEME["good"] if ok else THEME["bad"])
        self.create_button.config(state="normal" if ok else "disabled")
        return ok

    # ----------------------------------------------------------------- actions
    def create(self):
        if not self.check_name():
            return
        name = self.name_var.get().strip()
        try:
            path = create_project(PROJECTS_DIR, name)
        except FileExistsError:
            self.check_name()   # somebody made it meanwhile - the message now says it exists
            return
        except OSError as e:
            self.show_message(f"Could not create the project: {e}")
            return
        self.on_open(path)

    def browse(self):
        start = PROJECTS_DIR if os.path.isdir(PROJECTS_DIR) else BASE_DIR
        chosen = filedialog.askdirectory(parent=self.root, initialdir=start,
                                         title="Choose a project folder")
        if chosen:
            self.open_path(os.path.normpath(chosen))

    def open_path(self, path):
        if not looks_like_project(path):
            self.show_message("That folder isn't a project. A project folder has the pad folders "
                              "(A1, A2 ... C9) inside it. If you picked the \"projects\" folder, "
                              "open one of the folders inside it instead.")
            return
        self.on_open(path)

    def copy_old(self):
        try:
            copy_old_projects()
        except OSError as e:
            self.show_message(f"Could not copy the projects: {e}")
            return
        self.refresh_list()

    def import_old(self):
        name = self.name_var.get().strip()
        ok, text = check_project_name(name, existing_names_in(PROJECTS_DIR))
        if not ok:
            self.show_new_card()
            self.show_message("Type a name for the imported project in the box above first. "
                              + ("" if not name else text))
            return
        try:
            path = import_legacy_project(PROJECTS_DIR, name)
        except OSError as e:
            self.show_message(f"Could not import: {e}")
            return
        self.on_open(path)


class SettingsWindow:
    """The Settings window: a list of pages on the left, the chosen page on the right.
    To add a page, write a  build_xxx(self, parent)  method and add it to TABS."""

    TABS = [("General", "build_general"), ("Audio", "build_audio"), ("About", "build_about")]
    RATE_CHOICES = [44100, 48000, 96000]
    DRIVER_CHOICES = [("", "Automatic"), ("directsound", "DirectSound"), ("winmm", "WinMM"),
                      ("wasapi", "WASAPI")]
    MODE_CHOICES = [("light", "Light"), ("dark", "Dark"), ("auto", "Auto")]

    def __init__(self, root, on_mode_change, embed=None):
        """embed = a Frame to build the settings into (home page). Without it, a window opens."""
        self.on_mode_change = on_mode_change
        self.mode_buttons = {}
        self.mode_note = None
        self.audio_note = None
        if embed is not None:
            win = self.win = embed
            win.columnconfigure(0, weight=1)
            win.rowconfigure(1, weight=1)
            tabs = tk.Frame(win, bd=0)
            SKIN.paint(tabs, bg="home_bg")
            tabs.grid(row=0, column=0, sticky="w", pady=(0, 14))
            self.tab_buttons = {}
            for name, _builder in self.TABS:
                button = RoundButton(tabs, text=name, padx=20, pady=7, bg_token="home_bg",
                                     command=lambda n=name: self.show_tab(n))
                button.pack(side="left", padx=(0, 8))
                self.tab_buttons[name] = button
            self.content = tk.Frame(win, bd=0)
            SKIN.paint(self.content, bg="bg")
            self.content.grid(row=1, column=0, sticky="nsew")
            self.show_tab(self.TABS[0][0])
            return
        win = self.win = tk.Toplevel(root)
        win.title("Settings")
        win.geometry(f"{SETTINGS_WIDTH}x{SETTINGS_HEIGHT}")
        win.minsize(560, 360)
        style_window(win)
        win.transient(root)
        win.columnconfigure(1, weight=1)
        win.rowconfigure(0, weight=1)

        side = tk.Frame(win, width=190, bd=0)
        SKIN.paint(side, bg="bar")
        side.grid(row=0, column=0, sticky="ns")
        side.pack_propagate(False)
        title = tk.Label(side, text="Settings", font=(UI_FONT_FAMILY, 14, "bold"))
        SKIN.paint(title, bg="bar", fg="text")
        title.pack(anchor="w", padx=20, pady=(22, 14))
        self.tab_buttons = {}
        for name, _builder in self.TABS:
            button = RoundButton(side, text=name, variant="side", anchor="w", stretch=True,
                                 height=34, radius=8, bg_token="bar", padx=14,
                                 command=lambda n=name: self.show_tab(n))
            button.pack(fill="x", padx=12, pady=2)
            self.tab_buttons[name] = button

        self.content = tk.Frame(win, bd=0)
        SKIN.paint(self.content, bg="bg")
        self.content.grid(row=0, column=1, sticky="nsew", padx=32, pady=26)
        self.show_tab(self.TABS[0][0])

    def on_variant(self):
        """Look of a chosen option: the sampler's orange in the window, the blue on the home page."""
        return "on" if self.win.winfo_class() == "Toplevel" else "home_primary"

    def exists(self):
        return Skin.alive(self.win)

    def lift(self):
        self.win.deiconify()
        self.win.lift()
        self.win.focus_set()

    def show_tab(self, name):
        for child in self.content.winfo_children():
            child.destroy()
        self.mode_buttons = {}
        self.mode_note = None
        self.audio_note = None
        for tab, button in self.tab_buttons.items():
            if self.win.winfo_class() == "Toplevel":
                button.config(variant="side_on" if tab == name else "side")
            else:
                button.config(variant="home_primary" if tab == name else "normal")
        getattr(self, dict(self.TABS)[name])(self.content)

    # ---- General
    def build_general(self, parent):
        parent.columnconfigure(0, weight=1)
        heading = tk.Label(parent, text="General", anchor="w", font=(UI_FONT_FAMILY, 18, "bold"))
        SKIN.paint(heading, bg="bg", fg="text")
        heading.grid(row=0, column=0, sticky="ew")

        card = RoundedBox(parent, fill="cell", outline="field_line", thickness=1, radius=12,
                          pad=20, outer="bg", fit=True)
        card.grid(row=1, column=0, sticky="ew", pady=(18, 0))
        inner = card.inner
        inner.columnconfigure(0, weight=1)

        title = tk.Label(inner, text="Appearance", anchor="w", font=(UI_FONT_FAMILY, 11, "bold"))
        SKIN.paint(title, bg="cell", fg="text")
        title.grid(row=0, column=0, sticky="ew")
        hint = tk.Label(inner, anchor="w", justify="left", font=(UI_FONT_FAMILY, 9), wraplength=400,
                        text="Light or dark colours for the whole program. "
                             "Auto follows your computer's setting.")
        SKIN.paint(hint, bg="cell", fg="muted")
        hint.grid(row=1, column=0, sticky="ew", pady=(2, 12))

        row = tk.Frame(inner, bd=0)
        SKIN.paint(row, bg="cell")
        row.grid(row=2, column=0, sticky="w")
        names = [text for _mode, text in self.MODE_CHOICES]
        for mode, text in self.MODE_CHOICES:
            button = RoundButton(row, text=text, texts=names, padx=22, pady=8, bg_token="cell",
                                 command=lambda m=mode: self.choose_mode(m))
            button.pack(side="left", padx=(0, 8))
            self.mode_buttons[mode] = button

        self.mode_note = tk.Label(inner, anchor="w", font=(UI_FONT_FAMILY, 9))
        SKIN.paint(self.mode_note, bg="cell", fg="muted")
        self.mode_note.grid(row=3, column=0, sticky="ew", pady=(12, 0))
        self.refresh_general()

    def choose_mode(self, mode):
        self.on_mode_change(mode)
        self.refresh_general()

    def refresh_general(self):
        """Show which mode is selected (called when the page opens and when the theme changes)."""
        if not self.mode_buttons or not Skin.alive(self.win):
            return
        for mode, button in self.mode_buttons.items():
            if Skin.alive(button):
                button.config(variant=self.on_variant() if mode == THEME.mode else "normal")
        if self.mode_note is not None and Skin.alive(self.mode_note):
            text = f"Currently showing the {THEME.name} theme."
            if THEME.mode == "auto":
                text += "  It changes when your computer's setting does."
            self.mode_note.config(text=text)

    # ---- Audio
    def build_audio(self, parent):
        parent.columnconfigure(0, weight=1)
        heading = tk.Label(parent, text="Audio", anchor="w", font=(UI_FONT_FAMILY, 18, "bold"))
        SKIN.paint(heading, bg="bg", fg="text")
        heading.grid(row=0, column=0, sticky="ew")

        card = RoundedBox(parent, fill="cell", outline="field_line", thickness=1, radius=12,
                          pad=20, outer="bg", fit=True)
        card.grid(row=1, column=0, sticky="ew", pady=(18, 0))
        inner = card.inner
        inner.columnconfigure(0, weight=1)
        saved = load_app_settings()
        self.audio_rate = saved.get("audio_rate", AUDIO_FREQUENCY)
        self.audio_driver = saved.get("audio_driver", AUDIO_DRIVERS[0])
        self.audio_rate_buttons, self.audio_driver_buttons = {}, {}

        def section(row, title_text, hint_text):
            t = tk.Label(inner, text=title_text, anchor="w", font=(UI_FONT_FAMILY, 11, "bold"))
            SKIN.paint(t, bg="cell", fg="text")
            t.grid(row=row, column=0, sticky="ew", pady=(0 if row == 0 else 14, 0))
            h = tk.Label(inner, text=hint_text, anchor="w", justify="left", wraplength=400,
                         font=(UI_FONT_FAMILY, 9))
            SKIN.paint(h, bg="cell", fg="muted")
            h.grid(row=row + 1, column=0, sticky="ew", pady=(2, 8))
            line = tk.Frame(inner, bd=0)
            SKIN.paint(line, bg="cell")
            line.grid(row=row + 2, column=0, sticky="w")
            return line

        line = section(0, "Sample rate",
                       "If sounds play at the wrong pitch on some speakers (but not on others), "
                       "try another rate - usually 48000 for laptop speakers.")
        for rate in self.RATE_CHOICES:
            b = RoundButton(line, text=str(rate), texts=["96000"], padx=18, pady=7, bg_token="cell",
                            command=lambda r=rate: self.choose_audio("rate", r))
            b.pack(side="left", padx=(0, 8))
            self.audio_rate_buttons[rate] = b

        line = section(3, "Audio system",
                       "Which Windows audio system the program uses. Try another one if there are "
                       "crackles, delay or a wrong pitch.")
        names = [text for _d, text in self.DRIVER_CHOICES]
        for driver, text in self.DRIVER_CHOICES:
            b = RoundButton(line, text=text, texts=["DirectSound"], padx=12, pady=7,
                            bg_token="cell", command=lambda d=driver: self.choose_audio("driver", d))
            b.pack(side="left", padx=(0, 8))
            self.audio_driver_buttons[driver] = b

        line = section(6, "Test",
                       "Plays the note A (440 Hz) for one second. Compare it with a tuner or a "
                       "phone tuner app. \"Restart audio\" reopens the sound system if sound stops.")
        RoundButton(line, text="Play test tone", padx=18, pady=7, bg_token="cell",
                    command=self.play_test_tone).pack(side="left")
        RoundButton(line, text="Restart audio", padx=18, pady=7, bg_token="cell",
                    command=self.restart_audio_now).pack(side="left", padx=(8, 0))
        self.audio_note = tk.Label(inner, anchor="w", justify="left", wraplength=400,
                                   font=(UI_FONT_FAMILY, 9))
        SKIN.paint(self.audio_note, bg="cell", fg="muted")
        self.audio_note.grid(row=9, column=0, sticky="ew", pady=(14, 0))
        self.refresh_audio()

    # ---- About
    def build_about(self, parent):
        parent.columnconfigure(0, weight=1)
        heading = tk.Label(parent, text="About", anchor="w", font=(UI_FONT_FAMILY, 18, "bold"))
        SKIN.paint(heading, bg="bg", fg="text")
        heading.grid(row=0, column=0, sticky="ew")
        card = RoundedBox(parent, fill="cell", outline="field_line", thickness=1, radius=12,
                          pad=20, outer="bg", fit=True)
        card.grid(row=1, column=0, sticky="ew", pady=(18, 0))
        inner = card.inner
        inner.columnconfigure(0, weight=1)

        def line(row, text, bold=False, muted=False, top=0):
            label = tk.Label(inner, text=text, anchor="w", justify="left", wraplength=420,
                             font=(UI_FONT_FAMILY, 11 if bold else 9, "bold" if bold else "normal"))
            SKIN.paint(label, bg="cell", fg="muted" if muted else "text")
            label.grid(row=row, column=0, sticky="ew", pady=(top, 0))

        line(0, f"{APP_TITLE}  {APP_VERSION_LABEL}", bold=True)
        line(1, "A 27-pad keyboard sampler. Free and open source (MIT licence).", muted=True)
        line(2, "Your projects", bold=True, top=16)
        line(3, PROJECTS_DIR, muted=True)
        line(4, "Settings and the log file (tsampler_log.txt)", bold=True, top=12)
        line(5, DATA_DIR, muted=True)
        buttons = tk.Frame(inner, bd=0)
        SKIN.paint(buttons, bg="cell")
        buttons.grid(row=6, column=0, sticky="w", pady=(16, 0))
        RoundButton(buttons, text="Open projects folder", padx=14, pady=7, bg_token="cell",
                    command=lambda: (os.makedirs(PROJECTS_DIR, exist_ok=True),
                                     open_folder(PROJECTS_DIR))).pack(side="left", padx=(0, 8))
        RoundButton(buttons, text="Open settings folder", padx=14, pady=7, bg_token="cell",
                    command=lambda: open_folder(DATA_DIR)).pack(side="left", padx=(0, 8))
        if "YOUR-NAME" not in PROJECT_URL:
            RoundButton(buttons, text="Open on GitHub", padx=14, pady=7, bg_token="cell",
                        command=lambda: webbrowser.open(PROJECT_URL)).pack(side="left")

    def choose_audio(self, what, value):
        data = load_app_settings()
        data["audio_rate" if what == "rate" else "audio_driver"] = value
        save_app_settings(data)
        if what == "rate":
            self.audio_rate = value
        else:
            self.audio_driver = value
        self.refresh_audio(changed=True)

    def refresh_audio(self, changed=False):
        for rate, b in self.audio_rate_buttons.items():
            if Skin.alive(b):
                b.config(variant=self.on_variant() if rate == self.audio_rate else "normal")
        for driver, b in self.audio_driver_buttons.items():
            if Skin.alive(b):
                b.config(variant=self.on_variant() if driver == self.audio_driver else "normal")
        if Skin.alive(self.audio_note):
            init = pygame.mixer.get_init()
            text = f"Running now: {init[0]} Hz." if init else "Audio is not running."
            if changed:
                text += "  Saved - close and reopen the program to use the new setting."
            self.audio_note.config(text=text)

    def restart_audio_now(self):
        """Use this if the sound has stopped: it reopens the sound system."""
        if AUDIO_RESTART_HOOK is not None:
            AUDIO_RESTART_HOOK()
        else:
            start_audio()
        self.refresh_audio()

    def play_test_tone(self):
        init = pygame.mixer.get_init()
        if not init:
            return
        rate, _fmt, channels = init
        t = np.arange(int(rate * 1.0)) / rate
        wave_ = np.sin(2 * np.pi * 440.0 * t) * np.minimum(1.0, np.minimum(t, 1.0 - t) * 40) * 0.35
        data = np.repeat((wave_ * 32767).astype("<i2")[:, None], channels, axis=1)
        self.test_tone = pygame.mixer.Sound(buffer=data.tobytes())
        self.test_tone.play()


class SamplerApp:
    def __init__(self, root, project_dir, on_home=None, on_settings=None):
        self.root = root
        self.project_dir = project_dir
        self.project_name = os.path.basename(os.path.normpath(project_dir))
        self.settings_path = os.path.join(project_dir, PROJECT_FILE_NAME)
        self.on_home = on_home        # called when the Home button is pressed
        self.on_settings = on_settings   # called when the cog button is pressed
        self.alive = True             # becomes False when this screen is closed
        self.poll_job = None
        self.reload_job = None
        root.title(f"{APP_TITLE} - {self.project_name}")
        SKIN.paint(root, bg="bg")
        root.resizable(True, True)
        root.geometry(f"{WINDOW_WIDTH}x{WINDOW_HEIGHT}")
        root.minsize(MIN_WIDTH, MIN_HEIGHT)
        self.is_fullscreen = False
        self.pad_font_size = 0
        self.keymap_font_size = 0

        self.sounds = {}          # pad name -> pygame Sound
        self.file_names = {}      # pad name -> audio file name
        self.signatures = {}      # pad name -> (path, modified time, size) of the loaded file
        self.last_failed = []     # pads whose audio could not be read last time
        self.keymap = {}          # pad name -> key (keysym) or ""
        self.mode = {}            # pad name -> "oneshot" / "sustain" / "loop"
        self.volume = {}          # pad name -> volume in percent (0 - 100)
        self.decay = {}           # pad name -> fade-out time in milliseconds
        self.overlap = {}         # pad name -> True / False (Sustain mode only)
        self.choice = {}          # pad name -> chosen audio file name in its folder
        self.loop_on = set()      # loop pads that are currently looping
        self.save_job = None      # pending delayed save
        self.mix_window = None    # the Mix window, when open
        self.mix_widgets = {}     # pad name -> its widgets on the Mix page
        self.pad_widgets = {}     # pad name -> pad on the sample page
        self.key_buttons = {}     # pad name -> key button in the keymap
        self.mode_buttons = {}    # pad name -> mode button in the keymap
        self.name_labels = {}     # pad name -> name label in the keymap
        self.held_keys = set()    # keys currently held down (ignores auto-repeat)
        self.release_jobs = {}    # key -> scheduled release (auto-repeat filter)
        self.listening_for = None  # pad waiting for a key to be assigned
        self.live_reload_on = False

        # metronome + live looping
        self.bpm = float(DEFAULT_BPM)
        self.quantize_label = DEFAULT_QUANTIZE
        self.end_quant = {}       # pad name -> end quantisation text, e.g. "1/4"
        self.end_mode = {}        # pad name -> "on" or "post"
        self.metronome_on = False
        self.click_sound = None
        self.voices = collections.deque()   # playing (not looping) sounds, oldest first
        self.pad_voices = {}                # pad -> its playing copies, oldest first
        self.last_trigger = {}       # pad -> time it was last triggered (stall detection)
        self.last_audio_restart = 0.0
        set_audio_restart_hook(lambda: self.restart_audio("Restarted by you.", force=True))
        self.clock_t0 = 0.0       # clock time of beat number 0
        self.beat_index = 0       # number of the next beat
        self.tick_job = None
        self.led = None           # the red beat light (a small canvas)
        self.led_dot = None
        self.bpm_var = None
        self.bpm_entry = None
        self.quantize_menu = None
        self.settings_button = None
        self.metro_button = None
        self.loop_label = None    # shows "Count-in 2/3" / "REC" in the top bar
        self.loop_state = "idle"  # "idle" / "countin" / "recording"
        self.loop_target = None   # the pad the loop will be saved to
        self.countin_done = 0
        self.rec_start = 0.0      # clock time at which recording began
        self.rec_events = []      # what you played: (clock time, "press"/"release", pad, snapshot)

        self.ensure_folders()
        self.load_settings()
        self.build_main_window()
        self.load_samples(force=True)
        self.click_sound = self.make_click_sound()
        self.restart_clock()

        # Clicking anywhere except the tempo box takes the keyboard focus away from it,
        # so your pad keys work again.
        root.bind("<Button-1>", self.on_root_click)
        root.bind("<KeyPress>", self.on_key_press)
        root.bind("<KeyRelease>", self.on_key_release)
        root.protocol("WM_DELETE_WINDOW", self.on_close)
        self.poll_playing_state()
        self.live_reload_tick()

    # ----------------------------------------------------------------- setup
    def pad_dir(self, name):
        """The folder of one pad inside this project."""
        return os.path.join(self.project_dir, name)

    def ensure_folders(self):
        for name in PAD_NAMES:
            os.makedirs(self.pad_dir(name), exist_ok=True)

    def load_settings(self):
        saved = read_json_safely(self.settings_path)
        saved_keys = saved.get("keys", {})
        saved_modes = saved.get("mode", {})
        saved_loops = saved.get("loop", {})   # older versions saved only loop yes/no
        saved_volume = saved.get("volume", {})
        saved_decay = saved.get("decay", {})
        saved_overlap = saved.get("overlap", {})
        saved_choice = saved.get("choice", {})
        saved_end_quant = saved.get("end_quant", {})
        saved_end_mode = saved.get("end_mode", {})
        self.bpm = self.clean_bpm(saved.get("bpm"), self.bpm)
        if saved.get("quantize") in QUANT_VALUES:
            self.quantize_label = saved["quantize"]
        for name in PAD_NAMES:
            end_quant = saved_end_quant.get(name)
            self.end_quant[name] = end_quant if end_quant in END_QUANT_LABELS else DEFAULT_END_QUANTIZE
            end_mode = saved_end_mode.get(name)
            self.end_mode[name] = end_mode if end_mode in ("on", "post") else DEFAULT_END_MODE
            key = saved_keys.get(name, "")
            self.keymap[name] = "" if key in RESERVED_KEYS else key
            chosen = saved_choice.get(name, "")
            self.choice[name] = chosen if isinstance(chosen, str) else ""
            mode = saved_modes.get(name)
            if mode not in MODE_NAMES:
                mode = "loop" if saved_loops.get(name) else MODE_NAMES[0]
            self.mode[name] = mode
            self.volume[name] = self.clean_number(saved_volume.get(name), DEFAULT_VOLUME, 100)
            self.decay[name] = self.clean_number(saved_decay.get(name), DEFAULT_DECAY_MS, DECAY_MAX_MS)
            self.overlap[name] = bool(saved_overlap.get(name, DEFAULT_OVERLAP))

    @staticmethod
    def clean_number(value, default, maximum):
        """Turn a saved/typed value into a whole number between 0 and maximum."""
        try:
            return max(0, min(maximum, int(round(float(value)))))
        except (TypeError, ValueError):
            return default

    @staticmethod
    def clean_bpm(value, fallback):
        """A tempo between BPM_MIN and BPM_MAX (one decimal), or fallback if it isn't a number."""
        try:
            return max(BPM_MIN, min(BPM_MAX, round(float(value), 1)))
        except (TypeError, ValueError):
            return fallback

    def schedule_save(self):
        """Save shortly after the last change (so dragging a slider doesn't save 100 times)."""
        if self.save_job is not None:
            self.root.after_cancel(self.save_job)
        self.save_job = self.root.after(400, self.save_settings)

    def save_settings(self):
        self.save_job = None
        data = {"app_version": APP_VERSION, "keys": self.keymap, "mode": self.mode, "volume": self.volume,
                "decay": self.decay, "overlap": self.overlap,
                "choice": {n: f for n, f in self.choice.items() if f},
                "bpm": self.bpm, "quantize": self.quantize_label,
                "end_quant": self.end_quant, "end_mode": self.end_mode}
        try:
            write_json_safely(self.settings_path, data)
        except Exception as e:
            self.set_status(f"Could not save settings: {e}")

    # ------------------------------------------------------------ main window
    def build_main_window(self):
        root = self.root
        SKIN.paint(root, bg="bg")
        root.columnconfigure(0, weight=1)
        # Pad area (row 1) and keymap area (row 2) share the height 2 : 1.
        root.rowconfigure(1, weight=PAD_AREA_WEIGHT, uniform="areas")
        root.rowconfigure(2, weight=KEYMAP_AREA_WEIGHT, uniform="areas")

        # ---- top bar: a strip across the whole window
        top = tk.Frame(root, bd=0)
        SKIN.paint(top, bg="bar")
        top.grid(row=0, column=0, sticky="ew")
        bar = tk.Frame(top, bd=0)
        SKIN.paint(bar, bg="bar")
        bar.pack(fill="x", padx=12, pady=8)

        def top_button(text, command, **kw):
            button = RoundButton(bar, text=text, command=command, bg_token="bar", padx=11, **kw)
            button.pack(side="left", padx=(0, 6))
            return button

        # Settings (cog) is the first thing on the left.
        self.settings_button = RoundButton(bar, icon="cog", size=34, command=self.open_settings,
                                           bg_token="bar")
        self.settings_button.pack(side="left", padx=(0, 10))
        top_button("Home", self.go_home)
        top_button("Stop all", self.stop_all)
        top_button("Reload samples", lambda: self.load_samples(force=True))
        self.live_button = top_button("Live reload: OFF", self.toggle_live_reload,
                                      texts=["Live reload: OFF", "Live reload: ON"])
        top_button("Project folder", lambda: open_folder(self.project_dir))
        # Mix button sits at the top right, the loop controls are packed next to it.
        RoundButton(bar, text="Mix", command=self.open_mix_window, bg_token="bar",
                    padx=18).pack(side="right")
        self.build_loop_controls(bar)

        # ---- pads (top two-thirds)
        grid = tk.Frame(root, bd=0)
        SKIN.paint(grid, bg="bg")
        grid.grid(row=1, column=0, sticky="nsew", padx=10, pady=(8, 2))
        self.grid_frame = grid
        grid.bind("<Configure>", self.on_grid_resize)

        for c in range(len(COLUMN_NUMBERS)):
            grid.columnconfigure(c, weight=1, uniform="pad_col")
        for r in range(len(ROW_LETTERS)):
            grid.rowconfigure(r, weight=1, uniform="pad_row")

        for r, letter in enumerate(ROW_LETTERS):
            for c, number in enumerate(COLUMN_NUMBERS):
                name = f"{letter}{number}"
                block = c // BLOCK_WIDTH
                left_gap = BLOCK_SPACING if (c % BLOCK_WIDTH == 0 and c > 0) else 0
                pad = PadButton(grid, BLOCK_COLORS[block])
                pad.grid(row=r, column=c, sticky="nsew",
                         padx=(PAD_SPACING + left_gap, PAD_SPACING), pady=PAD_SPACING)
                pad.set_info(name, key_label(""), "", "")
                pad.bind("<Button-1>", lambda e, n=name: self.trigger(n))
                pad.bind("<ButtonRelease-1>", lambda e, n=name: self.release_pad(n))
                pad.bind("<Button-3>", lambda e, n=name: self.show_choice_menu(e, n))
                self.pad_widgets[name] = pad

        # ---- keymap (bottom third)
        km = tk.Frame(root, bd=0)
        SKIN.paint(km, bg="bg")
        km.grid(row=2, column=0, sticky="nsew", padx=10, pady=(0, 6))
        km.columnconfigure(0, weight=1)
        km.rowconfigure(1, weight=1)
        km.bind("<Configure>", self.on_keymap_resize)
        self.keymap_frame = km

        heading = tk.Label(km, anchor="w", font=(UI_FONT_FAMILY, 9),
                           text="KEYMAP  -  click a key button, then press a key (Esc = cancel, "
                                "Backspace = clear).  Same key on several pads plays them "
                                "together.  Click the mode button to cycle One-shot / Sustain / "
                                "Loop.")
        SKIN.paint(heading, bg="bg", fg="muted")
        heading.grid(row=0, column=0, sticky="ew", padx=6, pady=(4, 0))

        cells = tk.Frame(km, bd=0)
        SKIN.paint(cells, bg="bg")
        cells.grid(row=1, column=0, sticky="nsew", padx=4, pady=4)
        for c in range(len(COLUMN_NUMBERS)):
            cells.columnconfigure(c, weight=1, uniform="km_col")
        for r in range(len(ROW_LETTERS)):
            cells.rowconfigure(r, weight=1, uniform="km_row")

        for r, letter in enumerate(ROW_LETTERS):
            for c, number in enumerate(COLUMN_NUMBERS):
                name = f"{letter}{number}"
                block = c // BLOCK_WIDTH
                left_gap = BLOCK_SPACING // 2 if (c % BLOCK_WIDTH == 0 and c > 0) else 0

                box = RoundedBox(cells, fill="cell", outline=BLOCK_COLORS[block],
                                 thickness=KEYMAP_OUTLINE_THICKNESS, radius=KEYMAP_RADIUS,
                                 pad=3, outer="bg")
                box.grid(row=r, column=c, sticky="nsew", padx=(3 + left_gap, 3), pady=3)
                cell = box.inner
                cell.columnconfigure(1, weight=1)
                cell.rowconfigure(0, weight=1)
                cell.rowconfigure(1, weight=1)

                nl = tk.Label(cell, text=name, font=(UI_FONT_FAMILY, 9, "bold"))
                SKIN.paint(nl, bg="cell", fg="text")
                nl.grid(row=0, column=0, padx=(4, 2), sticky="ns")
                self.name_labels[name] = nl

                kb = RoundButton(cell, text="-", variant="field", stretch=True, bg_token="cell",
                                 radius=KEYMAP_RADIUS - 4,
                                 command=lambda n=name: self.start_listening(n))
                kb.grid(row=0, column=1, sticky="nsew", padx=(0, 3), pady=(3, 1))
                self.key_buttons[name] = kb

                mb = RoundButton(cell, text="One-shot", variant="normal", stretch=True,
                                 bg_token="cell", radius=KEYMAP_RADIUS - 4,
                                 command=lambda n=name: self.cycle_mode(n))
                mb.grid(row=1, column=0, columnspan=2, sticky="nsew", padx=3, pady=(1, 3))
                self.mode_buttons[name] = mb

        # ---- status bar
        status_bar = tk.Frame(root, bd=0)
        SKIN.paint(status_bar, bg="bar")
        status_bar.grid(row=3, column=0, sticky="ew")
        self.status = tk.Label(status_bar, text="", anchor="w", font=(UI_FONT_FAMILY, 10))
        SKIN.paint(self.status, bg="bar", fg="muted")
        self.status.pack(fill="x", padx=12, pady=6)
        self.set_status("Click a pad or press its key. Right-click a pad to choose its sound. "
                        "F11 = fullscreen.")

    def open_settings(self):
        if self.on_settings is not None:
            self.on_settings()

    def on_grid_resize(self, event):
        """Make the pad text grow/shrink with the window."""
        size_w = event.width / len(COLUMN_NUMBERS) / 12
        size_h = event.height / len(ROW_LETTERS) / 7.5
        size = max(PAD_FONT_MIN, min(PAD_FONT_MAX, int(min(size_w, size_h))))
        if size != self.pad_font_size:
            self.pad_font_size = size
            for pad in self.pad_widgets.values():
                pad.set_font_size(size)

    def on_keymap_resize(self, event):
        """Make the keymap text grow/shrink with the window."""
        size_w = event.width / len(COLUMN_NUMBERS) / 14
        size_h = (event.height / len(ROW_LETTERS) - 24) / 3.6
        size = max(KEYMAP_FONT_MIN, min(KEYMAP_FONT_MAX, int(min(size_w, size_h))))
        if size != self.keymap_font_size:
            self.keymap_font_size = size
            for name in PAD_NAMES:
                self.key_buttons[name].config(font=(UI_FONT_FAMILY, size))
                self.mode_buttons[name].config(font=(UI_FONT_FAMILY, size))
                self.name_labels[name].config(font=(UI_FONT_FAMILY, size, "bold"))

    def toggle_fullscreen(self, force=None):
        self.is_fullscreen = (not self.is_fullscreen) if force is None else force
        self.root.attributes("-fullscreen", self.is_fullscreen)

    def set_status(self, text):
        self.status.config(text=text)

    def refresh_pads(self):
        """Update the text on every pad and every keymap cell."""
        for name, pad in self.pad_widgets.items():
            file_text = self.file_names.get(name, "(empty)")
            if len(file_text) > 16:
                file_text = file_text[:13] + "..."
            pad.set_info(name, key_label(self.keymap[name]), MODE_TEXT[self.mode[name]], file_text)
            self.paint_pad(name, active=False)
        self.refresh_keymap()

    def refresh_keymap(self):
        for name in PAD_NAMES:
            if self.listening_for != name:
                self.key_buttons[name].config(text=key_label(self.keymap[name]), variant="field")
            mode = self.mode[name]
            self.mode_buttons[name].config(text=MODE_TEXT[mode], variant=MODE_VARIANTS[mode])

    def paint_pad(self, name, active):
        if active:
            state = "active"
        elif name in self.sounds:
            state = "idle"
        else:
            state = "empty"
        self.pad_widgets[name].set_state(state)

    # ---------------------------------------------------------------- samples
    def list_audio_files(self, name):
        """File names of all audio files in a pad's folder, in alphabetical order."""
        folder = self.pad_dir(name)
        try:
            files = sorted(os.listdir(folder), key=str.lower)
        except Exception:
            return []
        return [f for f in files if f.lower().endswith(AUDIO_EXTENSIONS)]

    def choosable_files(self, name):
        """The files offered in the right-click list: saved loops first (loop1, loop2 ...),
        then the other files alphabetically, at most MAX_SOUND_CHOICES in total."""
        files = self.list_audio_files(name)
        loops = sorted((f for f in files if LOOP_FILE_RE.match(f)),
                       key=lambda f: int(LOOP_FILE_RE.match(f).group(1)))
        others = [f for f in files if not LOOP_FILE_RE.match(f)]
        return (loops + others)[:MAX_SOUND_CHOICES]

    def find_audio_file(self, name):
        """The file a pad uses: the one chosen with right-click, otherwise the first one."""
        files = self.list_audio_files(name)
        if not files:
            return None
        chosen = self.choice.get(name)
        if chosen in self.choosable_files(name):
            return os.path.join(self.pad_dir(name), chosen)
        return os.path.join(self.pad_dir(name), files[0])

    def show_choice_menu(self, event, name):
        """Right-click on a pad: pick which audio file in its folder the pad uses."""
        files = self.list_audio_files(name)
        shown = self.choosable_files(name)
        current = os.path.basename(self.find_audio_file(name) or "")
        menu = make_menu(self.root)
        menu.add_command(label=f"Pad {name} - choose sound", state="disabled")
        if current:
            menu.add_command(label=describe_sound(os.path.join(self.pad_dir(name), current)),
                             state="disabled")
        menu.add_separator()
        if not files:
            menu.add_command(label="(no audio files in this folder)", state="disabled")
        for f in shown:
            mark = "✓  " if f == current else "      "
            menu.add_command(label=mark + f,
                             command=lambda n=name, f=f: self.choose_sound(n, f))
        extra = len(files) - len(shown)
        if extra > 0:
            menu.add_command(label=f"(+{extra} more not shown)", state="disabled")
        if block_of(name) == LIVE_LOOP_BLOCK:
            menu.add_separator()
            free = self.free_loop_number(name)
            if self.loop_state != "idle":
                menu.add_command(label="Live looping (already running)", state="disabled")
            elif free is None:
                menu.add_command(label=f"Live looping (all {MAX_LOOPS_PER_PAD} loops used - "
                                       "delete one in the folder)", state="disabled")
            else:
                menu.add_command(label=f"Live looping  (saves as {LOOP_FILE_PREFIX}{free}.wav)",
                                 command=lambda: self.start_live_loop(name))
        menu.add_separator()
        menu.add_command(label="Open folder...",
                         command=lambda: open_folder(self.pad_dir(name)))
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()

    def choose_sound(self, name, file_name):
        self.choice[name] = file_name
        self.save_settings()
        self.load_samples()   # only this pad changes; other playing sounds are not interrupted
        self.set_status(f"{name}: now using {file_name}")

    def load_samples(self, force=False):
        """Load the audio files.
        force=True : stop everything and reload every pad.
        force=False: only look at pads whose file was added, removed or changed
                     (used by live reload, so playing sounds are not interrupted)."""
        if force:
            pygame.mixer.stop()
            self.loop_on.clear()
            self.sounds.clear()
            self.file_names.clear()
            self.signatures.clear()

        changed = False
        failed = []
        for name in PAD_NAMES:
            path = self.find_audio_file(name)

            if not path:  # no file in this folder (any more)
                if name in self.sounds:
                    self.sounds[name].stop()
                    self.loop_on.discard(name)
                    del self.sounds[name]
                    self.file_names.pop(name, None)
                    self.signatures.pop(name, None)
                    changed = True
                continue

            try:
                info = os.stat(path)
            except OSError:
                continue
            signature = (path, info.st_mtime, info.st_size)
            if name in self.sounds and self.signatures.get(name) == signature:
                continue  # unchanged

            try:
                new_sound = load_sound(path)
            except Exception:
                failed.append(name)  # e.g. file still being copied - tried again next time
                continue

            old_sound = self.sounds.get(name)
            if old_sound is not None:
                old_sound.stop()
                self.loop_on.discard(name)
            new_sound.set_volume(self.volume[name] / 100.0)
            self.sounds[name] = new_sound
            self.file_names[name] = os.path.basename(path)
            self.signatures[name] = signature
            changed = True

        if changed or force:
            self.refresh_pads()
        if changed or force or failed != self.last_failed:
            message = f"{len(self.sounds)} of {len(PAD_NAMES)} pads loaded."
            if failed:
                message += " Could not read audio in: " + ", ".join(failed)
            self.set_status(message)
        self.last_failed = failed

    def toggle_live_reload(self):
        self.live_reload_on = not self.live_reload_on
        if self.live_reload_on:
            self.live_button.config(text="Live reload: ON", variant="on")
            self.load_samples()
        else:
            self.live_button.config(text="Live reload: OFF", variant="normal")

    def live_reload_tick(self):
        if not self.alive:
            return
        if self.live_reload_on:
            self.load_samples()
        self.reload_job = self.root.after(LIVE_RELOAD_INTERVAL_MS, self.live_reload_tick)

    # --------------------------------------------------------------- playback
    def trigger(self, name, quiet=False):
        sound = self.sounds.get(name)
        if sound is None:
            if not quiet:
                self.set_status(f"{name}: no audio file in its folder.")
            return
        mode = self.mode[name]
        channel = "-"
        self.log_event("press", name)   # remembered only while live looping
        self.last_trigger[name] = time.time()
        if mode == "loop":
            # Press once to start looping, press again to stop (fading out over its decay).
            if name in self.loop_on:
                self.loop_on.discard(name)
                self.fade_out(name)
            else:
                sound.stop()
                channel = self.play_voice(sound, loops=-1, name=name)
                self.loop_on.add(name)
        elif mode == "sustain":
            # Plays the whole sound from one press, even after the key is released.
            if not self.overlap[name]:
                sound.stop()   # Overlap off: cut the old copy, restart from the beginning
            channel = self.play_voice(sound, name=name)
        else:
            # One-shot: plays from the start, only while held (see release_pad).
            # If the sound ends while still held it does NOT repeat.
            sound.stop()
            channel = self.play_voice(sound, name=name)
        trace(f"play {name} {mode} -> {'NO FREE CHANNEL' if channel is None else 'ok'}"
              f"  busy={busy_channels()}  held={len(self.held_keys)}")
        if channel is None:
            self.set_status("No free sound channel - restarting audio.")
            self.restart_audio("No free sound channel.")
        self.paint_pad(name, active=True)

    def play_voice(self, sound, loops=0, name=None):
        """Plays a sound and keeps track of it.
        - A pad may have at most MAX_COPIES_PER_PAD copies playing at once: starting another one
          fades out that pad's oldest copy.
        - When every sound channel in the program is in use, the oldest playing sound is cut off
          to make room (like a keyboard or drum machine does) instead of staying silent."""
        channel = sound.play(loops=loops)
        if channel is None:
            stolen = self.steal_oldest_voice()
            if stolen is None:
                stolen = pygame.mixer.find_channel(force=True)   # the longest-running channel
            if stolen is not None:
                stolen.play(sound, loops=loops)
                channel = stolen
        if channel is not None and loops == 0:
            self.voices.append((channel, sound))
            while len(self.voices) > 4 * MAX_SIMULTANEOUS_SOUNDS:     # forget finished ones
                self.voices.popleft()
            if name is not None:
                copies = self.pad_voices.setdefault(name, collections.deque())
                copies.append(channel)
                # forget copies that have finished (or whose channel now plays something else)
                alive = [c for c in copies if c.get_busy() and c.get_sound() is sound]
                copies.clear()
                copies.extend(alive)
                while len(copies) > MAX_COPIES_PER_PAD:
                    oldest = copies.popleft()
                    oldest.fadeout(COPY_FADE_MS)
        return channel

    def steal_oldest_voice(self):
        while self.voices:
            channel, sound = self.voices.popleft()
            if channel.get_busy() and channel.get_sound() is sound:
                trace("voice stolen: all channels were in use")
                channel.stop()
                return channel
        return None

    def release_pad(self, name):
        """Called when a pad's key (or mouse button) is let go."""
        if self.mode[name] != "oneshot":
            return  # only one-shot pads stop on release
        if name in self.sounds:
            self.log_event("release", name)
        self.fade_out(name)

    def fade_out(self, name):
        """Turn a sound off, fading it out over this pad's decay time."""
        sound = self.sounds.get(name)
        if sound is not None and sound.get_num_channels() > 0:
            decay = self.decay[name]
            if decay > 0:
                sound.fadeout(decay)
            else:
                sound.stop()

    def stop_all(self):
        pygame.mixer.stop()
        self.loop_on.clear()

    def poll_playing_state(self):
        """Every 50 ms: light up pads that are playing."""
        if not self.alive:
            return
        if audio_output_stalled():
            self.restart_audio("The sound output stopped responding.")
        for name in PAD_NAMES:
            sound = self.sounds.get(name)
            playing = sound is not None and sound.get_num_channels() > 0
            if not playing:
                self.loop_on.discard(name)   # a loop that was stopped some other way
            elif self.audio_looks_stalled(name, sound):
                self.restart_audio("The sound output stopped responding.")
                break
            self.paint_pad(name, active=playing)
        self.poll_job = self.root.after(50, self.poll_playing_state)

    def audio_looks_stalled(self, name, sound):
        """A sound that is still 'playing' long after it should have ended means the sound card
        stopped taking audio (it went to sleep, was unplugged, or Windows reset it)."""
        if self.mode[name] == "loop" or name in self.loop_on:
            return False
        started = self.last_trigger.get(name)
        if started is None:
            return False
        allowed = sound.get_length() + self.decay[name] / 1000.0 + STALL_GRACE_SECONDS
        return time.time() - started > allowed

    def restart_audio(self, reason="Restarted by you.", force=False):
        """Close and reopen the sound system, then load every sound again."""
        now = time.time()
        if not force and now - self.last_audio_restart < 3.0:      # never in a rapid loop
            return
        self.last_audio_restart = now
        trace(f"RESTART: {reason}  heartbeat stalled={audio_output_stalled()}")
        dump_trace(f"Audio restart ({reason})")
        if self.loop_state != "idle":
            self.cancel_live_loop()
        self.loop_on.clear()
        try:
            pygame.mixer.stop()
        except Exception:
            pass
        error = start_audio()
        if error:
            self.set_status(f"Audio restart failed: {error}")
            return
        self.sounds.clear()
        self.signatures.clear()
        self.last_trigger.clear()
        self.click_sound = self.make_click_sound()
        self.load_samples(force=True)
        self.set_status(f"Audio restarted. {reason}")
        write_error_log(f"Audio restarted: {reason}")

    # --------------------------------------------------------------- keyboard
    def on_key_press(self, event):
        if event.widget is self.bpm_entry:
            return   # typing a tempo must not play pads
        key = event.keysym.lower()
        trace(f"key down {key}  held={sorted(self.held_keys)}")
        # Reserved key: fullscreen on/off.
        if key == FULLSCREEN_KEY:
            self.toggle_fullscreen()
            return
        # Live looping: Left Ctrl stops recording (or cancels the count-in).
        if key == STOP_RECORDING_KEY and not self.listening_for:
            if self.loop_state == "recording":
                self.finish_live_loop()
            elif self.loop_state == "countin":
                self.cancel_live_loop()
            return
        # While a pad is waiting for a key to be assigned, keys do not play sounds.
        if self.listening_for:
            self.assign_key(key)
            return
        if key == "escape" and self.loop_state != "idle":
            self.cancel_live_loop()
            return
        if key == "escape" and self.is_fullscreen:
            self.toggle_fullscreen(force=False)
            return
        # Cancel a pending "release" - this means it was only keyboard auto-repeat.
        job = self.release_jobs.pop(key, None)
        if job is not None:
            self.root.after_cancel(job)
        if key in self.held_keys:
            return
        self.held_keys.add(key)
        # Every pad with this key plays (several pads can share one key).
        for name, assigned in self.keymap.items():
            if assigned == key:
                self.trigger(name, quiet=True)

    def on_key_release(self, event):
        if event.widget is self.bpm_entry:
            return
        key = event.keysym.lower()
        self.release_jobs[key] = self.root.after(15, lambda: self.finish_release(key))

    def finish_release(self, key):
        if not self.alive:
            return
        trace(f"key up   {key}")
        self.release_jobs.pop(key, None)
        self.held_keys.discard(key)
        for name, assigned in self.keymap.items():
            if assigned == key:
                self.release_pad(name)

    # ----------------------------------------------------------------- keymap
    def start_listening(self, name):
        self.stop_listening()
        self.listening_for = name
        self.key_buttons[name].config(text="press key...", variant="listen")

    def stop_listening(self):
        name = self.listening_for
        self.listening_for = None
        if name:
            self.key_buttons[name].config(text=key_label(self.keymap[name]), variant="field")

    def assign_key(self, key):
        name = self.listening_for
        if key == "escape":
            self.stop_listening()
            return
        if key in RESERVED_KEYS:
            self.set_status(f"{RESERVED_NAMES.get(key, key_label(key))} is reserved and "
                            "cannot be assigned. Press another key.")
            return  # keep waiting for a different key
        if key.startswith(("shift", "control", "alt", "caps_lock", "win", "super", "meta")):
            return  # ignore pure modifier keys, keep waiting
        if key in ("backspace", "delete"):
            self.keymap[name] = ""
        else:
            self.keymap[name] = key  # other pads keep this key too: they play together
        self.stop_listening()
        self.save_settings()
        self.refresh_pads()
        shared = [n for n, k in self.keymap.items() if k == self.keymap[name] and k and n != name]
        if shared:
            self.set_status(f"Key {key_label(self.keymap[name])} now also triggers: "
                            + ", ".join(shared))

    def cycle_mode(self, name):
        index = MODE_NAMES.index(self.mode[name])
        self.mode[name] = MODE_NAMES[(index + 1) % len(MODE_NAMES)]
        sound = self.sounds.get(name)
        if sound is not None:
            sound.stop()   # changing mode silences the pad so nothing gets stuck
        self.loop_on.discard(name)
        self.save_settings()
        self.refresh_pads()

    # -------------------------------------------------------------- mix page
    def open_mix_window(self):
        if self.mix_window is not None and self.mix_window.winfo_exists():
            self.mix_window.lift()
            return

        win = tk.Toplevel(self.root)
        win.withdraw()      # shown once it is built
        win.title(f"{APP_TITLE} - Mix")
        win.resizable(False, False)   # the window is exactly as big as its contents
        style_window(win)
        self.mix_window = win
        self.mix_widgets = {}

        note = tk.Label(win, text="MIX  -  Volume: loudness of the pad.   Decay: how long (ms) the "
                                  "sound fades out after it is turned off.   Overlap: Sustain pads "
                                  "only - ticked = pressing again plays on top, unticked = restarts "
                                  "the sound.   Hold the pad name to try a sound.   Right-click a pad "
                                  "in the right block to set its End quantisation (where a live "
                                  "loop ends after your last trigger) and End mode (on / post).",
                        anchor="w", justify="left", font=(UI_FONT_FAMILY, 9))
        SKIN.paint(note, bg="bg", fg="muted")
        note.grid(row=0, column=0, sticky="w", padx=12, pady=(10, 4))

        grid = tk.Frame(win, bd=0)
        SKIN.paint(grid, bg="bg")
        grid.grid(row=1, column=0, padx=10, pady=(6, 10))

        small = (UI_FONT_FAMILY, 9)
        for r, letter in enumerate(ROW_LETTERS):
            for c, number in enumerate(COLUMN_NUMBERS):
                name = f"{letter}{number}"
                outline = BLOCK_COLORS[c // BLOCK_WIDTH]
                left_gap = BLOCK_SPACING // 2 if (c % BLOCK_WIDTH == 0 and c > 0) else 0

                # A rounded box with an outline in the block colour (no glow here).
                box = RoundedBox(grid, fill="mix_box", outline=outline,
                                 thickness=MIX_OUTLINE_THICKNESS, radius=MIX_RADIUS, pad=8,
                                 fit=True, outer="bg")
                box.grid(row=r, column=c, padx=(3 + left_gap, 3), pady=3)
                cell = box.inner
                cell.columnconfigure(0, weight=1)

                # Row 0: pad name (hold it to audition) + Overlap tick box
                head = tk.Frame(cell, bd=0)
                SKIN.paint(head, bg="mix_box")
                head.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 2))
                head.columnconfigure(1, weight=1)
                RoundButton(head, text=f"▶ {name}", variant="mixbtn", fg=outline,
                            bg_token="mix_box", radius=8, padx=9, pady=3,
                            font=(UI_FONT_FAMILY, 10, "bold"),
                            press=lambda n=name: self.trigger(n),
                            release=lambda n=name: self.release_pad(n)
                            ).grid(row=0, column=0, sticky="w")
                RoundCheck(head, "Overlap", self.overlap[name],
                           lambda value, n=name: self.set_overlap(n, value)
                           ).grid(row=0, column=1, sticky="e")

                # Rows 1-2: volume   |   Rows 3-4: decay
                vol_entry, vol_scale = self.make_slider_row(
                    cell, 1, "Volume %", 100, self.volume[name],
                    lambda v, n=name: self.set_volume(n, v), outline)
                dec_entry, dec_scale = self.make_slider_row(
                    cell, 3, "Decay ms", DECAY_MAX_MS, self.decay[name],
                    lambda v, n=name: self.set_decay(n, v), outline)
                self.mix_widgets[name] = {"vol_entry": vol_entry, "vol_scale": vol_scale,
                                          "dec_entry": dec_entry, "dec_scale": dec_scale}

                # Live-loop pads also show their End quantisation (right-click the box to change).
                if block_of(name) == LIVE_LOOP_BLOCK:
                    end_label = tk.Label(cell, text=self.end_label_text(name), font=small)
                    SKIN.paint(end_label, bg="mix_box", fg="mix_muted")
                    end_label.grid(row=5, column=0, columnspan=2, pady=(0, 2))
                    self.mix_widgets[name]["end_label"] = end_label
                    self.bind_right_click(box, lambda e, n=name: self.show_end_quant_menu(e, n))

        # Make the note wrap to the width of the boxes instead of stretching the window.
        win.update()     # lets the rounded boxes measure themselves first
        note.config(wraplength=max(400, grid.winfo_reqwidth() - 20))

        win.protocol("WM_DELETE_WINDOW", self.close_mix_window)
        win.deiconify()

    def make_slider_row(self, cell, row, label, maximum, value, on_change, slider_color):
        """A label + number box on one line and a fader below it. Both stay in sync.
        on_change(number) is called whenever the value changes.
        slider_color = colour of the filled part of the fader (the block colour)."""
        line = tk.Frame(cell, bd=0)
        SKIN.paint(line, bg="mix_box")
        line.grid(row=row, column=0, columnspan=2, sticky="ew")
        line.columnconfigure(0, weight=1)
        name_label = tk.Label(line, text=label, anchor="w", font=(UI_FONT_FAMILY, 9))
        SKIN.paint(name_label, bg="mix_box", fg="mix_text")
        name_label.grid(row=0, column=0, sticky="w")
        text = tk.StringVar(value=str(value))
        entry = tk.Entry(line, textvariable=text, width=5, justify="right", relief="flat", bd=0,
                         highlightthickness=1, font=(UI_FONT_FAMILY, 9))
        SKIN.paint(entry, bg="mix_field", fg="mix_text", insertbackground="mix_text",
                   highlightbackground="field_line", highlightcolor=slider_color)
        entry.grid(row=0, column=1, sticky="e", ipady=1)

        state = {"value": value}

        def from_slider(number):
            text.set(str(number))
            state["value"] = number
            on_change(number)

        slider = FaderSlider(cell, maximum, value, from_slider, slider_color)
        slider.grid(row=row + 1, column=0, columnspan=2, sticky="ew", pady=(0, 4))

        def apply(number):
            number = self.clean_number(number, state["value"], maximum)
            text.set(str(number))
            slider.set(number)
            if number != state["value"]:
                state["value"] = number
                on_change(number)

        entry.bind("<Return>", lambda e: (apply(text.get()), self.mix_window.focus_set()))
        entry.bind("<FocusOut>", lambda e: apply(text.get()))
        return entry, slider

    def set_volume(self, name, percent):
        self.volume[name] = percent
        sound = self.sounds.get(name)
        if sound is not None:
            sound.set_volume(percent / 100.0)   # takes effect immediately, even while playing
        self.schedule_save()

    def set_decay(self, name, milliseconds):
        self.decay[name] = milliseconds
        self.schedule_save()

    def set_overlap(self, name, on):
        self.overlap[name] = bool(on)
        self.schedule_save()

    def close_mix_window(self):
        self.mix_window.destroy()
        self.mix_window = None
        self.mix_widgets = {}

    def bind_right_click(self, widget, handler):
        """Right-click works anywhere on a box, including all the little widgets inside it."""
        widget.bind("<Button-3>", handler)
        for child in widget.winfo_children():
            self.bind_right_click(child, handler)

    def show_end_quant_menu(self, event, name):
        """Mix page, right-click on a live-loop pad: choose its end quantisation."""
        menu = make_menu(self.mix_window)
        menu.add_command(label=f"Pad {name} - end quantisation", state="disabled")
        menu.add_command(label="(where a live loop ends after your last trigger)", state="disabled")
        menu.add_separator()
        for label in END_QUANT_LABELS:
            mark = "✓  " if label == self.end_quant[name] else "      "
            menu.add_command(label=mark + label,
                             command=lambda n=name, l=label: self.set_end_quant(n, l))
        menu.add_separator()
        menu.add_command(label="End mode", state="disabled")
        for mode, text in (("on", "on  -  end ON your last trigger if it is on the beat"),
                           ("post", "post  -  always end AFTER your last trigger")):
            mark = "✓  " if mode == self.end_mode[name] else "      "
            menu.add_command(label=mark + text,
                             command=lambda n=name, m=mode: self.set_end_mode(n, m))
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()

    def end_label_text(self, name):
        return f"End: {self.end_quant[name]} {self.end_mode[name]}"

    def set_end_quant(self, name, label):
        self.end_quant[name] = label
        self.refresh_end_label(name)
        self.schedule_save()

    def set_end_mode(self, name, mode):
        self.end_mode[name] = mode
        self.refresh_end_label(name)
        self.schedule_save()

    def refresh_end_label(self, name):
        widgets = self.mix_widgets.get(name, {})
        if "end_label" in widgets:
            widgets["end_label"].config(text=self.end_label_text(name))

    # --------------------------------------------------- metronome and beat clock
    def build_loop_controls(self, bar):
        """Top bar, right side:   [loop text] [light] [Metronome] BPM [..]  Quantize [..]  [Mix]
        (packed from right to left, starting next to the Mix button)"""
        small = (UI_FONT_FAMILY, 9)

        self.quantize_menu = DropDown(bar, QUANT_LABELS, self.quantize_label,
                                      self.on_quantize_change, bg_token="bar", padx=11)
        self.quantize_menu.pack(side="right", padx=(0, 10))
        quantize_label = tk.Label(bar, text="Quantize", font=small)
        SKIN.paint(quantize_label, bg="bar", fg="muted")
        quantize_label.pack(side="right", padx=(8, 6))

        self.bpm_var = tk.StringVar(value=f"{self.bpm:g}")
        self.bpm_entry = tk.Entry(bar, textvariable=self.bpm_var, width=5, justify="center",
                                  relief="flat", bd=0, highlightthickness=1, font=small)
        SKIN.paint(self.bpm_entry, bg="field", fg="text", insertbackground="text",
                   highlightbackground="field_line", highlightcolor="accent")
        self.bpm_entry.pack(side="right", padx=(0, 10), ipady=5)
        self.bpm_entry.bind("<Return>", lambda e: (self.apply_bpm(), self.root.focus_set()))
        self.bpm_entry.bind("<FocusOut>", lambda e: self.apply_bpm())
        bpm_label = tk.Label(bar, text="BPM", font=small)
        SKIN.paint(bpm_label, bg="bar", fg="muted")
        bpm_label.pack(side="right", padx=(8, 6))

        self.metro_button = RoundButton(bar, text="Metronome: OFF", bg_token="bar", padx=11,
                                        texts=["Metronome: OFF", "Metronome: ON"],
                                        command=self.toggle_metronome)
        self.metro_button.pack(side="right", padx=(0, 4))

        self.led = tk.Canvas(bar, width=22, height=22, highlightthickness=0, bd=0)
        SKIN.paint(self.led, bg="bar")
        self.led_dot = self.led.create_oval(3, 3, 19, 19, width=1)
        SKIN.hook(self.led, self.paint_led)
        self.paint_led()
        self.led.pack(side="right", padx=(0, 6))

        self.loop_label = tk.Label(bar, text="", font=(UI_FONT_FAMILY, 10, "bold"))
        SKIN.paint(self.loop_label, bg="bar")
        self.loop_label.pack(side="right", padx=(0, 10))

    def paint_led(self):
        self.led.itemconfig(self.led_dot, fill=THEME["led_off"], outline=THEME["led_ring"])

    def on_root_click(self, event):
        if event.widget is not self.bpm_entry:
            self.root.focus_set()

    def on_quantize_change(self, value):
        self.quantize_label = value
        self.save_settings()

    def toggle_metronome(self):
        self.metronome_on = not self.metronome_on
        if self.metronome_on:
            self.metro_button.config(text="Metronome: ON", variant="on")
        else:
            self.metro_button.config(text="Metronome: OFF", variant="normal")

    def apply_bpm(self):
        new = self.clean_bpm(self.bpm_var.get(), self.bpm)
        if abs(new - self.bpm) < 1e-9:
            self.bpm_var.set(f"{self.bpm:g}")
            return
        if self.loop_state != "idle":
            self.bpm_var.set(f"{self.bpm:g}")
            self.set_status("The tempo is locked while live looping. Finish (Left Ctrl) or "
                            "cancel (Esc) first.")
            return
        self.bpm = new
        self.bpm_var.set(f"{new:g}")
        self.save_settings()
        self.restart_clock()

    def make_click_sound(self):
        """Builds the metronome click: a short beep that fades away."""
        try:
            freq, _fmt, channels = pygame.mixer.get_init()
            count = int(freq * CLICK_LENGTH_MS / 1000)
            data = array.array("h")
            for i in range(count):
                fade = math.exp(-5.0 * i / max(1, count))
                value = int(30000 * math.sin(2 * math.pi * CLICK_FREQ_HZ * i / freq) * fade)
                for _ in range(channels):
                    data.append(value)
            sound = pygame.mixer.Sound(buffer=data.tobytes())
            sound.set_volume(CLICK_VOLUME)
            return sound
        except Exception:
            return None

    def restart_clock(self):
        """(Re)starts the beat clock - used at start-up and whenever the tempo changes."""
        if self.tick_job is not None:
            self.root.after_cancel(self.tick_job)
        self.clock_t0 = time.perf_counter() + 0.1
        self.beat_index = 0
        self.schedule_next_tick()

    def schedule_next_tick(self):
        ideal = self.clock_t0 + self.beat_index * 60.0 / self.bpm
        wait_ms = int((ideal - time.perf_counter()) * 1000) - TIMING_SPIN_MS
        self.tick_job = self.root.after(max(1, wait_ms), self.metronome_tick)

    def metronome_tick(self):
        if not self.alive:
            return
        interval = 60.0 / self.bpm
        ideal = self.clock_t0 + self.beat_index * interval
        now = time.perf_counter()
        if now - ideal > interval * 0.5:
            # The window was frozen for a moment (e.g. while being dragged): restart the beat here.
            self.clock_t0 = now - self.beat_index * interval
            ideal = now
        elif 0 < ideal - now < 0.05:
            while time.perf_counter() < ideal:
                pass   # wait out the last few milliseconds precisely
        self.on_beat(ideal)
        self.beat_index += 1
        self.schedule_next_tick()

    def on_beat(self, ideal):
        """Called exactly on every beat. 'ideal' is the beat's exact clock time."""
        click = self.metronome_on
        if self.loop_state == "countin":
            if self.countin_done < COUNT_IN_BEATS:
                self.countin_done += 1
                click = click or COUNT_IN_CLICKS_ALWAYS
                self.set_loop_status(f"Count-in {self.countin_done}/{COUNT_IN_BEATS}", THEME["warn"])
            else:
                # The beat after the last count-in click: recording starts right here.
                self.loop_state = "recording"
                self.rec_start = ideal
                self.set_loop_status("● REC", THEME["rec"])
                self.set_status(f"Recording on {self.loop_target}: play your beat.  "
                                "Left Ctrl = stop and save,  Esc = cancel.")
        if click and self.click_sound is not None:
            self.click_sound.play()
        self.led.itemconfig(self.led_dot, fill=THEME["led_on"])
        self.root.after(BEAT_FLASH_MS, self.beat_light_off)

    def beat_light_off(self):
        if self.alive:
            self.led.itemconfig(self.led_dot, fill=THEME["led_off"])

    def set_loop_status(self, text, color=None):
        self.loop_label.config(text=text, fg=color or THEME["rec"])

    # ------------------------------------------------------------ live looping
    def free_loop_number(self, name):
        """The lowest unused loop number (1 ... MAX_LOOPS_PER_PAD) in a pad's folder, or None."""
        used = set()
        for f in self.list_audio_files(name):
            match = LOOP_FILE_RE.match(f)
            if match:
                used.add(int(match.group(1)))
        for number in range(1, MAX_LOOPS_PER_PAD + 1):
            if number not in used:
                return number
        return None

    def start_live_loop(self, name):
        """Right-click menu > Live looping: count-in, then record until Left Ctrl."""
        if self.loop_state != "idle":
            return
        if block_of(name) != LIVE_LOOP_BLOCK:
            return
        if self.free_loop_number(name) is None:
            self.set_status(f"{name} already has {MAX_LOOPS_PER_PAD} loops. "
                            "Delete one from its folder first.")
            return
        self.loop_state = "countin"
        self.loop_target = name
        self.countin_done = 0
        self.rec_events = []
        self.set_loop_status("Get ready...", THEME["warn"])
        self.set_status(f"Live looping on {name}: recording starts after {COUNT_IN_BEATS} clicks.  "
                        "Left Ctrl = stop and save,  Esc = cancel.")

    def reset_live_loop(self):
        self.loop_state = "idle"
        self.loop_target = None
        self.rec_events = []
        self.set_loop_status("")

    def cancel_live_loop(self, message="Live looping cancelled - nothing was saved."):
        self.reset_live_loop()
        self.set_status(message)

    def log_event(self, kind, name):
        """While live looping, remember every press/release together with the pad's settings."""
        if self.loop_state == "idle":
            return
        snap = None
        if kind == "press":
            snap = {"mode": self.mode[name], "volume": self.volume[name],
                    "decay": self.decay[name], "overlap": self.overlap[name],
                    "sound": self.sounds[name]}
        self.rec_events.append((time.perf_counter(), kind, name, snap))

    def finish_live_loop(self):
        """Left Ctrl: quantize what was played, render it to audio and save it as loopN.wav."""
        target, raw, rec_start = self.loop_target, self.rec_events, self.rec_start
        self.reset_live_loop()
        try:
            beat = 60.0 / self.bpm
            events = prepare_events(raw, rec_start, QUANT_VALUES[self.quantize_label] * beat)
            if not any(e[1] == "press" for e in events):
                self.set_status("Nothing was played - no loop saved.")
                return
            number = self.free_loop_number(target)
            if number is None:
                self.set_status(f"{target} already has {MAX_LOOPS_PER_PAD} loops - not saved.")
                return
            end_step = QUANT_VALUES[self.end_quant[target]] * beat
            length = loop_length_seconds(events, end_step, self.end_mode[target] == "on")
            freq, _fmt, channels = pygame.mixer.get_init()
            audio = render_loop(events, length, freq, channels)
            file_name = f"{LOOP_FILE_PREFIX}{number}.wav"
            write_wav(os.path.join(self.pad_dir(target), file_name), audio, freq, channels)
        except Exception as e:
            self.set_status(f"Could not save the loop: {e}")
            return
        self.choice[target] = file_name
        self.save_settings()
        self.load_samples()
        self.set_status(f"Saved {file_name} on {target} ({length / beat:g} beats at "
                        f"{self.bpm:g} BPM). Set the pad to Loop mode to repeat it.")

    # --------------------------------------------------- leaving the project
    def go_home(self):
        """Home button: save, silence everything and return to the home page."""
        if self.on_home is not None:
            self.on_home()

    def shutdown(self):
        """Stops this screen completely so the window can show the home page instead."""
        if not self.alive:
            return
        if self.save_job is not None:
            self.root.after_cancel(self.save_job)
        self.save_settings()
        self.alive = False
        for job in [self.poll_job, self.reload_job, self.tick_job, *self.release_jobs.values()]:
            if job is not None:
                try:
                    self.root.after_cancel(job)
                except Exception:
                    pass
        set_audio_restart_hook(None)
        pygame.mixer.stop()
        if self.mix_window is not None:
            try:
                self.mix_window.destroy()
            except Exception:
                pass
            self.mix_window = None
        for sequence in ("<Button-1>", "<KeyPress>", "<KeyRelease>"):
            self.root.unbind(sequence)
        self.root.attributes("-fullscreen", False)
        for child in list(self.root.winfo_children()):
            if not isinstance(child, tk.Toplevel):   # the Settings window stays open
                child.destroy()

    # ------------------------------------------------------------------ close
    def on_close(self):
        if self.save_job is not None:
            self.root.after_cancel(self.save_job)
        self.save_settings()
        self.alive = False
        pygame.mixer.quit()
        self.root.destroy()


class Launcher:
    """Switches the window between the home page and a project, and looks after the theme."""

    def __init__(self, root):
        self.root = root
        self.home = None
        self.app = None
        self.settings = None
        self.app_settings = load_app_settings()
        THEME.set_mode(self.app_settings.get("theme_mode", DEFAULT_THEME_MODE))
        SKIN.paint(root, bg="home_bg")
        SKIN.watch_window(root)
        self.watch_system_theme()

    def show_home(self):
        self.home = HomePage(self.root, self.open_project, self.set_theme_mode)

    def open_project(self, path):
        if self.home is not None:
            self.home.destroy()
            self.home = None
        try:
            self.app = SamplerApp(self.root, path, on_home=self.go_home,
                                  on_settings=self.open_settings)
        except Exception as e:
            messagebox.showerror(APP_TITLE, f"Could not open the project:\n{path}\n\n{e}")
            for child in list(self.root.winfo_children()):
                if not isinstance(child, tk.Toplevel):
                    child.destroy()
            self.app = None
            self.show_home()

    def go_home(self):
        if self.app is not None:
            self.app.shutdown()
            self.app = None
        self.show_home()

    # ---- settings and theme
    def open_settings(self):
        if self.settings is not None and self.settings.exists():
            self.settings.lift()
            return
        self.settings = SettingsWindow(self.root, self.set_theme_mode)

    def set_theme_mode(self, mode):
        """Called from Settings > General: switch the whole program and remember the choice."""
        THEME.set_mode(mode)
        self.app_settings = load_app_settings()
        self.app_settings["theme_mode"] = THEME.mode
        save_app_settings(self.app_settings)
        SKIN.apply()

    def watch_system_theme(self):
        """In Auto mode, follow the system when it switches between light and dark."""
        if THEME.mode == "auto" and THEME.set_mode("auto"):
            SKIN.apply()
            if self.settings is not None and self.settings.exists():
                self.settings.refresh_general()
            if self.home is not None:
                self.home.refresh_settings()
        self.root.after(THEME_WATCH_MS, self.watch_system_theme)


AUDIO_RESTART_HOOK = None

# A short memory of the latest key presses and sound events. It is written to tsampler_log.txt
# whenever audio is restarted, so a problem can be traced afterwards.
AUDIO_TRACE = collections.deque(maxlen=250)


def trace(text):
    AUDIO_TRACE.append(f"{time.time() % 1000:8.3f}  {text}")


def busy_channels():
    try:
        return sum(1 for i in range(pygame.mixer.get_num_channels())
                   if pygame.mixer.Channel(i).get_busy())
    except Exception:
        return -1


def dump_trace(title):
    write_error_log(f"--- {title} --- (newest last; columns: seconds, event)\n  "
                    + "\n  ".join(AUDIO_TRACE))


def set_audio_restart_hook(function):
    """The open project registers its 'restart audio' function here (Settings > Audio uses it)."""
    global AUDIO_RESTART_HOOK
    AUDIO_RESTART_HOOK = function


ERROR_LOG_PATH = os.path.join(DATA_DIR, "tsampler_log.txt")


def write_error_log(text):
    """Adds a line to tsampler_log.txt (in the program's settings folder) (useful when reporting a problem)."""
    try:
        with open(ERROR_LOG_PATH, "a", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S  ") + text + "\n")
    except Exception:
        pass


def load_sound(path):
    """Load a sound file as a pygame Sound at its correct pitch.
    For .wav files the sample rate stored in the file is read and the audio is converted to the
    mixer's rate here. Anything unusual (or other file types) is left to pygame."""
    if CONVERT_SAMPLE_RATE and path.lower().endswith(".wav"):
        try:
            return load_wav_exact(path)
        except Exception:
            pass
    return pygame.mixer.Sound(path)


def load_wav_exact(path):
    mixer_rate, _fmt, mixer_channels = pygame.mixer.get_init()
    with wave.open(path, "rb") as w:
        channels, width, rate = w.getnchannels(), w.getsampwidth(), w.getframerate()
        raw = w.readframes(w.getnframes())
    if width == 1:
        data = (np.frombuffer(raw, dtype=np.uint8).astype(np.float32) - 128.0) / 128.0
    elif width == 2:
        data = np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768.0
    elif width == 3:
        b = np.frombuffer(raw, dtype=np.uint8).reshape(-1, 3).astype(np.int32)
        ints = b[:, 0] | (b[:, 1] << 8) | (b[:, 2] << 16)
        ints = np.where(ints & 0x800000, ints - 0x1000000, ints)
        data = ints.astype(np.float32) / 8388608.0
    elif width == 4:
        data = np.frombuffer(raw, dtype="<i4").astype(np.float32) / 2147483648.0
    else:
        raise ValueError("unsupported sample width")
    data = data[: (len(data) // channels) * channels].reshape(-1, channels)
    if len(data) == 0:
        raise ValueError("empty file")
    # to the mixer's channel count (1 or 2)
    if mixer_channels == 1:
        data = data.mean(axis=1, keepdims=True)
    elif channels == 1:
        data = np.repeat(data, 2, axis=1)
    else:
        data = data[:, :2]
    # to the mixer's sample rate
    if rate != mixer_rate:
        n_out = max(1, int(round(len(data) * mixer_rate / rate)))
        x_old = np.arange(len(data), dtype=np.float64)
        x_new = np.linspace(0, len(data) - 1, n_out)
        data = np.stack([np.interp(x_new, x_old, data[:, c]) for c in range(data.shape[1])], axis=1)
    out = np.clip(data * 32767.0, -32768, 32767).astype("<i2")
    return pygame.mixer.Sound(buffer=out.tobytes())


HEARTBEAT = {"pos": 0, "changed": 0.0, "on": False}


def start_heartbeat():
    """Plays a silent stream. Its playback position only moves while the sound card is really
    taking audio, so a frozen position means the audio output has stalled."""
    HEARTBEAT["on"] = False
    try:
        path = os.path.join(tempfile.gettempdir(), "tsampler_silence.wav")
        if not os.path.exists(path):
            with wave.open(path, "wb") as w:
                w.setnchannels(1)
                w.setsampwidth(2)
                w.setframerate(22050)
                w.writeframes(b"\x00\x00" * 22050)        # 1 second of silence
        pygame.mixer.music.load(path)
        pygame.mixer.music.set_volume(0.0)
        pygame.mixer.music.play(loops=-1)
        HEARTBEAT.update(pos=-1, changed=time.time(), on=True)
    except Exception:
        HEARTBEAT["on"] = False


def audio_output_stalled():
    """True when the silent stream has not moved for STALL_SECONDS."""
    if not HEARTBEAT["on"]:
        return False
    try:
        pos = pygame.mixer.music.get_pos()
    except Exception:
        return False
    now = time.time()
    if pos != HEARTBEAT["pos"]:
        HEARTBEAT["pos"], HEARTBEAT["changed"] = pos, now
        return False
    return now - HEARTBEAT["changed"] > STALL_SECONDS


def start_audio():
    """Start the sound system, trying each audio driver in AUDIO_DRIVERS. Returns None when it
    worked, otherwise the last error message."""
    saved = load_app_settings()
    rate = saved.get("audio_rate", AUDIO_FREQUENCY)
    first = saved.get("audio_driver", None)
    drivers = list(AUDIO_DRIVERS)
    if first is not None:                       # the one chosen in Settings > Audio goes first
        drivers = [first] + [d for d in drivers if d != first]
    last_error = None
    for driver in drivers:
        if driver:
            os.environ["SDL_AUDIODRIVER"] = driver
        else:
            os.environ.pop("SDL_AUDIODRIVER", None)
        try:
            pygame.mixer.quit()
            pygame.mixer.pre_init(rate, -16, 2, AUDIO_BUFFER)
            pygame.mixer.init()
            pygame.mixer.set_num_channels(MAX_SIMULTANEOUS_SOUNDS)
            start_heartbeat()
            return None
        except Exception as e:
            last_error = e
    return last_error


def main():
    root = tk.Tk()

    def log_callback_error(exc_type, exc, tb):
        import traceback
        write_error_log("".join(traceback.format_exception(exc_type, exc, tb)))
    root.report_callback_exception = log_callback_error
    error = start_audio()
    if error:
        messagebox.showerror(APP_TITLE, f"Could not start the audio system:\n{error}")
        return
    Launcher(root).show_home()
    root.mainloop()


if __name__ == "__main__":
    main()
