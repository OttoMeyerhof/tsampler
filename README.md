# τSampler

A 27-pad **keyboard sampler** for Windows. Put a sound in each pad's folder, give each pad a key, and play.
Free and open source (MIT).

![τSampler](docs/screenshots/sampler-dark.png)

> **Status: v0.1.0 alpha.** It works and is used, but it is still changing and has rough edges. Bug reports are welcome.

## Features

- **27 pads** in three coloured 3x3 blocks. Every pad is a folder (`A1` ... `C9`) that holds its sound.
- **Keys:** assign any key to any pad. Several pads can share one key and then play together.
- **Three modes per pad:** *one-shot* (plays while the key is held), *sustain* (plays the whole sound), *loop*.
- **Mix page:** volume, decay (fade-out) and overlap for every pad.
- **Several sounds per pad:** right-click a pad to pick one of up to six files in its folder.
- **Metronome and quantize:** tempo, beat light, and quantized triggering.
- **Live looping** on the right-hand block: play a pattern, press Left Ctrl, and it becomes a loop (`loop1` ... `loop5`) on that pad.
- **Projects:** a home page to create and open projects. Everything is saved automatically.
- **Light, dark or automatic** colours, and audio settings (sample rate, audio system, test tone).

| Home | Mix |
|---|---|
| ![Home](docs/screenshots/home-dark.png) | ![Mix](docs/screenshots/mix-dark.png) |

## Install (Windows)

Download `tSampler.exe` from the **Releases** page and double-click it. No installation is needed.
Windows may show a "protected your PC" warning for programs it does not know yet; choose *More info* then *Run anyway*.

## Using it

1. On the home page choose **New project** and give it a name.
2. Open the **Project folder** button, put `.wav`, `.mp3` or `.ogg` files into the pad folders (`A1` ... `C9`), then press **Reload samples** (or switch **Live reload** on).
3. Click a key button under **KEYMAP**, then press the key you want for that pad.
4. Play. Click a pad's mode button to cycle one-shot / sustain / loop.

Handy keys: **F11** fullscreen, **Left Ctrl** stops a live loop recording, **Esc** cancels. Left Shift is reserved.

Projects are kept in `Documents\tSampler Projects`. Settings and the log file are in `%APPDATA%\tSampler` (both are shown in *Settings > About*).

Use only sounds you are allowed to share when you publish a project. This repository contains no sound files.

## Run or build from source

You need Python 3.10 or newer.

```
python -m pip install -r requirements.txt
python sampler.py
```

To make your own `tSampler.exe`, double-click `build.bat`. The result is `dist\tSampler.exe`.

## Problems

- **Sound stops or plays at the wrong pitch on some speakers:** open *Settings > Audio*, try another sample rate or audio system, and press *Play test tone* (it should sound like the note A).
- **Anything else:** please open an issue and attach `tsampler_log.txt` (open it through *Settings > About > Open settings folder*).

## Contributing

Issues and pull requests are welcome. The whole program is one file, `sampler.py`; the settings you are most likely to change are collected in the clearly marked "EDIT HERE" section at its top.

## Licence

MIT, see [LICENSE](LICENSE).
