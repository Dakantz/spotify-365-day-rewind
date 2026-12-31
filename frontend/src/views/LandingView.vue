<script setup lang="ts">
import { ref } from 'vue'
import BaseButton from '@/components/ui/BaseButton.vue'
import Icon from '@/components/ui/Icon.vue'
import type { IconName } from '@/components/ui/icons'
import WaveBackground from '@/components/ui/WaveBackground.vue'
import { useAuthStore } from '@/stores/auth'
import { useToastStore } from '@/stores/toast'

const auth = useAuthStore()
const toast = useToastStore()
const loading = ref(false)

async function login() {
  loading.value = true
  try {
    await auth.beginLogin()
  } catch {
    loading.value = false
    toast.show('Could not start the login. Is the server running?', 'error')
  }
}

const features: { icon: IconName; title: string; text: string; tone: string }[] = [
  {
    icon: 'story',
    title: 'Your Rewind, any time',
    text: 'A flick-through story of your year — or just the last 30 days. No waiting for December.',
    tone: 'coral',
  },
  {
    icon: 'pulse',
    title: 'Your rhythm',
    text: 'Heatmaps of when you listen, streaks, your biggest days and your listening persona.',
    tone: 'yellow',
  },
  {
    icon: 'playlist',
    title: 'Playlists that refresh',
    text: 'Top tracks, chill or upbeat picks, blends with friends — kept fresh automatically.',
    tone: 'lilac',
  },
  {
    icon: 'users',
    title: 'Compare with friends',
    text: 'See your taste match, shared favourites and who listened most to an artist.',
    tone: 'green',
  },
]
</script>

<template>
  <div class="landing">
    <section class="poster">
      <WaveBackground
        :seed="2"
        :coverage="0.5"
        :palette="['#164d2d', '#127a3c', '#14a84c', '#1fdf67']"
      />
      <div class="container poster__inner">
        <p class="poster__kicker">365 days of rewind</p>
        <h1 class="poster__title">Every play, every day. Rewind whenever you like.</h1>
        <p class="poster__lead">
          A self-hosted diary of your listening. Log in once and Rewind keeps track of everything
          you play — then turns it into stats, stories and playlists.
        </p>
        <div class="poster__actions">
          <BaseButton
            variant="primary"
            size="lg"
            icon="play"
            :loading="loading"
            data-testid="login"
            @click="login"
            >Log in with Spotify</BaseButton
          >
          <BaseButton to="/about" variant="ghost" size="lg">How it works</BaseButton>
        </div>
      </div>
    </section>

    <section class="container features" aria-labelledby="features-title">
      <h2 id="features-title" class="features__title">What you get</h2>
      <ul class="features__grid">
        <li v-for="f in features" :key="f.title" class="feature" :class="`feature--${f.tone}`">
          <span class="feature__icon"><Icon :name="f.icon" :size="30" /></span>
          <h3>{{ f.title }}</h3>
          <p>{{ f.text }}</p>
        </li>
      </ul>
    </section>

    <section class="container steps" aria-labelledby="steps-title">
      <h2 id="steps-title">Three steps, then it runs by itself</h2>
      <ol class="steps__list">
        <li>
          <span class="steps__n">1</span>
          <div>
            <h3>Log in</h3>
            <p class="muted">Connect your account — we only read what you play.</p>
          </div>
        </li>
        <li>
          <span class="steps__n">2</span>
          <div>
            <h3>Listen as usual</h3>
            <p class="muted">
              New plays are collected every few minutes, even when the app is closed.
            </p>
          </div>
        </li>
        <li>
          <span class="steps__n">3</span>
          <div>
            <h3>Rewind</h3>
            <p class="muted">Open your dashboard or play your story whenever you are curious.</p>
          </div>
        </li>
      </ol>
    </section>
  </div>
</template>

<style scoped>
.poster {
  position: relative;
  isolation: isolate;
  overflow: hidden;
  min-height: min(92vh, 860px);
  display: grid;
  align-items: center;
  padding: 120px 0 200px;
}
.poster__inner {
  position: relative;
  z-index: 1;
  display: grid;
  gap: 22px;
}
.poster__kicker {
  font-weight: 700;
  font-size: 1.25rem;
  color: var(--accent-text);
}
.poster__title {
  font-size: clamp(2.75rem, 1.4rem + 5.4vw, 5.5rem);
  line-height: 1;
  max-width: 14ch;
}
.poster__lead {
  font-size: clamp(1.125rem, 1rem + 0.4vw, 1.3125rem);
  max-width: 52ch;
  color: var(--text-2);
}
.poster__actions {
  display: flex;
  flex-wrap: wrap;
  gap: 14px;
  margin-top: 10px;
}
.features {
  margin-top: var(--section);
}
.features__title {
  margin-bottom: 24px;
}
.features__grid {
  display: grid;
  gap: var(--gap);
  grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
}
.feature {
  display: grid;
  align-content: start;
  gap: 12px;
  padding: 28px;
  border-radius: var(--radius-lg);
  min-height: 260px;
}
.feature p {
  font-weight: 600;
}
.feature__icon {
  display: grid;
  place-items: center;
  width: 64px;
  height: 64px;
  border-radius: 50%;
  background: rgba(0, 0, 0, 0.12);
  margin-bottom: 18px;
}
.feature--coral {
  background: var(--coral);
  color: var(--on-coral);
}
.feature--yellow {
  background: var(--yellow);
  color: var(--on-yellow);
}
.feature--lilac {
  background: var(--lilac);
  color: #160a2e;
}
.feature--green {
  background: var(--field-green);
  color: var(--field-ink);
}
.steps {
  margin-top: var(--section);
}
.steps h2 {
  margin-bottom: 24px;
}
.steps__list {
  display: grid;
  gap: var(--gap);
  grid-template-columns: repeat(auto-fit, minmax(260px, 1fr));
}
.steps__list li {
  display: flex;
  gap: 18px;
  padding: 24px;
  border-radius: var(--radius-lg);
  background: var(--surface);
}
.steps__list h3 {
  margin-bottom: 6px;
}
.steps__n {
  display: grid;
  place-items: center;
  flex: none;
  width: 52px;
  height: 52px;
  border-radius: 50%;
  background: var(--accent);
  color: var(--on-accent);
  font-weight: 800;
  font-size: 1.375rem;
}
</style>
