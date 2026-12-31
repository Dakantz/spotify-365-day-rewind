<script setup lang="ts">
import { useMutation, useQueryClient } from '@tanstack/vue-query'
import { computed, ref } from 'vue'
import { useRouter } from 'vue-router'
import { api } from '@/api/client'
import type { MeUpdate } from '@/api/types'
import PageHero from '@/components/layout/PageHero.vue'
import ListSkeleton from '@/components/stats/ListSkeleton.vue'
import Artwork from '@/components/ui/Artwork.vue'
import BaseButton from '@/components/ui/BaseButton.vue'
import BaseDialog from '@/components/ui/BaseDialog.vue'
import QueryState from '@/components/ui/QueryState.vue'
import SegmentedControl from '@/components/ui/SegmentedControl.vue'
import ToggleSwitch from '@/components/ui/ToggleSwitch.vue'
import { useMe, useUpdateMe } from '@/composables/useMe'
import { useAuthStore } from '@/stores/auth'
import { useThemeStore, type ThemeMode } from '@/stores/theme'
import { useToastStore } from '@/stores/toast'
import { formatDate, formatNumber } from '@/utils/format'

const me = useMe()
const update = useUpdateMe()
const theme = useThemeStore()
const toast = useToastStore()
const auth = useAuthStore()
const router = useRouter()
const client = useQueryClient()

function setFlag(key: keyof MeUpdate, value: boolean) {
  update.mutate(
    { [key]: value },
    {
      onSuccess: () => toast.show('Saved'),
      onError: () => toast.show('Could not save that setting.', 'error'),
    },
  )
}
const flag = (key: keyof MeUpdate) =>
  computed({
    get: () => !!me.data.value?.[key],
    set: (v: boolean) => setFlag(key, v),
  })
const weekly = flag('report_weekly')
const monthly = flag('report_monthly')
const isPublic = flag('allow_public_display')

const themeOptions: { value: ThemeMode; label: string }[] = [
  { value: 'system', label: 'System' },
  { value: 'light', label: 'Light' },
  { value: 'dark', label: 'Dark' },
]

const exportData = useMutation({
  mutationFn: () => api.exportData(),
  onSuccess: (m) => toast.show(m.message || 'Export queued — check your inbox soon.'),
  onError: () => toast.show('Could not start the export.', 'error'),
})

const confirmOpen = ref(false)
const confirmText = ref('')
const canDelete = computed(() => !!me.data.value && confirmText.value.trim() === me.data.value.name)
const remove = useMutation({
  mutationFn: () => api.deleteAccount(),
  onSuccess: () => {
    confirmOpen.value = false
    logout()
    toast.show('Your account is being deleted. Goodbye for now.')
  },
  onError: () => toast.show('Could not delete the account.', 'error'),
})

function logout() {
  auth.logout()
  client.clear()
  router.push('/')
}
</script>

