"""Approximate Spotify-style audio features from a short PCM clip, numpy only.

Everything here is a pure function of ``(samples, sample_rate)`` so it can run in a thread or a
process pool. The descriptors are classic MIR heuristics (no ML model):

* **tempo** – autocorrelation of a log-mel spectral-flux onset envelope, scored as a comb over
  the first four beat multiples on a 0.5 BPM grid with a log-normal prior around 120 BPM.
* **energy** – loudness, low dynamic range (compression), brightness and spectral flatness.
* **danceability** – pulse clarity (normalised autocorrelation at the beat lag), beat
  strength in the low (kick) band and a preference for 90–135 BPM.
* **acousticness** – inverse of loudness/compression, sub-bass share, flatness and
  high-frequency share.
* **instrumentalness** – inverse of a crude "vocal-ness" score: syllable-rate (2–8 Hz) modulation
  and pitch movement of the harmonic part in the vocal band. The least reliable of the lot.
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


def _median_filter_axis(x: np.ndarray, size: int, axis: int) -> np.ndarray:
    pad = [(0, 0)] * x.ndim
    pad[axis] = (size // 2, size // 2)
    xp = np.pad(x, pad, mode="edge")
    return np.median(sliding_window_view(xp, size, axis=axis), axis=-1)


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
def extract_features(samples: np.ndarray, sr: int = SR) -> dict[str, float]:
    """Compute approximate audio features from mono PCM (float in -1..1 or int16).

    Returns ``energy, danceability, acousticness, instrumentalness, valence`` in 0..1 and
    ``tempo`` in BPM. Raises ``ValueError`` for clips shorter than ~3 s or that are silent.
    """
    y = np.asarray(samples)
    if y.ndim > 1:
        y = y.mean(axis=1 if y.shape[1] <= 8 else 0)
    if np.issubdtype(y.dtype, np.integer):
        y = y.astype(np.float32) / float(np.iinfo(y.dtype).max)
    y = y.astype(np.float32, copy=False)[: int(MAX_SECONDS * sr)]
    if y.size < 3 * sr:
        raise ValueError("clip too short for analysis")
    rms_total = float(np.sqrt(np.mean(y**2)))
    if rms_total < 1e-4:
        raise ValueError("clip is silent")

    fps = sr / HOP
    frames = _frames(y)
    mag = _stft_mag(frames)  # (T, F)
    power = mag**2
    freqs = np.fft.rfftfreq(N_FFT, 1.0 / sr)
    mel = power @ _mel_filterbank(sr, N_FFT, N_MELS).T  # (T, M)
    mel_db = 10.0 * np.log10(mel + 1e-10)
    mel_db = np.maximum(mel_db, mel_db.max() - 80.0)

    # Frame-level loudness and dynamics.
    frame_rms = np.sqrt(np.mean(frames**2, axis=1))
    frame_db = 20.0 * np.log10(frame_rms + 1e-8)
    active = frame_db > frame_db.max() - 50.0
    loudness_db = 20.0 * np.log10(rms_total)
    dyn_range = float(np.percentile(frame_db[active], 95) - np.percentile(frame_db[active], 10))

    # Spectral shape.
    spec_sum = power.sum(axis=1) + 1e-12
    centroid = float(np.median((power @ freqs) / spec_sum))
    log_mag = np.log(mag + 1e-10)
    flatness = float(np.median(np.exp(log_mag.mean(axis=1)) / (mag.mean(axis=1) + 1e-10)))
    total_power = float(power.sum()) + 1e-12
    sub_bass = float(power[:, freqs < 120].sum()) / total_power
    high = float(power[:, freqs > 5000].sum()) / total_power

    # Onset envelope + tempo.
    flux = np.maximum(0.0, np.diff(mel_db, axis=0)).mean(axis=1)
    k = max(1, int(fps * 0.5))
    flux = np.maximum(0.0, flux - np.convolve(flux, np.ones(k) / k, mode="same"))
    tempo, clarity = _estimate_tempo(flux, fps)

    # Low-band (kick) beat strength: periodicity of the bass envelope.
    low_bands = mel_db[:, :8]
    low_flux = np.maximum(0.0, np.diff(low_bands, axis=0)).mean(axis=1)
    low_flux = low_flux - low_flux.mean()
    if tempo > 0 and np.any(low_flux):
        lag = 60.0 * fps / tempo
        low_ac = _autocorr(low_flux)
        low_strength = _clip01(float(np.interp(lag, np.arange(low_ac.size), low_ac)))
    else:
        low_strength = 0.0

    # Harmonic/percussive split on the mel spectrogram (median filtering).
    h = _median_filter_axis(mel, 17, axis=0)
    p = _median_filter_axis(mel, 9, axis=1)
    harm = mel * (h**2 / (h**2 + p**2 + 1e-12))
    harmonic_ratio = float(harm.sum() / (mel.sum() + 1e-12))

    # Vocal-ness: syllable-rate modulation + pitch movement of the harmonic vocal band.
    mel_freqs = _mel_to_hz(np.linspace(_hz_to_mel(30.0), _hz_to_mel(sr / 2), N_MELS + 2))[1:-1]
    vband = (mel_freqs > 250) & (mel_freqs < 4000)
    venv = np.log(harm[:, vband].sum(axis=1) + 1e-10)
    venv = venv - venv.mean()
    mod = np.abs(np.fft.rfft(venv * np.hanning(venv.size)))
    mod_f = np.fft.rfftfreq(venv.size, 1.0 / fps)
    syll = mod[(mod_f >= 2) & (mod_f <= 8)].sum() / (mod[(mod_f >= 0.25) & (mod_f <= 16)].sum()
                                                       + 1e-10)
    hv = harm[:, vband]
    hv_centroid = (hv @ mel_freqs[vband]) / (hv.sum(axis=1) + 1e-10)
    pitch_move = float(np.median(np.abs(np.diff(np.log2(hv_centroid + 1.0)))))
    vocal = 0.55 * _ramp(float(syll), 0.30, 0.55) + 0.45 * _ramp(pitch_move, 0.01, 0.06)
    vocal *= _ramp(harmonic_ratio, 0.35, 0.6)

    # Mode (major/minor) from the average chroma.
    chroma = (power @ _chroma_map(sr, N_FFT).T).mean(axis=0)
    chroma = chroma / (chroma.max() + 1e-12)
    maj = max(np.corrcoef(np.roll(_MAJOR, i), chroma)[0, 1] for i in range(12))
    minr = max(np.corrcoef(np.roll(_MINOR, i), chroma)[0, 1] for i in range(12))
    majorness = _clip01(0.5 + 4.0 * float(np.nan_to_num(maj - minr)))

    # -- combine ---------------------------------------------------------------------------
    loud = _ramp(loudness_db, -28.0, -7.0)
    compressed = 1.0 - _ramp(dyn_range, 6.0, 30.0)
    bright = _ramp(centroid, 500.0, 3500.0)
    noisy = _ramp(flatness, 0.02, 0.4)
    onset_rate = _ramp(float(flux.mean()), 0.2, 2.0)

    energy = 0.35 * loud + 0.2 * compressed + 0.15 * bright + 0.15 * noisy + 0.15 * onset_rate

    folded = tempo / 2 if tempo > 160 else tempo
    tempo_pref = float(np.exp(-0.5 * ((folded - 115.0) / 25.0) ** 2)) if folded else 0.0
    danceability = (0.45 * _ramp(clarity, 0.05, 0.6) + 0.25 * _ramp(low_strength, 0.05, 0.5)
                    + 0.2 * tempo_pref + 0.1 * (1 - noisy))

    acousticness = 1.0 - (0.3 * loud + 0.25 * compressed + 0.2 * _ramp(sub_bass, 0.03, 0.25)
                          + 0.15 * noisy + 0.1 * _ramp(high, 0.01, 0.12))

    instrumentalness = 1.0 - vocal

    valence = (0.4 * majorness + 0.2 * _ramp(folded, 70.0, 140.0) + 0.15 * bright
               + 0.25 * danceability)

    return {
        "energy": round(_clip01(energy), 3),
        "danceability": round(_clip01(danceability), 3),
        "acousticness": round(_clip01(acousticness), 3),
        "instrumentalness": round(_clip01(instrumentalness), 3),
        "valence": round(_clip01(valence), 3),
        "tempo": round(tempo, 1),
    }


def mood_label(energy: float | None, valence: float | None) -> str | None:
    """Map (energy, valence) to a simple 2x2 mood quadrant for the frontend."""
    if energy is None or valence is None:
        return None
    if energy >= 0.5:
        return "happy" if valence >= 0.5 else "intense"
    return "chill" if valence >= 0.5 else "melancholic"
