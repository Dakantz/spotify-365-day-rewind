"""arq function names, shared by the API (enqueue) and the worker (register)."""

INIT_USER = "init_user"  # (userid) full import of recently played after login
SYNC_USER = "sync_user"  # (userid) incremental recently-played sync
EXPORT_USER = "export_user"  # (userid) zip export mailed to the user
DELETE_USER = "delete_user"  # (userid) delete plays/playlists/user, goodbye mail
REFRESH_PLAYLIST = "refresh_playlist"  # (playlistid)
ANALYZE_SONG = "analyze_song"  # (songid) audio features from preview (app/audio)
ANALYZE_PENDING = "analyze_pending"  # (limit=None) backlog run over songs without features
IMPORT_HISTORY = "import_history"  # (import_id) privacy-export upload -> plays (app/imports)
