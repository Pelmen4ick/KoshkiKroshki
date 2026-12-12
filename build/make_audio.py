from pathlib import Path
import numpy as np
import wave
ROOT = Path(__file__).resolve().parents[1]
A = ROOT / "assets"
A.mkdir(exist_ok=True)
sr = 22050
sec = 9.6
n = int(sr * sec)
t = np.arange(n) / sr
sig = np.zeros(n, dtype=float)
chords = [[146.83,220.00,293.66],[123.47,185.00,246.94],[110.00,164.81,220.00],[130.81,196.00,261.63]]
for ci, ch in enumerate(chords):
    start = int(ci * sec / 4 * sr); end = int((ci + 1) * sec / 4 * sr)
    tt = np.arange(end - start) / sr
    env = np.minimum(1, tt / .7) * np.minimum(1, (sec / 4 - tt) / .8)
    bed = sum(np.sin(2 * np.pi * f * tt + i * .12) for i, f in enumerate(ch)) / len(ch)
    sig[start:end] += bed * np.maximum(0, env) * .055
notes = [587.33,440,493.88,392,440,587.33,659.25,493.88,440,392,329.63,392,440,493.88,587.33,440]
for i, f in enumerate(notes):
    start = int(i * (sec / len(notes)) * sr); count = min(n - start, int(.75 * sr)); tt = np.arange(count) / sr
    env = np.exp(-tt * 4.8) * (1 - np.exp(-tt * 65))
    tone = (np.sin(2 * np.pi * f * tt) + .28 * np.sin(2 * np.pi * f * 2.01 * tt) + .12 * np.sin(2 * np.pi * f * 3.98 * tt)) * env
    sig[start:start + count] += tone * .12
sig += .012 * np.sin(2 * np.pi * 73.42 * t) * (.45 + .2 * np.sin(2 * np.pi * t / sec))
fade = int(sr * .35)
sig[:fade] *= np.linspace(0, 1, fade); sig[-fade:] *= np.linspace(1, 0, fade)
sig = np.clip(sig, -.9, .9)
with wave.open(str(A / "music.wav"), "wb") as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes((sig * 32767).astype("<i2").tobytes())
n2 = int(sr * .18); tt = np.arange(n2) / sr
click = (np.sin(2 * np.pi * (380 - 900 * tt) * tt) + .35 * np.sin(2 * np.pi * 740 * tt)) * np.exp(-tt * 30) * .22
with wave.open(str(A / "click.wav"), "wb") as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes((np.clip(click, -.9, .9) * 32767).astype("<i2").tobytes())
