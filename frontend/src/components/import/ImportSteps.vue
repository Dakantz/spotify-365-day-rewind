<script setup lang="ts">
/** How to get the data export out of Spotify. */
const PRIVACY_URL = 'https://www.spotify.com/account/privacy/'
</script>

<template>
  <ol class="steps" data-testid="import-steps">
    <li class="steps__item">
      <span class="steps__n" aria-hidden="true">1</span>
      <div>
        <h3>Open Spotify's privacy page</h3>
        <p>
          On spotify.com go to <strong>Account → Privacy settings</strong>, or open
          <a :href="PRIVACY_URL" target="_blank" rel="noopener noreferrer"
            >spotify.com/account/privacy</a
          >.
        </p>
      </div>
    </li>
    <li class="steps__item">
      <span class="steps__n" aria-hidden="true">2</span>
      <div>
        <h3>Request “Extended streaming history”</h3>
        <p>
          Under <strong>Download your data</strong>, tick <em>Extended streaming history</em> — it
          covers every year of your account. The quicker <em>Account data</em> works too, but only
          has about the last year and is matched by track name.
        </p>
      </div>
    </li>
    <li class="steps__item">
      <span class="steps__n" aria-hidden="true">3</span>
      <div>
        <h3>Confirm and wait for the e-mail</h3>
        <p>
          Confirm the request in the e-mail Spotify sends. The extended history can take up to about
          30 days (often less); account data usually arrives within a few days.
        </p>
      </div>
    </li>
    <li class="steps__item">
      <span class="steps__n" aria-hidden="true">4</span>
      <div>
        <h3>Drop the zip here</h3>
        <p>
          Download <code>my_spotify_data.zip</code> and upload it as it is — or the
          <code>Streaming_History_Audio_*.json</code> files inside. Plays you already have are
          skipped, so importing twice is safe.
        </p>
      </div>
    </li>
  </ol>
</template>

<style scoped>
.steps {
  display: grid;
  gap: var(--gap);
  grid-template-columns: repeat(auto-fit, minmax(min(100%, 420px), 1fr));
}
.steps__item {
  display: grid;
  grid-template-columns: auto minmax(0, 1fr);
  gap: 16px;
  align-items: start;
  padding: 22px;
  border-radius: var(--radius-lg);
  background: var(--surface);
}
.steps__item h3 {
  font-size: 1.125rem;
  margin-bottom: 6px;
}
.steps__item p {
  color: var(--text-2);
}
.steps__item strong,
.steps__item em {
  color: var(--text);
}
.steps__item a {
  color: var(--accent-text);
  font-weight: 700;
}
.steps__item code {
  font-size: 0.875em;
  padding: 1px 6px;
  border-radius: 6px;
  background: var(--surface-2);
  overflow-wrap: anywhere;
}
.steps__n {
  display: grid;
  place-items: center;
  width: 44px;
  height: 44px;
  border-radius: 50%;
  background: var(--accent);
  color: var(--on-accent);
  font-weight: 800;
  font-size: 1.25rem;
}
</style>
