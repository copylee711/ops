<script setup lang="ts">
import { ref } from 'vue'
import LangToggle from '../../components/LangToggle.vue'
import ThemeToggle from '../../components/ThemeToggle.vue'
import { apiFetch } from '../../lib/api'
import { useI18n } from '../../lib/i18n'

const { t } = useI18n()

const emit = defineEmits<{
  (e: 'authenticated', payload: { username: string; authSource: string; csrfToken: string }): void
}>()

defineProps<{
  homepageBridgeEnabled?: boolean
}>()

const username = ref('admin')
const password = ref('')
const error = ref('')
const submitting = ref(false)

async function submit() {
  error.value = ''
  submitting.value = true
  try {
    const res = await apiFetch<any>('/api/ops/auth/login', {
      method: 'POST',
      body: JSON.stringify({ username: username.value, password: password.value }),
    })
    emit('authenticated', res)
  } catch (e: any) {
    error.value = e?.message || t('login.failed')
  } finally {
    submitting.value = false
  }
}
</script>

<template>
  <div class="login-wrap">
    <div class="top-tools">
      <LangToggle />
      <ThemeToggle />
    </div>
    <form class="card login-card" @submit.prevent="submit">
      <div class="login-brand">
        <div class="mark">C</div>
        <div>
          <div class="title">CopyLee Ops</div>
          <div class="sub">{{ t('login.subtitle') }}</div>
        </div>
      </div>

      <label class="field">
        <span>{{ t('login.username') }}</span>
        <input v-model="username" class="input" autocomplete="username" required />
      </label>

      <label class="field">
        <span>{{ t('login.password') }}</span>
        <input v-model="password" type="password" class="input" autocomplete="current-password" required />
      </label>

      <div v-if="error" class="err-msg">{{ error }}</div>

      <button class="btn btn-primary full" type="submit" :disabled="submitting">
        {{ submitting ? t('login.submitting') : t('login.submit') }}
      </button>

      <p v-if="homepageBridgeEnabled" class="bridge-note">
        {{ t('login.bridgeNote') }}
      </p>
    </form>
  </div>
</template>

<style scoped>
.login-wrap {
  min-height: 100vh;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 20px;
  position: relative;
}
.top-tools {
  position: fixed;
  top: 18px;
  right: 20px;
  display: flex;
  gap: 8px;
}
.login-card {
  width: 100%;
  max-width: 390px;
  padding: 28px;
}
.login-brand {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 24px;
}
.mark {
  width: 38px;
  height: 38px;
  border-radius: 10px;
  background: var(--text);
  color: var(--bg);
  display: flex;
  align-items: center;
  justify-content: center;
  font-weight: 700;
  font-size: 18px;
}
.title { font-size: 18px; font-weight: 600; }
.sub { font-size: 12.5px; color: var(--muted); }
.field {
  display: flex;
  flex-direction: column;
  gap: 6px;
  margin-bottom: 14px;
  font-size: 12.5px;
  color: var(--text-2);
}
.err-msg {
  margin-bottom: 14px;
  padding: 9px 12px;
  border-radius: 8px;
  background: var(--err-soft);
  color: var(--err);
  font-size: 13px;
}
.full { width: 100%; padding: 10px; }
.bridge-note {
  margin: 16px 0 0;
  font-size: 12px;
  color: var(--muted);
  line-height: 1.55;
}
</style>
