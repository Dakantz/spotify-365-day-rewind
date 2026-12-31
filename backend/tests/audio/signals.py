"""Synthetic test signals (22.05 kHz float32)."""

import numpy as np

SR = 22050
RNG = np.random.default_rng(1234)


def normalize(y: np.ndarray, rms: float = 0.1) -> np.ndarray:
    return (y * (rms / np.sqrt(np.mean(y**2)))).astype(np.float32)


def click_track(bpm: float, seconds: float = 20.0) -> np.ndarray:
    """Kick-like decaying 60 Hz thumps + noise ticks on every beat."""
    n = int(SR * seconds)
    y = np.zeros(n, dtype=np.float32)
    t = np.arange(int(0.15 * SR)) / SR
    hit = np.sin(2 * np.pi * 60 * t) * np.exp(-t * 30) + 0.3 * RNG.standard_normal(t.size) * np.exp(
        -t * 200
    )
    period = 60.0 / bpm
    for start in np.arange(0, seconds - 0.2, period):
        i = int(start * SR)
        y[i : i + hit.size] += hit
    return normalize(y)


def white_noise(seconds: float = 20.0) -> np.ndarray:
    return normalize(RNG.standard_normal(int(SR * seconds)))


def sine_pad(seconds: float = 20.0) -> np.ndarray:
    """Sustained A-major triad (A3, C#4, E4) with a slow swell."""
    t = np.arange(int(SR * seconds)) / SR
    y = sum(np.sin(2 * np.pi * f * t) for f in (220.0, 277.18, 329.63))
    return normalize(y * (0.8 + 0.2 * np.sin(2 * np.pi * 0.1 * t)))
