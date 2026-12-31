<script setup lang="ts">
import PageHero from '@/components/layout/PageHero.vue'
</script>

<template>
  <div>
    <PageHero
      title="About Rewind"
      lead="365 days of rewind is an open-source, self-hosted listening tracker."
      :seed="41"
    />
    <div class="container about">
      <section class="card">
        <h2>How it works</h2>
        <p>
          After you log in, the server checks your recently played tracks every few minutes and
          stores each play. Everything you see — figures, charts, stories and playlists — is
          computed from that history on your own server.
        </p>
      </section>
      <section class="card">
        <h2>Your data stays yours</h2>
        <p>
          Nothing is shared unless you switch on your public profile. You can export everything or
          delete your account at any time from the settings page.
        </p>
      </section>
      <section class="card">
        <h2>Not affiliated</h2>
        <p>
          Rewind is an independent project and is not endorsed by or affiliated with any streaming
          service.
        </p>
      </section>
    </div>
  </div>
</template>

<style scoped>
.about {
  display: grid;
  gap: var(--gap);
  max-width: 880px;
}
.about h2 {
  margin-bottom: 12px;
}
.about p {
  color: var(--text-2);
  font-size: 1.125rem;
}
</style>
