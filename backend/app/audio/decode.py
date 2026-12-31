"""Decode compressed audio (mp3/flac/ogg/wav) to float32 PCM.

Uses ``miniaudio`` (bundled C decoders, ~1 MB wheel, no system deps). If it cannot decode the
data and an ``ffmpeg`` binary is on PATH, falls back to piping through ffmpeg.
"""

from __future__ import annotations

import shutil
import subprocess

import miniaudio
import numpy as np

from app.audio.features import MAX_SECONDS, SR


class DecodeError(Exception):
    pass


def decode_audio(
    data: bytes, sr: int = SR, max_seconds: float = MAX_SECONDS, channels: int = 2
) -> np.ndarray:
    """Decode ``data`` to float32 samples at ``sr`` Hz, shape ``(n, channels)``.

    Mono sources are duplicated to stereo by the decoder (the feature extractor detects that).
    """
    try:
        decoded = miniaudio.decode(
            data,
            output_format=miniaudio.SampleFormat.SIGNED16,
            nchannels=channels,
            sample_rate=sr,
        )
        pcm = np.frombuffer(decoded.samples, dtype=np.int16)
    except miniaudio.DecodeError as e:
        pcm = _decode_ffmpeg(data, sr, channels, e)
    pcm = pcm[: (pcm.size // channels) * channels].reshape(-1, channels)
    return pcm[: int(sr * max_seconds)].astype(np.float32) / 32768.0


def _decode_ffmpeg(data: bytes, sr: int, channels: int, cause: Exception) -> np.ndarray:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise DecodeError(f"could not decode audio: {cause}") from cause
    proc = subprocess.run(
        [
            ffmpeg,
            "-v",
            "error",
            "-i",
            "pipe:0",
            "-ac",
            str(channels),
            "-ar",
            str(sr),
            "-f",
            "s16le",
            "pipe:1",
        ],
        input=data,
        capture_output=True,
        timeout=60,
        check=False,
    )
    if proc.returncode != 0 or not proc.stdout:
        raise DecodeError(f"ffmpeg failed: {proc.stderr[:200]!r}") from cause
    return np.frombuffer(proc.stdout, dtype=np.int16)
