"""Approximate Spotify-style audio features from a short PCM clip, numpy only.

Everything here is a pure function of ``(samples, sample_rate)`` so it can run in a thread or a
process pool. The descriptors are classic MIR heuristics (no ML model):

* **tempo** – autocorrelation of a log-mel spectral-flux onset envelope, scored as a comb over
  the first four beat multiples on a 0.5 BPM grid with a log-normal prior around 120 BPM.
* **energy** – loudness, spectral flatness (noisiness/distortion), non-stationarity and
  onset density.
* **danceability** – pulse clarity (normalised autocorrelation at the beat lag), onset
  density, kick-band periodicity and a preference for 90–140 BPM.
* **acousticness** – inverse of loudness, flatness, non-stationarity and sub-bass share.
* **instrumentalness** – stereo side energy in the vocal band (lead vocals are mixed centre)
  plus harmonic stationarity. A crude proxy; the least reliable of the lot.
* **valence** – major/minor mode (Krumhansl key profiles on a chroma vector), tempo, brightness
  and energy. Rough at best.

All features are clipped to 0..1 except ``tempo`` (BPM). See ``docs/audio-features.md``.
"""

from __future__ import annotations

from functools import lru_cache

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view

SR = 22050  # analysis sample rate; callers should decode/resample to this
N_FFT = 2048
HOP = 512
N_MELS = 64
MAX_SECONDS = 30.0

FEATURE_KEYS = ("energy", "danceability", "acousticness", "instrumentalness", "valence")

# Krumhansl-Kessler key profiles (C major / C minor).
_MAJOR = np.array([6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88])
_MINOR = np.array([6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17])


# -- small DSP helpers -----------------------------------------------------------------------
def _clip01(x: float) -> float:
    return float(min(1.0, max(0.0, x)))


def _ramp(x: float, lo: float, hi: float) -> float:
    """Linear map ``lo..hi`` -> ``0..1`` (clipped)."""
    return _clip01((x - lo) / (hi - lo))


def _hz_to_mel(f: np.ndarray | float) -> np.ndarray:
    return 2595.0 * np.log10(1.0 + np.asarray(f) / 700.0)


def _mel_to_hz(m: np.ndarray) -> np.ndarray:
    return 700.0 * (10.0 ** (m / 2595.0) - 1.0)


@lru_cache(maxsize=4)
def _mel_filterbank(sr: int, n_fft: int, n_mels: int) -> np.ndarray:
    freqs = np.fft.rfftfreq(n_fft, 1.0 / sr)
    edges = _mel_to_hz(np.linspace(_hz_to_mel(30.0), _hz_to_mel(sr / 2), n_mels + 2))
    fb = np.zeros((n_mels, freqs.size), dtype=np.float32)
    for i in range(n_mels):
        lo, mid, hi = edges[i], edges[i + 1], edges[i + 2]
        up = (freqs - lo) / (mid - lo)
        down = (hi - freqs) / (hi - mid)
        fb[i] = np.maximum(0.0, np.minimum(up, down))
    return fb


@lru_cache(maxsize=4)
def _chroma_map(sr: int, n_fft: int) -> np.ndarray:
    freqs = np.fft.rfftfreq(n_fft, 1.0 / sr)
    m = np.zeros((12, freqs.size), dtype=np.float32)
    ok = (freqs >= 55.0) & (freqs <= 2000.0)
    pc = np.round(12 * np.log2(freqs[ok] / 440.0) + 9).astype(int) % 12  # 0 = C
    m[pc, np.nonzero(ok)[0]] = 1.0
    return m


def _frames(y: np.ndarray) -> np.ndarray:
    """Overlapping analysis frames (a view), shape (frames, N_FFT)."""
    if y.size < N_FFT:
        y = np.pad(y, (0, N_FFT - y.size))
    return sliding_window_view(y, N_FFT)[::HOP]


def _stft_mag(frames: np.ndarray) -> np.ndarray:
    """Magnitude spectrogram, shape (frames, bins)."""
    window = np.hanning(N_FFT).astype(np.float32)
    return np.abs(np.fft.rfft(frames * window, axis=1)).astype(np.float32)


