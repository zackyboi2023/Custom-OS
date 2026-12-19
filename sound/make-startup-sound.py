# Makes updates/files/usr/share/sounds/mydistro/startup.wav (run: python3 sound/make-startup-sound.py)
# Zack OS startup sound: a warm rising D major 9 chord (electric-piano style),
# a soft pad underneath and a little room echo. Made from scratch.
import numpy as np, wave
rate, seconds = 48000, 3.2
t = np.arange(int(rate * seconds)) / rate
rng = np.random.default_rng(7)

def note(freq, start, length=2.6, level=1.0):
    out = np.zeros_like(t)
    s = t - start
    on = s >= 0
    s = s[on]
    index = 1.6 * np.exp(-s * 5.5)                      # bright at first, then mellow
    tone = np.sin(2 * np.pi * freq * s + index * np.sin(2 * np.pi * freq * s))
    tone += 0.18 * np.sin(2 * np.pi * 2 * freq * s) * np.exp(-s * 4)
    envelope = (1 - np.exp(-s / 0.006)) * np.exp(-s / (length / 4.2))
    out[on] = tone * envelope * level
    return out

D4, A4, E5, Fs5, A5 = 293.66, 440.0, 659.26, 739.99, 880.0
dry = (note(D4, 0.00, level=0.9) + note(A4, 0.085, level=0.75) + note(Fs5, 0.17, level=0.6)
       + note(E5, 0.255, level=0.5) + note(A5, 0.34, 2.2, level=0.4))
# A soft pad that swells underneath
pad = (np.sin(2 * np.pi * 146.83 * t) + 0.6 * np.sin(2 * np.pi * 220.0 * t)) * \
      np.clip(t / 0.45, 0, 1) ** 2 * np.exp(-np.clip(t - 0.45, 0, None) / 0.9) * 0.22
dry = dry + pad
# A little room: decaying noise as the echo, slightly different left and right
def room(seed):
    r = np.random.default_rng(seed)
    n = int(rate * 1.6)
    ir = r.standard_normal(n) * np.exp(-np.arange(n) / rate / 0.38)
    ir[: int(rate * 0.012)] = 0
    return ir / np.sqrt((ir ** 2).sum())
left = dry + 0.35 * np.convolve(dry, room(1))[: len(t)]
right = dry + 0.35 * np.convolve(dry, room(2))[: len(t)]
fade = np.clip((seconds - t) / 0.5, 0, 1)
stereo = np.stack([left * fade, right * fade], axis=1)
stereo *= 0.5 / np.abs(stereo).max()                    # peak about -6 dB: pleasant, not loud
with wave.open("startup.wav", "wb") as f:
    f.setnchannels(2); f.setsampwidth(2); f.setframerate(rate)
    f.writeframes((stereo * 32767).astype("<i2").tobytes())
print("peak", np.abs(stereo).max(), "rms dB", 20 * np.log10(np.sqrt((stereo ** 2).mean())))
