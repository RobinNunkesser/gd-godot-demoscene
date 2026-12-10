#!/usr/bin/env python3
"""
Agentic Asset Pipeline for gd-godot-demoscene.
Generates all non-code assets deterministically using CLI tools and Python:
  1. Amiga ProTracker .mod -> .wav via openmpt123
  2. Standard MIDI .mid -> .wav via fluidsynth (.sf2)
  3. Procedural DSP SFX .wav via numpy + wave
  4. Vector SVG -> .png via rsvg-convert
  5. Procedural Textures, Sobel Normal Maps & C64-Dithered Variants via numpy + ImageMagick (magick)
  6. Binary glTF 2.0 (.glb) 3D Meshes via pure Python
"""

import json
import math
import os
import shutil
import struct
import subprocess
import sys
import wave
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
AUDIO_DIR = ASSETS / "audio"
SPRITES_DIR = ASSETS / "sprites"
TEXTURES_DIR = ASSETS / "textures"
MODELS_DIR = ASSETS / "models"

_PKG_ROOT = ROOT.parents[4] / "packages" / "python" / "pypi-agentic-asset-pipeline"
if _PKG_ROOT.is_dir() and str(_PKG_ROOT) not in sys.path:
    sys.path.insert(0, str(_PKG_ROOT))

from agentic_asset_pipeline import find_soundfont, normalize_wav

for d in (AUDIO_DIR, SPRITES_DIR, TEXTURES_DIR, MODELS_DIR):
    d.mkdir(parents=True, exist_ok=True)


# ---------------------------------------------------------------------------
# 1. Amiga ProTracker .mod Generator + openmpt123 Render
# ---------------------------------------------------------------------------
PERIOD_TABLE = {
    "C-1": 856, "D-1": 762, "E-1": 678, "F-1": 640, "G-1": 570, "A-1": 508, "B-1": 453,
    "C-2": 428, "D-2": 381, "E-2": 339, "F-2": 320, "G-2": 285, "A-2": 254, "B-2": 226,
    "C-3": 214, "D-3": 190, "E-3": 170, "F-3": 160, "G-3": 143, "A-3": 127, "B-3": 113,
    "C-4": 107, "D-4": 95,  "E-4": 85,  "F-4": 80,  "G-4": 71,  "A-4": 64,  "B-4": 57,
}


def _pack_mod_note(sample_num: int, period: int, effect_cmd: int = 0, effect_val: int = 0) -> bytes:
    b0 = (sample_num & 0xF0) | ((period >> 8) & 0x0F)
    b1 = period & 0xFF
    b2 = ((sample_num & 0x0F) << 4) | (effect_cmd & 0x0F)
    b3 = effect_val & 0xFF
    return bytes([b0, b1, b2, b3])


