# Audio features without Spotify's `/audio-features`

Spotify no longer serves `/audio-features` (energy, danceability, acousticness,
instrumentalness, valence, tempo) to most apps, and `preview_url` on track objects is `null` for
many of them too. The "chill" / "upbeat" playlists and the planned "mood" stat need those
numbers, so this draft works them out itself from a 30 s preview clip, in a background job,
on the CPU only.

Code: `backend/app/audio/` (`preview.py`, `decode.py`, `features.py`, `store.py`, `tasks.py`),
table `audio_features` (`app/models/audio.py`, migration `0002`), tests in `backend/tests/audio/`.

## Pipeline

```
song ─▶ Spotify track (any user's token; ISRC + preview_url)        ~150 ms, optional
     ─▶ preview URL: spotify preview_url → Deezer /track/isrc:{ISRC} → Deezer /search
     ─▶ download mp3 into memory (~480 KB, 128 kbit/s, 30 s)          ~30 ms (up to 500 ms)
     ─▶ decode with miniaudio → 22.05 kHz stereo int16                ~50 ms
     ─▶ numpy feature extraction                                      ~90–180 ms
     ─▶ upsert audio_features (status ok | no_preview | error)
```

* **Preview sources.** Spotify `preview_url` when present. Otherwise Deezer's public API (no
  key, roughly 50 requests per 5 s per IP): `GET https://api.deezer.com/track/isrc:{ISRC}`
  matches the exact recording, using `external_ids.isrc` from the Spotify track. If there is no
  ISRC match, or Spotify can't be reached, it falls back to `GET /search?q=artist:"…" track:"…"`
  with the title cleaned up (no ` - Remastered 2011` or `(feat. …)`), then a plain
  `artist title` query. Results are ranked on normalised title, artist and duration, and the
  job refuses to analyse a hit where neither title nor artist matches. Deezer reports errors
  as HTTP 200 with an `{"error": …}` body, and the code handles that. Preview URLs are signed
  and expire, so they are downloaded straight away and never stored.
* **Decoding.** `miniaudio` is a 1.7 MB abi3 wheel with dr_mp3/dr_flac/stb_vorbis built in and
  no system dependencies. It decodes and resamples to 22.05 kHz in about 50 ms per clip. Piping
  through `ffmpeg` takes about 170 ms because of process start-up, and the image would need
  ffmpeg installed. ffmpeg is kept only as a fallback when it is on PATH and miniaudio fails.
* **CPU off the event loop.** `analyze_bytes` (decode + extract) is a pure sync function. By
  default the task runs it with `asyncio.to_thread`. numpy's FFT and BLAS calls release the
  GIL for most of the work. If the worker puts a `ProcessPoolExecutor` in
  `ctx["audio_executor"]`, it runs there instead. Peak memory is about 95 MB per clip being
  analysed (mostly STFT buffers). DB sessions are short and never stay open across network
  calls.

## Feature extraction (numpy only)

STFT with n_fft 2048 and hop 512 at 22.05 kHz (about 1300 frames for 30 s), a 64-band mel
filterbank, and the following descriptors:

| Descriptor | How |
|---|---|
| tempo | log-mel spectral flux → local high-pass → autocorrelation. Score a comb over beat multiples 1–4 on a 0.5 BPM grid (50–220 BPM), with a log-normal prior centred on 120 BPM. |
| pulse clarity | normalised autocorrelation at the chosen beat lag |
| loudness | RMS of the whole clip in dBFS |
| flatness | median spectral flatness (noise, distortion, dense mixes) |
| stationarity | correlation of the fine spectral structure (envelope removed, 0.5–3 kHz) between frames 90 ms apart. Sustained piano, pads and ambient score high; distorted or busy mixes score low. |
| side ratio | stereo side/mid energy in 300 Hz–3 kHz. Lead vocals are mixed dead centre. |
| majorness | Krumhansl–Kessler major vs minor profile correlation on a chroma vector |
| onset density, kick periodicity, sub-bass share | spectral flux mean, low-band autocorrelation, energy below 120 Hz |

These are then combined into hand-weighted 0..1 scores (see `features.py`):
`energy` = loudness + flatness + non-stationarity + onset density. `danceability` = pulse
clarity + onset density + kick periodicity + a preference for 90–140 BPM, damped for smooth,
sustained textures. `acousticness` = the inverse of the energy-type cues plus sub-bass.
`instrumentalness` = side ratio + stationarity. `valence` = majorness + danceability +
energy + tempo.

### Measured on real Deezer previews (4-core container, one clip at a time)

The network to `api.deezer.com` and `cdnt-preview.dzcdn.net` worked, so these are real 30 s
previews:

| Track | energy | dance | acoustic | instr. | valence | tempo (known) |
|---|---|---|---|---|---|---|
| Ludovico Einaudi – Nuvole Bianche | .06 | .23 | .93 | 1.0 | .45 | 123.5 |
| Aphex Twin – Avril 14th | .11 | .26 | .97 | 1.0 | .36 | 158 (≈79) |
| Brian Eno – An Ending (Ascent) | .16 | .13 | .84 | .93 | .37 | – (ambient) |
| Bon Iver – Holocene | .18 | .30 | .85 | .60 | .28 | 99.5 |
| Queen – Another One Bites the Dust | .77 | .83 | .13 | .08 | .82 | 110 (110) ✓ |
| Kendrick Lamar – HUMBLE. | .85 | .77 | .03 | .00 | .89 | 150 (150) ✓ |
| Dua Lipa – Levitating | .86 | .64 | .00 | .05 | .76 | 103.5 (103) ✓ |
| Daft Punk – One More Time | .74 | .57 | .03 | .17 | .66 | 123 (123) ✓ |
| Metallica – Master of Puppets | .80 | .56 | .00 | .09 | .48 | 103.5 (≈212/106) |
| Slayer – Raining Blood | .81 | .58 | .00 | .46 | .50 | 86 |

