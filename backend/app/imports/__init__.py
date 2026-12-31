"""Import of a user's full listening history from Spotify's privacy data export.

* :mod:`app.imports.parse` – zip/JSON → compact play records (pure, runs in a thread)
* :mod:`app.imports.store` – transient import state + payload in Redis (API ↔ worker)
* :mod:`app.imports.service` – resolves tracks via Spotify and inserts plays (worker)

See ``docs/full-history.md`` for the background and the semantics.
"""