def _row_corr(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """Pearson correlation of matching rows of two 2-D arrays."""
    a = a - a.mean(axis=1, keepdims=True)
    b = b - b.mean(axis=1, keepdims=True)
    return (a * b).sum(axis=1) / np.sqrt((a * a).sum(axis=1) * (b * b).sum(axis=1) + 1e-12)


def _fine_structure(log_mag: np.ndarray, width: int = 9) -> np.ndarray:
    """Remove the spectral envelope (moving average over frequency) -> harmonic peaks."""
    kernel = np.ones(width) / width
    env = np.apply_along_axis(lambda r: np.convolve(r, kernel, mode="same"), 1, log_mag)
    return log_mag - env


def _autocorr(x: np.ndarray) -> np.ndarray:
    n = x.size
    f = np.fft.rfft(x, 2 * n)
    ac = np.fft.irfft(f * np.conj(f))[:n]
    return ac / ac[0] if ac[0] > 0 else ac


def _estimate_tempo(onset: np.ndarray, fps: float) -> tuple[float, float]:
    """Return (bpm, pulse_clarity). Pulse clarity is the normalised autocorrelation (0..1)."""
    env = onset - onset.mean()
    if not np.any(env):
        return 0.0, 0.0
    ac = _autocorr(env)
    lags = np.arange(ac.size)
    bpms = np.arange(50.0, 220.0, 0.5)
    base_lag = 60.0 * fps / bpms
    score = np.zeros_like(bpms)
    for k in (1, 2, 3, 4):
        lag = base_lag * k
        valid = lag < ac.size - 1
        score[valid] += np.interp(lag[valid], lags, ac) / k
    prior = np.exp(-0.5 * (np.log2(bpms / 120.0) / 0.9) ** 2)
    best = int(np.argmax(np.maximum(score, 0) * prior))
    bpm = float(bpms[best])
    clarity = float(np.interp(base_lag[best], lags, ac))
    return bpm, _clip01(clarity)


# -- public API --------------------------------------------------------------------------------
def extract_features(samples: np.ndarray, sr: int = SR, *, debug: bool = False) -> dict[str, float]:
    """Compute approximate audio features from PCM (float in -1..1 or int16).

    ``samples`` is mono ``(n,)`` or stereo ``(n, 2)``; stereo enables the centre-panning cue
    used for instrumentalness. Returns ``energy, danceability, acousticness,
    instrumentalness, valence`` in 0..1 and ``tempo`` in BPM. With ``debug=True`` the raw
    descriptors are included too (``_``-prefixed). Raises ``ValueError`` for clips shorter
    than 3 s or silent clips.
    """
    x = np.asarray(samples)
    if np.issubdtype(x.dtype, np.integer):
        x = x.astype(np.float32) / float(np.iinfo(x.dtype).max)
    x = x.astype(np.float32, copy=False)
    side: np.ndarray | None = None
    if x.ndim == 2:
        if x.shape[0] <= 8 < x.shape[1]:
            x = x.T  # (channels, n) -> (n, channels)
        if x.shape[1] >= 2:
            side = (x[:, 0] - x[:, 1]) * 0.5
        y = x[:, :2].mean(axis=1)
    else:
        y = x
    n = int(MAX_SECONDS * sr)
    y = y[:n]
    if y.size < 3 * sr:
        raise ValueError("clip too short for analysis")
    rms_total = float(np.sqrt(np.mean(y**2)))
    if rms_total < 1e-4:
        raise ValueError("clip is silent")

    fps = sr / HOP
    freqs = np.fft.rfftfreq(N_FFT, 1.0 / sr)
    frames = _frames(y)
    mag = _stft_mag(frames)  # (T, F)
    power = mag**2
    mel = power @ _mel_filterbank(sr, N_FFT, N_MELS).T  # (T, M)
    mel_db = 10.0 * np.log10(mel + 1e-10)
    mel_db = np.maximum(mel_db, mel_db.max() - 80.0)

    # Loudness.
    loudness_db = 20.0 * np.log10(rms_total)

    # Spectral shape.
    centroid = float(np.median((power @ freqs) / (power.sum(axis=1) + 1e-12)))
    log_mag = np.log(mag + 1e-10)
    flatness = float(np.median(np.exp(log_mag.mean(axis=1)) / (mag.mean(axis=1) + 1e-10)))
    sub_bass = float(power[:, freqs < 120].sum() / (power.sum() + 1e-12))

    # Harmonic stationarity: how similar the fine spectral structure (500 Hz - 3 kHz) is
    # ~90 ms apart. Sustained piano/pads/ambient -> high; dense, distorted mixes -> low.
    fine = _fine_structure(log_mag[:, (freqs > 500) & (freqs < 3000)])
    stationarity = float(np.median(_row_corr(fine[:-4], fine[4:])))

    # Onset envelope (log-mel spectral flux, locally high-passed) + tempo.
    flux = np.maximum(0.0, np.diff(mel_db, axis=0)).mean(axis=1)
    k = max(1, int(fps * 0.5))
    flux = np.maximum(0.0, flux - np.convolve(flux, np.ones(k) / k, mode="same"))
    onset_mean = float(flux.mean())
    tempo, clarity = _estimate_tempo(flux, fps)

    # Low-band (kick/bass) periodicity at the beat lag.
    low_flux = np.maximum(0.0, np.diff(mel_db[:, :8], axis=0)).mean(axis=1)
    low_flux = low_flux - low_flux.mean()
    low_strength = 0.0
    if tempo > 0 and np.any(low_flux):
        low_ac = _autocorr(low_flux)
        lag = 60.0 * fps / tempo
        low_strength = _clip01(float(np.interp(lag, np.arange(low_ac.size), low_ac)))

    # Centre-panning cue: lead vocals are almost always mixed dead centre, so a mid band
    # (300 Hz - 3 kHz) with little side energy hints at vocals. None for mono input.
    side_ratio: float | None = None
    if side is not None:
        side = side[:n]
        band = (freqs > 300) & (freqs < 3000)
        s_pow = (_stft_mag(_frames(side))[:, band] ** 2).sum()
        m_pow = power[:, band].sum() + 1e-12
        side_ratio = float(s_pow / m_pow) if s_pow > 1e-6 * m_pow else None  # dual-mono

    # Mode (major/minor) from the average chroma.
    chroma = (power @ _chroma_map(sr, N_FFT).T).mean(axis=0)
    chroma = chroma / (chroma.max() + 1e-12)
    maj = max(np.corrcoef(np.roll(_MAJOR, i), chroma)[0, 1] for i in range(12))
    minr = max(np.corrcoef(np.roll(_MINOR, i), chroma)[0, 1] for i in range(12))
    majorness = _clip01(0.5 + 4.0 * float(np.nan_to_num(maj - minr)))

    # -- combine (weights hand-tuned on a small set of real previews) ----------------------
    loud = _ramp(loudness_db, -30.0, -8.0)
    noisy = _ramp(flatness, 0.05, 0.55)
    busy = 1.0 - _ramp(stationarity, 0.05, 0.7)
    percussive = _ramp(onset_mean, 0.15, 0.8)
    pulse = _ramp(clarity, 0.05, 0.6)
    folded = tempo / 2 if tempo > 160 else tempo
    tempo_pref = float(np.exp(-0.5 * ((folded - 115.0) / 25.0) ** 2)) if folded else 0.0

    energy = 0.35 * loud + 0.3 * noisy + 0.2 * busy + 0.15 * percussive

    danceability = (
        0.35 * pulse
        + 0.3 * percussive
        + 0.1 * _ramp(low_strength, 0.05, 0.5)
        + 0.15 * tempo_pref
        + 0.1 * (1.0 - noisy)
    )
    danceability *= 0.5 + 0.5 * busy  # sustained, smooth textures rarely make people dance

    acousticness = _ramp(
        1.0 - (0.35 * loud + 0.35 * noisy + 0.2 * busy + 0.1 * _ramp(sub_bass, 0.03, 0.3)),
        0.15,
        0.95,
    )

    stationary = _ramp(stationarity, 0.1, 0.6)
    if side_ratio is None:
        instrumentalness = 0.3 + 0.6 * stationary
    else:
        instrumentalness = 0.6 * _ramp(side_ratio, 0.1, 0.9) + 0.4 * stationary

    valence = (
        0.3 * majorness
        + 0.3 * _clip01(danceability)
        + 0.2 * _clip01(energy)
        + 0.2 * _ramp(folded, 70.0, 140.0)
    )

    out = {
        "energy": round(_clip01(energy), 3),
        "danceability": round(_clip01(danceability), 3),
        "acousticness": round(_clip01(acousticness), 3),
        "instrumentalness": round(_clip01(instrumentalness), 3),
        "valence": round(_clip01(valence), 3),
        "tempo": round(tempo, 1),
    }
    if debug:
        raw = {
            "loudness_db": loudness_db,
            "centroid": centroid,
            "flatness": flatness,
            "sub_bass": sub_bass,
            "stationarity": stationarity,
            "onset_mean": onset_mean,
            "clarity": clarity,
            "low_strength": low_strength,
            "side_ratio": -1.0 if side_ratio is None else side_ratio,
            "majorness": majorness,
        }
        out.update({f"_{k}": round(float(v), 4) for k, v in raw.items()})
    return out


def mood_label(energy: float | None, valence: float | None) -> str | None:
    """Map (energy, valence) to a simple 2x2 mood quadrant for the frontend."""
    if energy is None or valence is None:
        return None
    if energy >= 0.5:
        return "happy" if valence >= 0.5 else "intense"
    return "chill" if valence >= 0.5 else "melancholic"
