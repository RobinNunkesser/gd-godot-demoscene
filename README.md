# Copper Odyssey (Demoscene & Agentic Asset Pipeline)

Interaktive C64-/Amiga-Technik-Demo mit spielbarem **Hidden Part** in **Godot 4**, deren komplette Audio-, 2D-Vektor-, Textur- und 3D-Mesh-Assets reproduzierbar über eine externe CLI-Pipeline (`tools/build_assets.py`) erzeugt werden.

---

## 🛠️ Die externe CLI-Asset-Pipeline (`tools/build_assets.py`)

| Asset-Typ | Tool / Pipeline | Ausgabe |
| :--- | :--- | :--- |
| **Amiga Chiptune** | Python ProTracker `.mod` + `openmpt123` | `assets/audio/demo_chiptune.wav` |
| **Moderne Musik** | Python MIDI + `FluidSynth` (`.sf2`) | `assets/audio/demo_modern.wav` |
| **Retro/DSP SFX** | Python `numpy` + `wave` (Sweeps, Noise, Arps) | `assets/audio/sfx_*.wav` |
| **2D Vektor-UI** | SVG + `rsvg-convert` | `assets/sprites/*.png` |
| **PBR & C64 Texturen** | `numpy` Sobel-Normal-Map + `ImageMagick` C64-Dither | `assets/textures/hull_*.png` |
| **3D-Meshes** | Python Binary glTF 2.0 Exporter | `assets/models/*.glb` |

Pipeline neu ausführen:
```bash
python3 tools/build_assets.py
```

---

## 🎮 Steuerung

| Taste | Aktion |
| :--- | :--- |
| **Leertaste** | Umschalten: Demo Showcase $\leftrightarrow$ **Hidden Part** (3D-Shooter) |
| **M** | Audio umschalten: Amiga `.mod` (`openmpt123`) $\leftrightarrow$ `FluidSynth` MIDI |
| **Tab** | Render-Modus: PBR + Normal Map $\leftrightarrow$ C64 16-Farb-Dither + CRT-Scanlines |
| **WASD / Pfeiltasten** | Raumschiff steuern (im Hidden Part) |
| **F / Enter** | Laser abfeuern (im Hidden Part) |

---

## 🧪 Verifikation

```bash
godot --headless -s test_gameplay.gd
```
