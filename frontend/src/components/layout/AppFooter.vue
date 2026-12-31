<script setup lang="ts">
import { RouterLink } from 'vue-router'
</script>

<template>
  <footer class="footer">
    <div class="container footer__inner">
      <p>365 days of rewind — a self-hosted listening diary.</p>
      <nav aria-label="Footer">
        <RouterLink to="/about">About</RouterLink>
        <RouterLink to="/settings">Settings</RouterLink>
      </nav>
    </div>
  </footer>
</template>

<style scoped>
.footer {
  margin-top: var(--section);
  padding: 32px 0 calc(110px + env(safe-area-inset-bottom));
  border-top: 1px solid var(--line);
  color: var(--text-2);
}
@media (min-width: 900px) {
  .footer {
    padding-bottom: 40px;
  }
}
.footer__inner {
  display: flex;
  flex-wrap: wrap;
  gap: 12px 24px;
  justify-content: space-between;
  align-items: center;
}
.footer nav {
  display: flex;
  gap: 8px;
}
.footer a {
  display: inline-flex;
  align-items: center;
  min-height: var(--tap);
  padding: 0 10px;
  font-weight: 600;
}
</style>
