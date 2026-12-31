<script setup lang="ts">
import Skeleton from '@/components/ui/Skeleton.vue'
withDefaults(defineProps<{ rows?: number; variant?: 'list' | 'grid' | 'figures' | 'chart' }>(), {
  rows: 5,
  variant: 'list',
})
</script>

<template>
  <div v-if="variant === 'list'" class="sk-list">
    <div v-for="i in rows" :key="i" class="sk-list__row">
      <Skeleton width="56px" height="56px" radius="12px" />
      <div class="sk-list__text"><Skeleton width="60%" /><Skeleton width="35%" /></div>
    </div>
  </div>
  <div v-else-if="variant === 'grid'" class="sk-grid">
    <div v-for="i in rows" :key="i">
      <Skeleton width="100%" height="auto" radius="var(--radius-lg)" class="sk-sq" /><Skeleton
        width="70%"
        class="sk-gap"
      />
    </div>
  </div>
  <div v-else-if="variant === 'figures'" class="sk-figs">
    <Skeleton v-for="i in rows" :key="i" height="150px" radius="var(--radius-lg)" />
  </div>
  <Skeleton v-else height="240px" radius="var(--radius-lg)" />
</template>

<style scoped>
.sk-list {
  display: grid;
  gap: 16px;
}
.sk-list__row {
  display: flex;
  gap: 14px;
  align-items: center;
}
.sk-list__text {
  flex: 1;
  display: grid;
  gap: 8px;
}
.sk-grid {
  display: grid;
  gap: var(--gap);
  grid-template-columns: repeat(auto-fill, minmax(160px, 1fr));
}
.sk-sq {
  aspect-ratio: 1;
}
.sk-gap {
  margin-top: 10px;
}
.sk-figs {
  display: grid;
  gap: var(--gap);
  grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
}
</style>