<template>
  <div>
    <PageHero title="Settings" :seed="37" />
    <div class="container settings">
      <QueryState :loading="me.isPending.value" :error="me.error.value" @retry="me.refetch()">
        <template #loading><ListSkeleton :rows="4" /></template>
        <template v-if="me.data.value">
          <section class="card account" aria-labelledby="acc-title">
            <Artwork :src="me.data.value.image_url" :size="88" round />
            <div class="account__text">
              <h2 id="acc-title">{{ me.data.value.name }}</h2>
              <p class="muted">{{ me.data.value.email }}</p>
              <p class="muted">
                {{ formatNumber(me.data.value.total_plays) }} plays recorded<template
                  v-if="me.data.value.first_play"
                >
                  since {{ formatDate(me.data.value.first_play) }}</template
                >
              </p>
            </div>
            <BaseButton :to="`/u/${me.data.value.id}`" variant="ghost" icon="user"
              >View profile</BaseButton
            >
          </section>

          <section class="card" aria-labelledby="mail-title">
            <h2 id="mail-title" class="settings__h">Email reports</h2>
            <ToggleSwitch
              v-model="weekly"
              label="Weekly report"
              description="A short recap every Monday."
              data-testid="toggle-weekly"
            />
            <ToggleSwitch
              v-model="monthly"
              label="Monthly report"
              description="Your month in numbers on the first of each month."
              data-testid="toggle-monthly"
            />
          </section>

          <section class="card" aria-labelledby="priv-title">
            <h2 id="priv-title" class="settings__h">Privacy</h2>
            <ToggleSwitch
              v-model="isPublic"
              label="Public profile"
              description="Show up on leaderboards and let others find you and compare tastes."
              data-testid="toggle-public"
            />
          </section>

          <section class="card" aria-labelledby="look-title">
            <h2 id="look-title" class="settings__h">Appearance</h2>
            <SegmentedControl
              v-model="theme.mode"
              :options="themeOptions"
              label="Theme"
              data-testid="theme-select"
            />
          </section>

          <section class="card" aria-labelledby="data-title">
            <h2 id="data-title" class="settings__h">Your data</h2>
            <div class="settings__row">
              <div>
                <h3>Import your full history</h3>
                <p class="muted">
                  Upload Spotify's data export to fill in the years before you joined.
                </p>
              </div>
              <BaseButton to="/import" variant="primary" icon="upload" data-testid="settings-import"
                >Import history</BaseButton
              >
            </div>
            <div class="settings__row">
              <div>
                <h3>Export everything</h3>
                <p class="muted">We will email you a zip file with every play we stored.</p>
              </div>
              <BaseButton
                icon="download"
                :loading="exportData.isPending.value"
                data-testid="export"
                @click="exportData.mutate()"
                >Export data</BaseButton
              >
            </div>
            <div class="settings__row">
              <div>
                <h3>Delete account</h3>
                <p class="muted">
                  Removes your account and your entire listening history. This cannot be undone.
                </p>
              </div>
              <BaseButton
                variant="danger"
                icon="trash"
                data-testid="delete-account"
                @click="confirmOpen = true"
                >Delete account</BaseButton
              >
            </div>
          </section>

          <BaseButton
            variant="secondary"
            size="lg"
            icon="logout"
            data-testid="logout"
            @click="logout"
            >Log out</BaseButton
          >

          <BaseDialog v-model:open="confirmOpen" title="Delete your account?">
            <p>
              This deletes all {{ formatNumber(me.data.value.total_plays) }} plays and your
              playlists' auto-refresh. Type <strong>{{ me.data.value.name }}</strong> to confirm.
            </p>
            <label class="confirm">
              <span class="visually-hidden">Type your name to confirm</span>
              <input
                v-model="confirmText"
                autofocus
                class="confirm__input"
                autocomplete="off"
                data-testid="confirm-name"
              />
            </label>
            <template #actions>
              <BaseButton variant="ghost" @click="confirmOpen = false">Keep my account</BaseButton>
              <BaseButton
                variant="danger"
                icon="trash"
                :disabled="!canDelete"
                :loading="remove.isPending.value"
                data-testid="confirm-delete"
                @click="remove.mutate()"
                >Delete forever</BaseButton
              >
            </template>
          </BaseDialog>
        </template>
      </QueryState>
    </div>
  </div>
</template>

<style scoped>
/* left-aligned with the page title, cards capped at a readable width */
.settings {
  display: grid;
  gap: var(--gap);
  grid-template-columns: minmax(0, 880px);
  justify-items: stretch;
}
.settings > :deep(.btn) {
  justify-self: start;
}
.settings__h {
  margin-bottom: 8px;
}
.account {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 20px;
}
.account__text {
  flex: 1 1 220px;
  display: grid;
  gap: 4px;
}
.settings__row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  padding: 16px 0;
  border-top: 1px solid var(--line);
}
.settings__row:first-of-type {
  border-top: 0;
}
.settings__row > div {
  flex: 1 1 260px;
  display: grid;
  gap: 4px;
}
.confirm__input {
  width: 100%;
  min-height: 56px;
  padding: 0 20px;
  border: 2px solid var(--line-strong);
  border-radius: var(--radius-pill);
  background: var(--surface);
  font-size: 1.0625rem;
}
.confirm__input:focus-visible {
  outline: none;
  border-color: var(--danger);
}
</style>