def build_amiga_mod(out_mod: Path) -> None:
    title = b"COPPER ODYSSEY".ljust(20, b"\x00")[:20]
    rng = np.random.default_rng(42)

    # 6 hand-crafted 8-bit Amiga PCM instruments with real envelopes
    # 1: Punchy 808 Kick (2048 bytes, one-shot)
    t_k = np.linspace(0, 1, 2048, endpoint=False)
    k_phase = np.cumsum(2 * math.pi * (160.0 * np.exp(-9.0 * t_k) + 42.0) / 8363.0)
    s_kick = np.clip((np.sin(k_phase) * 0.9 + np.sin(k_phase * 2) * 0.25) * np.exp(-4.0 * t_k) * 124, -127, 127).astype(np.int8)

    # 2: Gated Amiga Snare (2400 bytes, one-shot)
    t_sn = np.linspace(0, 1, 2400, endpoint=False)
    sn_body = np.sin(2 * math.pi * (190.0 * np.exp(-6.0 * t_sn) + 110.0) * t_sn * 0.28)
    sn_noise = rng.uniform(-1.0, 1.0, 2400)
    s_snare = np.clip((sn_body * 0.45 + sn_noise * 0.75) * np.exp(-3.8 * t_sn) * 122, -127, 127).astype(np.int8)

    # 3: Crisp 16th Hi-Hat (640 bytes, one-shot)
    t_hh = np.linspace(0, 1, 640, endpoint=False)
    hh_raw = rng.uniform(-1.0, 1.0, 640)
    hh_hp = hh_raw - np.roll(hh_raw, 1) * 0.85
    s_hat = np.clip(hh_hp * np.exp(-7.5 * t_hh) * 105, -127, 127).astype(np.int8)

    # 4: Resonant Saw/Sub Pluck Bass (64-byte single-cycle waveform)
    ph_b = np.linspace(0, 1, 64, endpoint=False)
    bass_wave = (2.0 * ph_b - 1.0) * 0.6 + np.sin(2 * math.pi * ph_b) * 0.45
    s_bass = np.clip(bass_wave * 95, -127, 127).astype(np.int8)

    # 5: Clean Warm Pulse+Saw Lead (64-byte exact single-cycle waveform, zero click)
    ph_l = np.linspace(0, 1, 64, endpoint=False)
    lead_wave = np.where(ph_l < 0.35, 0.85, -0.85) * 0.55 + (2.0 * ph_l - 1.0) * 0.45
    s_lead = np.clip(lead_wave * 92, -127, 127).astype(np.int8)

    # 6: Warm Triangle Arp (64-byte exact single-cycle waveform)
    ph_a = np.linspace(0, 1, 64, endpoint=False)
    arp_wave = 1.0 - 4.0 * np.abs(ph_a - 0.5)
    s_arp = np.clip(arp_wave * 88, -127, 127).astype(np.int8)

    samples = [
        ("KICK_808", s_kick, False, 64),
        ("SNARE_GT", s_snare, False, 58),
        ("HIHAT_16", s_hat, False, 38),
        ("BASS_SAW", s_bass, True, 54),
        ("LEAD_PWM", s_lead, True, 46),
        ("ARP_BELL", s_arp, True, 34),
    ]

    header = bytearray(title)
    for i in range(31):
        if i < len(samples):
            name, data, looped, vol = samples[i]
            length_words = len(data) // 2
            rep_start = 0
            rep_len = length_words if looped else 1
            header.extend(name.encode("ascii").ljust(22, b"\x00")[:22])
            header.extend(struct.pack(">HBBHH", length_words, 0, vol, rep_start, rep_len))
        else:
            header.extend(b"\x00" * 22 + struct.pack(">HBBHH", 0, 0, 0, 0, 1))

    # 2x 4-Pattern Arrangement rendered so we can slice exact seamless loop [1 loop : 2 loops]
    order_seq = [0, 1, 2, 3, 0, 1, 2, 3]
    header.extend(bytes([len(order_seq), 127]))
    pattern_order = order_seq + [0] * (128 - len(order_seq))
    header.extend(bytes(pattern_order))
    header.extend(b"M.K.")

    # Chord progressions per 16-row bar (64-byte cycle: C-2=261Hz/C4, A-1=220Hz/A3, A-2=440Hz/A4)
    # Keep bass in octave 1 (C-1..B-1 -> 130..247Hz) and arp in octave 2 (261..494Hz)
    chords_p0 = [("A-1", "A-2", 0x37), ("A-1", "A-2", 0x37), ("F-1", "F-2", 0x47), ("G-1", "G-2", 0x47)]
    chords_p1 = [("A-1", "A-2", 0x37), ("F-1", "F-2", 0x47), ("C-2", "C-3", 0x47), ("G-1", "G-2", 0x47)]
    chords_p2 = [("D-2", "D-3", 0x37), ("A-1", "A-2", 0x37), ("F-1", "F-2", 0x47), ("E-1", "E-2", 0x47)]
    chords_p3 = [("F-1", "F-2", 0x47), ("G-1", "G-2", 0x47), ("A-1", "A-2", 0x37), ("E-1", "E-2", 0x47)]

    # Warm, well-tuned melodies in octave 2-3 (never piercing octave 4!)
    mel_p0 = {0: ("A-2", 0x4, 0x21), 24: ("C-3", 0x4, 0x21), 32: ("B-2", 0x4, 0x21), 48: ("G-2", 0x4, 0x21)}
    mel_p1 = {
        0: ("A-2", 0x4, 0x21), 6: ("C-3", 0x0, 0x00), 12: ("E-3", 0x4, 0x21),
        16: ("F-3", 0x4, 0x21), 22: ("E-3", 0x0, 0x00), 26: ("C-3", 0x4, 0x21),
        32: ("G-3", 0x4, 0x21), 38: ("E-3", 0x0, 0x00), 44: ("C-3", 0x4, 0x21),
        48: ("D-3", 0x4, 0x21), 54: ("B-2", 0x0, 0x00), 58: ("G-2", 0x4, 0x21),
    }
    mel_p2 = {
        0: ("D-3", 0x4, 0x21), 6: ("F-3", 0x0, 0x00), 12: ("A-3", 0x4, 0x21),
        16: ("E-3", 0x4, 0x21), 22: ("C-3", 0x0, 0x00), 28: ("A-2", 0x4, 0x21),
        32: ("F-3", 0x4, 0x21), 38: ("C-3", 0x0, 0x00), 44: ("A-2", 0x4, 0x21),
        48: ("E-3", 0x4, 0x21), 56: ("G-3", 0x0, 0x00), 60: ("E-3", 0x4, 0x21),
    }
    mel_p3 = {
        0: ("A-3", 0x4, 0x21), 4: ("G-3", 0x0, 0x00), 8: ("F-3", 0x0, 0x00), 12: ("E-3", 0x0, 0x00),
        16: ("G-3", 0x4, 0x21), 20: ("F-3", 0x0, 0x00), 24: ("E-3", 0x0, 0x00), 28: ("D-3", 0x0, 0x00),
        32: ("E-3", 0x4, 0x21), 38: ("C-3", 0x0, 0x00), 44: ("A-2", 0x4, 0x21),
        48: ("B-2", 0x4, 0x21), 52: ("E-3", 0x4, 0x21), 58: ("G-3", 0x4, 0x21),
    }

    pattern_specs = [
        (chords_p0, mel_p0),
        (chords_p1, mel_p1),
        (chords_p2, mel_p2),
        (chords_p3, mel_p3),
    ]

    patterns_bytes = bytearray()
    for pat_idx, (chords, melody) in enumerate(pattern_specs):
        for row in range(64):
            bar = row // 16
            b_low, b_high, arp_hex = chords[bar]

            # Ch 0: Driving Octave Bass (16th-note pulse with clean decay)
            if row % 2 == 0:
                b_note = b_high if (row % 4 == 2) else b_low
                patterns_bytes.extend(_pack_mod_note(4, PERIOD_TABLE[b_note], 0xA, 0x03))
            else:
                patterns_bytes.extend(_pack_mod_note(0, 0, 0xA, 0x05))

            # Ch 1: Clean Expressive Lead (no wild vibrato)
            if row in melody:
                m_note, cmd, val = melody[row]
                patterns_bytes.extend(_pack_mod_note(5, PERIOD_TABLE[m_note], cmd, val))
            else:
                patterns_bytes.extend(_pack_mod_note(0, 0, 0xA, 0x01))

            # Ch 2: Classic Amiga 0xy Arpeggio in clean mid-register
            if row % 8 == 0:
                patterns_bytes.extend(_pack_mod_note(6, PERIOD_TABLE[b_high], 0x0, arp_hex))
            else:
                patterns_bytes.extend(_pack_mod_note(0, 0, 0x0, arp_hex))

            # Ch 3: Crisp Multi-Sample Drum Kit
            if pat_idx == 3 and row >= 56 and row % 2 == 0:
                patterns_bytes.extend(_pack_mod_note(2, PERIOD_TABLE["C-3"], 0xC, 40 + (row - 56) * 3))
            elif row % 8 == 0:
                patterns_bytes.extend(_pack_mod_note(1, PERIOD_TABLE["C-3"]))  # Kick
            elif row % 8 == 4:
                patterns_bytes.extend(_pack_mod_note(2, PERIOD_TABLE["C-3"]))  # Snare
            elif row % 2 == 1:
                patterns_bytes.extend(_pack_mod_note(3, PERIOD_TABLE["C-3"], 0xC, 26))  # 16th Hat
            else:
                patterns_bytes.extend(_pack_mod_note(0, 0))

    sample_bytes = bytearray()
    for _, data, _, _ in samples:
        sample_bytes.extend(data.tobytes())

    out_mod.write_bytes(bytes(header) + bytes(patterns_bytes) + bytes(sample_bytes))


