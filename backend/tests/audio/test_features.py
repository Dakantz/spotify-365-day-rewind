import numpy as np
import pytest

from app.audio.decode import decode_audio
from app.audio.features import FEATURE_KEYS, extract_features, mood_label
from tests.audio.signals import SR, click_track, normalize, sine_pad, white_noise


def _in_range(f: dict[str, float]) -> None:
    for k in FEATURE_KEYS:
        assert 0.0 <= f[k] <= 1.0, (k, f[k])


@pytest.mark.parametrize("bpm", [90, 120, 140])
def test_click_track_tempo(bpm: int) -> None:
    f = extract_features(click_track(bpm), SR)
    _in_range(f)
    assert f["tempo"] == pytest.approx(bpm, abs=2)


def test_click_track_more_danceable_than_noise() -> None:
    clicks = extract_features(click_track(120), SR)
    noise = extract_features(white_noise(), SR)
    assert clicks["danceability"] > noise["danceability"] + 0.2


def test_sine_pad_is_calm_and_acoustic() -> None:
    pad = extract_features(sine_pad(), SR)
    noise = extract_features(white_noise(), SR)
    _in_range(pad)
    assert pad["energy"] < noise["energy"] - 0.2
    assert pad["acousticness"] > noise["acousticness"]
    assert pad["instrumentalness"] > 0.5  # mono, stationary harmonic content


def test_louder_is_more_energetic() -> None:
    quiet = extract_features(normalize(click_track(120), rms=0.01), SR)
    loud = extract_features(normalize(click_track(120), rms=0.2), SR)
    assert loud["energy"] > quiet["energy"]


def test_stereo_centre_vs_wide() -> None:
    pad = sine_pad()
    centred = np.stack([pad, pad], axis=1)
    rng = np.random.default_rng(0)
    other = normalize(np.roll(pad, 997) * rng.uniform(0.5, 1.0))
    wide = np.stack([pad, -other], axis=1)
    assert (
        extract_features(wide, SR)["instrumentalness"]
        > extract_features(centred, SR)["instrumentalness"]
    )


def test_int16_and_channels_first_accepted() -> None:
    y = click_track(120)
    pcm = (np.stack([y, y]) * 32767).astype(np.int16)  # (2, n)
    f = extract_features(pcm, SR)
    assert f["tempo"] == pytest.approx(120, abs=2)


def test_rejects_short_and_silent() -> None:
    with pytest.raises(ValueError):
        extract_features(np.zeros(SR, dtype=np.float32), SR)
    with pytest.raises(ValueError):
        extract_features(np.zeros(10 * SR, dtype=np.float32), SR)


def test_debug_descriptors() -> None:
    f = extract_features(click_track(120), SR, debug=True)
    assert "_clarity" in f and "_loudness_db" in f


def test_decode_wav_roundtrip() -> None:
    import io
    import wave

    y = click_track(120, seconds=5)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(44100)
        w.writeframes((np.repeat(y, 2) * 32767).astype(np.int16).tobytes())
    out = decode_audio(buf.getvalue())
    assert out.shape[1] == 2
    assert abs(out.shape[0] - 5 * SR) < SR // 10


def test_mood_label() -> None:
    assert mood_label(0.8, 0.8) == "happy"
    assert mood_label(0.8, 0.2) == "intense"
    assert mood_label(0.2, 0.8) == "chill"
    assert mood_label(0.2, 0.2) == "melancholic"
    assert mood_label(None, 0.5) is None