Timings per clip: Deezer resolve 140–470 ms, download 25–500 ms, decode about 50 ms, features
90–180 ms. 12 songs (2 with no preview) finished end to end in **2.3 s** with concurrency 3.
That works out to roughly 1,500 songs per hour per worker, limited by network and Deezer's
rate limit rather than CPU.

For comparison I ran **librosa 0.11** on the same clips (beat_track, rms, centroid, flatness,
HPSS, chroma). It took **about 1.6 s per clip** warm, mostly HPSS, plus **16 s** of numba JIT
on the first call, and pulls in **about 400 MB** of site-packages (llvmlite 172 MB, scipy
110 MB, scikit-learn 34 MB). Its tempo estimates were the same as ours to within ±2 BPM on
every clip. numpy + miniaudio add about 60 MB, and the backend already ships numpy anyway.
**Essentia** (and its TensorFlow models) would give real ML-based danceability, mood and voice
detection, but the wheel alone is over 100 MB, and the models are larger still and licensed
CC BY-NC-SA, which is not suitable here.

## How it runs in the worker

All analysis runs in the arq worker (`app/jobs/worker.py`):

| Trigger | Job | Notes |
|---|---|---|
| A sync or history import creates new songs | `analyze_song(songid)` per song | job id `analyze:{songid}` so a song is never queued twice |
| An Upbeat/Chill playlist preview, creation or refresh meets candidates without features | `analyze_song` for those songs | the next refresh can then rank them |
| Cron at :07 and :37 | `analyze_pending` | backlog of songs without a row, plus `error` rows after 7 days and `no_preview` rows after 30 days; most-played first |
| Manually | `analyze_pending(limit)` | e.g. `await redis.enqueue_job("analyze_pending", 1000)` |

Decoding and feature extraction run in a `ProcessPoolExecutor` created at worker startup, so
the event loop and the other jobs keep running. Settings (env vars):

- `AUDIO_ANALYSIS_ENABLED` (default `true`): `false` stops queuing new work and the cron. The jobs stay
  registered so anything already queued drains cleanly.
- `AUDIO_ANALYSIS_BATCH` (default `200`): songs per backlog run.
- `AUDIO_ANALYSIS_PROCESSES` (default `2`): CPU processes for decoding and feature extraction.

## Accuracy caveats

* There is no ground truth here. Spotify's endpoint is gone, so the values could not be checked
  against Spotify's own numbers. The weights were hand-tuned on the 10 clips above, so treat
  this as a *relative* ranking (chill vs. upbeat), not as Spotify-equivalent numbers.
* **Tempo** is good on clear pulses. The algorithm uses the same idea as librosa, and the known
  tempos above match within 1 BPM. Fast metal and rubato piano come out at half or double
  tempo, which is the usual octave ambiguity.
* **Energy, acousticness, danceability** separate the obvious cases well: piano and ambient
  vs. pop, rap and metal. Metal danceability is still too high (Spotify ≈ .3–.5).
* **Instrumentalness** is a proxy. It assumes centre-panned vocals, so wide-stereo metal with
  vocals scores .46, and it falls back to stationarity only for mono or dual-mono files. Real
  voice detection needs an ML model.
* **Valence** is the weakest. Major/minor detection on 30 s of a full mix is noisy, so the score
  leans on danceability and energy. That makes "mood" usable as energy × valence quadrants
  (`mood_label()`: happy / intense / chill / melancholic) but not much more.
* The preview is one 30 s excerpt, usually the chorus or hook, not the whole track.
* Deezer search can pick a different recording such as a live or remastered version. The ISRC
  lookup avoids this whenever a Spotify token works.

## Legal / privacy note

Preview clips are fetched on demand, held only in memory for the 0.1–0.2 s analysis, and then
discarded. No audio and no preview URL is ever written to disk or the database. Only the
derived numbers and the name of the source are stored. This is the same use the preview
endpoints exist for (sampling), but Deezer's API terms should be reviewed before running this
at scale in production. Spotify's developer terms prohibit using Spotify content to train ML
models. This uses no ML at all, only DSP statistics.

## Recommendation

Ship the numpy + miniaudio draft. It is small, fast, has no system dependencies, and is good
enough to rank songs for the chill and upbeat playlists and to give a coarse mood stat. Things
to do before relying on it more:

1. Wire the arq tasks into the worker (see `app/audio/tasks.py` docstring): run
   `analyze_pending` on a cron, e.g. every 30 min with `limit=200`, and/or enqueue
   `analyze_song` when new songs are inserted.
2. Playlist filtering: call `features_for_songs(session, songids)`. Songs without a row count as
   *unknown* and should be left out of feature-based filters, not treated as zeros.
3. If better instrumentalness or valence is ever needed, try a small ONNX model (e.g. a
   YAMNet-style voice-activity classifier, about 15 MB, CPU only, about 50 ms per clip) instead
   of librosa or Essentia.