def _normalize_wav(wav_path: Path, target_peak: float = 0.88, slice_frames: tuple = None) -> None:
    normalize_wav(wav_path, target_peak=target_peak, slice_frames=slice_frames, tanh_drive=1.35)


def render_mod_to_wav(mod_path: Path, wav_path: Path) -> None:
    if shutil.which("openmpt123"):
        subprocess.run(
            ["openmpt123", "--force", "--samplerate", "44100", "--output", str(wav_path), str(mod_path)],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        # 4 patterns * 64 rows * 0.12s (125 BPM speed 6) = 30.72s = 1354752 frames
        loop_frames = int(round(44100 * 30.72))
        _normalize_wav(wav_path, 0.88, (loop_frames, loop_frames * 2))
        if shutil.which("ffmpeg"):
            ogg_path = wav_path.with_suffix(".ogg")
            subprocess.run(
                ["ffmpeg", "-y", "-i", str(wav_path), "-c:a", "vorbis", "-strict", "-2", "-b:a", "192k", str(ogg_path)],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            wav_path.unlink(missing_ok=True)
            Path(str(wav_path) + ".import").unlink(missing_ok=True)


# ---------------------------------------------------------------------------
# 2. Standard MIDI Generator + FluidSynth Render (Multi-Track Synthwave)
# ---------------------------------------------------------------------------
def _vlq(val: int) -> bytes:
    out = [val & 0x7F]
    val >>= 7
    while val:
        out.append((val & 0x7F) | 0x80)
        val >>= 7
    return bytes(reversed(out))


def build_modern_midi(out_mid: Path) -> None:
    tpq = 480
    events = []
    # Tempo 122 BPM -> 491803 us/beat
    events.append((0, b"\xFF\x51\x03" + struct.pack(">I", 491803)[1:]))

    # Program Changes & Spatial FX (Reverb CC91, Chorus CC93, Pan CC10)
    # Ch 0: Saw Lead (81), Ch 1: Synth Bass (38), Ch 2: Warm Pad (89), Ch 3: Synth Arp (90)
    events.append((0, bytes([0xC0, 81])))
    events.append((0, bytes([0xC1, 38])))
    events.append((0, bytes([0xC2, 89])))
    events.append((0, bytes([0xC3, 90])))
    for ch, pan, rev, cho in [(0, 64, 95, 70), (1, 64, 25, 20), (2, 48, 110, 90), (3, 84, 85, 65)]:
        events.append((0, bytes([0xB0 | ch, 10, pan])))
        events.append((0, bytes([0xB0 | ch, 91, rev])))
        events.append((0, bytes([0xB0 | ch, 93, cho])))
    # Drum channel 9 reverb
    events.append((0, bytes([0xB9, 91, 55])))

    def add_note(ch: int, pitch: int, vel: int, start_tick: int, dur_tick: int) -> None:
        events.append((start_tick, bytes([0x90 | ch, pitch, vel])))
        events.append((start_tick + dur_tick, bytes([0x80 | ch, pitch, 0])))

    # 8-bar Synthwave progression: Am - F - C - G | Dm - Am - F - E7
    bars = [
        (45, [57, 60, 64, 67]),  # Am7
        (41, [53, 57, 60, 64]),  # Fmaj7
        (36, [48, 52, 55, 59]),  # Cmaj7
        (43, [55, 59, 62, 67]),  # G6
        (38, [50, 53, 57, 60]),  # Dm7
        (45, [57, 60, 64, 67]),  # Am7
        (41, [53, 57, 60, 64]),  # Fmaj7
        (40, [52, 56, 59, 62]),  # E7
    ]

    bar_len = tpq * 4
    step16 = tpq // 4

    # 2x 8-bar loop so bars 8..15 inherit reverb/pad tail seamlessly from bar 7
    melody_events = [
        # Bar 0 (Am)
        (0, 69, 108, 3), (3, 72, 105, 3), (6, 76, 112, 6), (12, 74, 100, 4),
        # Bar 1 (F)
        (16, 72, 110, 4), (20, 76, 108, 4), (24, 77, 115, 4), (28, 76, 104, 4),
        # Bar 2 (C)
        (32, 79, 115, 6), (38, 76, 105, 4), (42, 72, 100, 6),
        # Bar 3 (G)
        (48, 74, 110, 6), (54, 71, 102, 4), (58, 67, 98, 6),
        # Bar 4 (Dm)
        (64, 74, 112, 3), (67, 77, 110, 3), (70, 81, 118, 6), (76, 79, 106, 4),
        # Bar 5 (Am)
        (80, 76, 112, 4), (84, 72, 104, 4), (88, 69, 106, 8),
        # Bar 6 (F)
        (96, 77, 114, 4), (100, 76, 108, 4), (104, 72, 105, 4), (108, 69, 100, 4),
        # Bar 7 (E7)
        (112, 76, 116, 6), (118, 79, 118, 6), (124, 80, 115, 4),
    ]

    for loop_pass in range(2):
        pass_offset = loop_pass * 8 * bar_len
        for bar_idx, (bass_root, chord) in enumerate(bars):
            t0 = pass_offset + bar_idx * bar_len

            # Ch 2: Lush sustained chord pad
            for p in chord:
                add_note(2, p, 68, t0, bar_len - 20)

            # Ch 1: Rolling 16th-note Synthwave Bassline with octave bounce
            for s in range(16):
                st = t0 + s * step16
                pitch = bass_root + 12 if (s % 4 == 2) else bass_root
                vel = 108 if (s % 4 == 0) else 82
                add_note(1, pitch, vel, st, step16 - 15)

            # Ch 3: Sparkling 16th-note Arpeggio
            for s in range(16):
                st = t0 + s * step16
                p = chord[s % len(chord)] + 12
                add_note(3, p, 72 if (s % 2 == 0) else 56, st, step16 - 10)

            # Ch 9: Punchy Synthwave Drums
            if bar_idx % 4 == 0:
                add_note(9, 49, 105, t0, tpq * 2)
            for beat in range(4):
                bt = t0 + beat * tpq
                add_note(9, 36, 118, bt, step16 * 2)
                if beat in (1, 3):
                    add_note(9, 38, 114, bt, step16 * 2)
            for s in range(16):
                st = t0 + s * step16
                if s % 4 == 2:
                    add_note(9, 46, 84, st, step16)
                else:
                    add_note(9, 42, 74 if (s % 2 == 0) else 52, st, step16 - 10)
            if bar_idx in (3, 7):
                for k, tom in enumerate([48, 45, 43, 41]):
                    add_note(9, tom, 105, t0 + 3 * tpq + k * step16, step16)

        for step_pos, pitch, vel, dur_steps in melody_events:
            add_note(0, pitch, vel, pass_offset + step_pos * step16, dur_steps * step16 - 20)

    events.sort(key=lambda e: e[0])
    trk_data = bytearray()
    last_t = 0
    for t, msg in events:
        trk_data.extend(_vlq(t - last_t))
        trk_data.extend(msg)
        last_t = t
    trk_data.extend(_vlq(0) + b"\xFF\x2F\x00")

    header = b"MThd" + struct.pack(">IHHH", 6, 0, 1, tpq)
    track = b"MTrk" + struct.pack(">I", len(trk_data)) + bytes(trk_data)
    out_mid.write_bytes(header + track)


def render_midi_to_wav(mid_path: Path, wav_path: Path) -> None:
    sf2 = find_soundfont()
    if shutil.which("fluidsynth") and sf2:
        subprocess.run(
            ["fluidsynth", "-ni", "-R", "1", "-C", "1", "-g", "1.0", "-F", str(wav_path), "-r", "44100", sf2, str(mid_path)],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        # 8 bars * 4 beats * 0.491803 s/beat = 15.737696 s
        loop_frames = int(round(44100 * 8 * 4 * 0.491803))
        _normalize_wav(wav_path, 0.88, (loop_frames, loop_frames * 2))
        if shutil.which("ffmpeg"):
            ogg_path = wav_path.with_suffix(".ogg")
            subprocess.run(
                ["ffmpeg", "-y", "-i", str(wav_path), "-c:a", "vorbis", "-strict", "-2", "-b:a", "192k", str(ogg_path)],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            wav_path.unlink(missing_ok=True)
            Path(str(wav_path) + ".import").unlink(missing_ok=True)


# ---------------------------------------------------------------------------
# 3. Procedural DSP SFX (Python numpy -> .wav)
# ---------------------------------------------------------------------------
def _write_wav(path: Path, samples_float: np.ndarray, sr: int = 44100) -> None:
    pcm = np.clip(samples_float * 32767.0, -32767, 32767).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


def build_sfx_assets() -> None:
    sr = 44100
    # Laser: fast exponential pulse sweep
    t_las = np.linspace(0, 0.22, int(sr * 0.22), endpoint=False)
    freq_las = 920.0 * np.exp(-10.0 * t_las) + 120.0
    phase_las = np.cumsum(2.0 * math.pi * freq_las / sr)
    sig_las = np.where(np.sin(phase_las) > 0.2, 1.0, -1.0) * np.exp(-8.0 * t_las) * 0.55
    _write_wav(AUDIO_DIR / "sfx_laser.wav", sig_las, sr)

    # Explosion: layered sub-bass drop + filtered noise
    t_exp = np.linspace(0, 0.65, int(sr * 0.65), endpoint=False)
    rng = np.random.default_rng(7)
    noise = rng.uniform(-1.0, 1.0, len(t_exp))
    # Simple moving-average lowpass for chunky explosion rumble
    kernel = np.ones(12) / 12.0
    rumble = np.convolve(noise, kernel, mode="same")
    sub_freq = 140.0 * np.exp(-6.0 * t_exp) + 28.0
    sub_phase = np.cumsum(2.0 * math.pi * sub_freq / sr)
    sig_exp = (np.sin(sub_phase) * 0.6 + rumble * 0.8) * np.exp(-4.5 * t_exp) * 0.75
    _write_wav(AUDIO_DIR / "sfx_explosion.wav", sig_exp, sr)

    # Powerup: 4-note bright arpeggio
    notes = [523.25, 659.25, 783.99, 1046.50]
    seg_len = int(sr * 0.08)
    parts = []
    for f in notes:
        t_n = np.linspace(0, 0.08, seg_len, endpoint=False)
        tri = 2.0 * np.abs(2.0 * (f * t_n - np.floor(f * t_n + 0.5))) - 1.0
        parts.append(tri * np.exp(-6.0 * t_n) * 0.55)
    _write_wav(AUDIO_DIR / "sfx_powerup.wav", np.concatenate(parts), sr)

    # SoX Post-Processing (Stereo Reverb & Pitch/Punch Polish)
    if shutil.which("sox"):
        for sfx_name, fx in [("sfx_laser.wav", ["reverb", "20"]), ("sfx_explosion.wav", ["reverb", "45", "bass", "+4"])]:
            p = AUDIO_DIR / sfx_name
            tmp = AUDIO_DIR / f"_tmp_{sfx_name}"
            subprocess.run(["sox", str(p), str(tmp), *fx], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            tmp.replace(p)


# ---------------------------------------------------------------------------
# 4. SVG Vector Assets -> PNG via rsvg-convert
# ---------------------------------------------------------------------------
def build_vector_sprites() -> None:
    hud_svg = """<svg xmlns="http://www.w3.org/2000/svg" width="512" height="128" viewBox="0 0 512 128">
  <defs>
    <linearGradient id="neon" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#00f0ff"/>
      <stop offset="100%" stop-color="#ff2a85"/>
    </linearGradient>
  </defs>
  <polygon points="16,8 496,8 504,24 504,104 496,120 16,120 8,104 8,24"
           fill="#0a0e1a" fill-opacity="0.82" stroke="url(#neon)" stroke-width="3"/>
  <line x1="24" y1="20" x2="120" y2="20" stroke="#00f0ff" stroke-width="2" stroke-opacity="0.6"/>
  <line x1="392" y1="108" x2="488" y2="108" stroke="#ff2a85" stroke-width="2" stroke-opacity="0.6"/>
</svg>"""
    crosshair_svg = """<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64" viewBox="0 0 64 64">
  <circle cx="32" cy="32" r="20" fill="none" stroke="#00f0ff" stroke-width="2.5"/>
  <circle cx="32" cy="32" r="3" fill="#ff2a85"/>
  <line x1="32" y1="4" x2="32" y2="16" stroke="#00f0ff" stroke-width="2.5"/>
  <line x1="32" y1="48" x2="32" y2="60" stroke="#00f0ff" stroke-width="2.5"/>
  <line x1="4" y1="32" x2="16" y2="32" stroke="#00f0ff" stroke-width="2.5"/>
  <line x1="48" y1="32" x2="60" y2="32" stroke="#00f0ff" stroke-width="2.5"/>
</svg>"""
    (SPRITES_DIR / "hud_frame.svg").write_text(hud_svg)
    (SPRITES_DIR / "crosshair.svg").write_text(crosshair_svg)

    if shutil.which("rsvg-convert"):
        subprocess.run(["rsvg-convert", "-o", str(SPRITES_DIR / "hud_frame.png"), str(SPRITES_DIR / "hud_frame.svg")], check=True)
        subprocess.run(["rsvg-convert", "-o", str(SPRITES_DIR / "crosshair.png"), str(SPRITES_DIR / "crosshair.svg")], check=True)


# ---------------------------------------------------------------------------
# 5. Procedural Textures, Sobel Normal Map & C64 Palette Dithering (magick)
# ---------------------------------------------------------------------------
def _write_ppm(path: Path, rgb: np.ndarray) -> None:
    h, w, _ = rgb.shape
    header = f"P6\n{w} {h}\n255\n".encode("ascii")
    path.write_bytes(header + np.clip(rgb, 0, 255).astype(np.uint8).tobytes())


def build_textures() -> None:
    size = 256
    y, x = np.mgrid[0:size, 0:size]
    # Sci-fi hull panel heightmap
    panel_x = np.abs((x % 64) - 32) > 29
    panel_y = np.abs((y % 64) - 32) > 29
    seam = np.where(panel_x | panel_y, 0.25, 0.75)
    rivet = ((x % 32 == 8) & (y % 32 == 8)).astype(float) * 0.25
    wave_tex = 0.08 * np.sin(x * 0.12) * np.cos(y * 0.12)
    height = np.clip(seam + rivet + wave_tex, 0.0, 1.0)

    # Albedo RGB (metallic cyan-slate)
    albedo = np.zeros((size, size, 3), dtype=np.float32)
    albedo[..., 0] = (height * 70 + 25)
    albedo[..., 1] = (height * 135 + 45)
    albedo[..., 2] = (height * 175 + 65)

    # Sobel normal map
    dx = np.roll(height, -1, axis=1) - np.roll(height, 1, axis=1)
    dy = np.roll(height, -1, axis=0) - np.roll(height, 1, axis=0)
    strength = 4.0
    nx = -dx * strength
    ny = -dy * strength
    nz = np.ones_like(height)
    norm_len = np.sqrt(nx * nx + ny * ny + nz * nz)
    normal_rgb = np.stack([
        ((nx / norm_len) * 0.5 + 0.5) * 255.0,
        ((ny / norm_len) * 0.5 + 0.5) * 255.0,
        ((nz / norm_len) * 0.5 + 0.5) * 255.0,
    ], axis=-1)

    albedo_ppm = TEXTURES_DIR / "hull_albedo.ppm"
    normal_ppm = TEXTURES_DIR / "hull_normal.ppm"
    _write_ppm(albedo_ppm, albedo)
    _write_ppm(normal_ppm, normal_rgb)

    # C64 16-Color Pepto Palette
    c64_colors = np.array([
        [0, 0, 0], [255, 255, 255], [104, 55, 43], [112, 164, 178],
        [111, 61, 134], [88, 141, 67], [53, 40, 121], [184, 199, 111],
        [111, 79, 37], [67, 57, 0], [154, 103, 89], [68, 68, 68],
        [108, 108, 108], [154, 210, 132], [108, 94, 181], [149, 149, 149],
    ], dtype=np.uint8).reshape(1, 16, 3)
    pal_ppm = TEXTURES_DIR / "c64_palette.ppm"
    _write_ppm(pal_ppm, c64_colors)

    if shutil.which("magick"):
        subprocess.run(["magick", str(albedo_ppm), str(TEXTURES_DIR / "hull_albedo.png")], check=True)
        subprocess.run(["magick", str(normal_ppm), str(TEXTURES_DIR / "hull_normal.png")], check=True)
        subprocess.run([
            "magick", str(albedo_ppm), "-dither", "FloydSteinberg", "-remap", str(pal_ppm),
            str(TEXTURES_DIR / "hull_c64.png")
        ], check=True)
        for tmp in (albedo_ppm, normal_ppm, pal_ppm):
            tmp.unlink(missing_ok=True)


# ---------------------------------------------------------------------------
# 6. Binary glTF 2.0 (.glb) 3D Mesh Generator (Pure Python)
# ---------------------------------------------------------------------------
def _export_glb(out_path: Path, positions: np.ndarray, normals: np.ndarray, uvs: np.ndarray, indices: np.ndarray, color_rgba: list) -> None:
    pos_bytes = positions.astype(np.float32).tobytes()
    nrm_bytes = normals.astype(np.float32).tobytes()
    uv_bytes = uvs.astype(np.float32).tobytes()
    idx_bytes = indices.astype(np.uint16).tobytes()

    def pad4(b: bytes) -> bytes:
        rem = len(b) % 4
        return b + (b"\x00" * (4 - rem) if rem else b"")

    bin_blob = bytearray()
    off_pos = 0
    bin_blob.extend(pad4(pos_bytes))
    off_nrm = len(bin_blob)
    bin_blob.extend(pad4(nrm_bytes))
    off_uv = len(bin_blob)
    bin_blob.extend(pad4(uv_bytes))
    off_idx = len(bin_blob)
    bin_blob.extend(pad4(idx_bytes))

    pos_min = positions.min(axis=0).tolist()
    pos_max = positions.max(axis=0).tolist()

    gltf = {
        "asset": {"version": "2.0", "generator": "gd-godot-demoscene-pipeline"},
        "scene": 0,
        "scenes": [{"nodes": [0]}],
        "nodes": [{"mesh": 0}],
        "materials": [{
            "name": "ProceduralMat",
            "pbrMetallicRoughness": {
                "baseColorFactor": color_rgba,
                "metallicFactor": 0.65,
                "roughnessFactor": 0.25,
            }
        }],
        "meshes": [{
            "primitives": [{
                "attributes": {"POSITION": 0, "NORMAL": 1, "TEXCOORD_0": 2},
                "indices": 3,
                "material": 0,
            }]
        }],
        "buffers": [{"byteLength": len(bin_blob)}],
        "bufferViews": [
            {"buffer": 0, "byteOffset": off_pos, "byteLength": len(pos_bytes), "target": 34962},
            {"buffer": 0, "byteOffset": off_nrm, "byteLength": len(nrm_bytes), "target": 34962},
            {"buffer": 0, "byteOffset": off_uv, "byteLength": len(uv_bytes), "target": 34962},
            {"buffer": 0, "byteOffset": off_idx, "byteLength": len(idx_bytes), "target": 34963},
        ],
        "accessors": [
            {"bufferView": 0, "componentType": 5126, "count": len(positions), "type": "VEC3", "min": pos_min, "max": pos_max},
            {"bufferView": 1, "componentType": 5126, "count": len(normals), "type": "VEC3"},
            {"bufferView": 2, "componentType": 5126, "count": len(uvs), "type": "VEC2"},
            {"bufferView": 3, "componentType": 5123, "count": len(indices), "type": "SCALAR"},
        ],
    }

    json_bytes = json.dumps(gltf, separators=(",", ":")).encode("utf-8")
    while len(json_bytes) % 4 != 0:
        json_bytes += b" "

    total_len = 12 + 8 + len(json_bytes) + 8 + len(bin_blob)
    glb = bytearray()
    glb.extend(struct.pack("<III", 0x46546C67, 2, total_len))
    glb.extend(struct.pack("<II", len(json_bytes), 0x4E4F534A))
    glb.extend(json_bytes)
    glb.extend(struct.pack("<II", len(bin_blob), 0x004E4942))
    glb.extend(bin_blob)
    out_path.write_bytes(bytes(glb))


def _compute_flat_mesh(verts: list, tris: list):
    pos_list, nrm_list, uv_list, idx_list = [], [], [], []
    for i, (a, b, c) in enumerate(tris):
        va, vb, vc = np.array(verts[a]), np.array(verts[b]), np.array(verts[c])
        n = np.cross(vb - va, vc - va)
        norm = np.linalg.norm(n)
        n = n / norm if norm > 1e-6 else np.array([0.0, 1.0, 0.0])
        base = i * 3
        pos_list.extend([va, vb, vc])
        nrm_list.extend([n, n, n])
        uv_list.extend([[0.0, 0.0], [1.0, 0.0], [0.5, 1.0]])
        idx_list.extend([base, base + 1, base + 2])
    return np.array(pos_list), np.array(nrm_list), np.array(uv_list), np.array(idx_list)


def build_3d_models() -> None:
    blender_bin = shutil.which("blender") or ("/Applications/Blender.app/Contents/MacOS/Blender" if os.path.exists("/Applications/Blender.app/Contents/MacOS/Blender") else None)
    blender_script = Path(__file__).resolve().parent / "blender_gen_assets.py"
    if blender_bin and blender_script.exists():
        print("  -> Running Blender headless:", blender_bin)
        subprocess.run([blender_bin, "--background", "--python", str(blender_script)], check=True, stdout=subprocess.DEVNULL)
        return

    # Fallback: Pure-Python Binary glTF 2.0 Exporter
    # 1. Viper Starfighter (low-poly delta wing)
    ship_verts = [
        [0.0, 0.0, -1.6],   # 0: Nose
        [0.0, 0.35, 0.4],   # 1: Canopy top
        [-1.3, -0.1, 0.8],  # 2: Left wingtip
        [1.3, -0.1, 0.8],   # 3: Right wingtip
        [-0.35, 0.0, 0.9],  # 4: Left rear engine
        [0.35, 0.0, 0.9],   # 5: Right rear engine
        [0.0, -0.28, 0.5],  # 6: Belly keel
    ]
    ship_tris = [
        (0, 1, 2), (0, 3, 1), (1, 4, 2), (1, 3, 5), (1, 5, 4),
        (0, 2, 6), (0, 6, 3), (6, 2, 4), (6, 5, 3), (6, 4, 5),
    ]
    p, n, u, idx = _compute_flat_mesh(ship_verts, ship_tris)
    _export_glb(MODELS_DIR / "viper_ship.glb", p, n, u, idx, [0.2, 0.85, 1.0, 1.0])

    # 2. Faceted Icosahedron (Amiga Boing-Ball Centerpiece)
    phi = (1.0 + math.sqrt(5.0)) / 2.0
    raw_v = [
        [-1, phi, 0], [1, phi, 0], [-1, -phi, 0], [1, -phi, 0],
        [0, -1, phi], [0, 1, phi], [0, -1, -phi], [0, 1, -phi],
        [phi, 0, -1], [phi, 0, 1], [-phi, 0, -1], [-phi, 0, 1],
    ]
    ico_verts = [(np.array(v, dtype=float) / np.linalg.norm(v)).tolist() for v in raw_v]
    ico_tris = [
        (0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11),
        (1, 5, 9), (5, 11, 4), (11, 10, 2), (10, 7, 6), (7, 1, 8),
        (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9),
        (4, 9, 5), (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1),
    ]
    p2, n2, u2, idx2 = _compute_flat_mesh(ico_verts, ico_tris)
    _export_glb(MODELS_DIR / "boing_icosahedron.glb", p2, n2, u2, idx2, [1.0, 0.25, 0.45, 1.0])


def main() -> None:
    print("[1/6] Building Amiga ProTracker .mod & rendering via openmpt123...")
    mod_path = AUDIO_DIR / "demo_chiptune.mod"
    build_amiga_mod(mod_path)
    render_mod_to_wav(mod_path, AUDIO_DIR / "demo_chiptune.wav")

    print("[2/6] Building Standard MIDI & rendering via FluidSynth...")
    mid_path = AUDIO_DIR / "demo_modern.mid"
    build_modern_midi(mid_path)
    render_midi_to_wav(mid_path, AUDIO_DIR / "demo_modern.wav")

    print("[3/6] Synthesizing procedural DSP SFX...")
    build_sfx_assets()

    print("[4/6] Rasterizing SVG vectors via rsvg-convert...")
    build_vector_sprites()

    print("[5/6] Generating Sobel Normal Maps & C64-dithered textures via ImageMagick...")
    build_textures()

    print("[6/6] Exporting binary glTF 2.0 (.glb) 3D meshes...")
    build_3d_models()
    print("Done! All assets generated in:", ASSETS)


if __name__ == "__main__":
    main()
