<template>
  <div class="translate">
    <div class="card">
      <h3 class="card-title mb-4">🔄 Translation</h3>

      <!-- Not parsed yet -->
      <div v-if="project.status === 'created'" class="alert alert-error">
        Please parse the ebook first before translating.
      </div>

      <!-- Cost estimate -->
      <div v-else-if="project.status === 'parsed'" class="estimate-section">
        <h4>Cost Estimate</h4>
        <div v-if="estimate" class="estimate-card mt-4">
          <div class="grid grid-3 gap-4">
            <div class="estimate-item">
              <div class="estimate-value">{{ estimate.total_characters.toLocaleString() }}</div>
              <div class="estimate-label">Characters</div>
            </div>
            <div class="estimate-item">
              <div class="estimate-value">{{ estimate.estimated_tokens.toLocaleString() }}</div>
              <div class="estimate-label">Est. Tokens</div>
            </div>
            <div class="estimate-item">
              <div class="estimate-value">${{ estimate.total_estimated_cost.toFixed(2) }}</div>
              <div class="estimate-label">Est. Cost</div>
            </div>
          </div>
        </div>

        <div class="mt-6">
          <button class="btn btn-primary" @click="startTranslation" :disabled="starting">
            {{ starting ? 'Starting...' : '🚀 Start Translation' }}
          </button>
        </div>
      </div>

      <!-- Translating -->
      <div v-else-if="project.status === 'translating'" class="progress-section">
        <h4>Translation in Progress</h4>
        <div class="progress-bar mt-4">
          <div class="progress-fill" :style="{ width: `${progress * 100}%` }"></div>
        </div>
        <div class="progress-label">
          <span>{{ currentStep }}</span>
          <span>{{ Math.round(progress * 100) }}%</span>
        </div>
        <p class="text-muted mt-4">This may take several minutes depending on the book size.</p>
      </div>

      <!-- Completed -->
      <div v-else-if="['translated', 'completed'].includes(project.status)" class="success-section">
        <div class="alert alert-success">
          ✅ Translation completed! You can now preview and export.
        </div>
        <div class="flex gap-4 mt-4">
          <router-link :to="`/project/${project.id}/preview`" class="btn btn-secondary">
            Preview Chapters
          </router-link>
          <router-link :to="`/project/${project.id}/export`" class="btn btn-primary">
            Export Book
          </router-link>
        </div>
      </div>

      <!-- Failed -->
      <div v-else-if="project.status === 'failed'" class="alert alert-error">
        Translation failed. Please try again or contact support.
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted, onUnmounted } from 'vue'
import { useProjectStore } from '../stores/project'
import api from '../api'

const props = defineProps(['project'])
const emit = defineEmits(['refresh'])

const projectStore = useProjectStore()
const estimate = ref(null)
const starting = ref(false)
const progress = ref(0)
const currentStep = ref('')
let pollInterval = null

onMounted(async () => {
  if (props.project.status === 'parsed') {
    try {
      estimate.value = await projectStore.getCostEstimate(props.project.id)
    } catch (e) {
      console.error('Failed to get estimate:', e)
    }
  }
  
  if (props.project.status === 'translating') {
    startPolling()
  }
})

onUnmounted(() => {
  if (pollInterval) clearInterval(pollInterval)
})

async function startTranslation() {
  starting.value = true
  try {
    const result = await projectStore.startTranslation(props.project.id, {
      style: 'formal',
      skip_code_blocks: true
    })
    startPolling()
    emit('refresh')
  } catch (e) {
    alert('Failed to start: ' + e.message)
  } finally {
    starting.value = false
  }
}

function startPolling() {
  pollInterval = setInterval(async () => {
    try {
      const tasks = props.project.tasks || []
      if (tasks.length > 0) {
        const taskId = tasks[tasks.length - 1].id
        const res = await api.get(`/api/tasks/${taskId}`)
        progress.value = res.data.progress
        currentStep.value = res.data.current_step || 'Processing...'
        
        if (['completed', 'failed'].includes(res.data.status)) {
          clearInterval(pollInterval)
          emit('refresh')
        }
      }
    } catch (e) {
      console.error('Poll error:', e)
    }
  }, 3000)
}
</script>

<style scoped>
.estimate-card {
  background: var(--bg-input);
  border: 1px solid var(--border);
  border-radius: var(--radius-md);
  padding: 24px;
}

.estimate-item {
  text-align: center;
}

.estimate-value {
  font-size: 1.5rem;
  font-weight: 600;
  color: var(--primary-light);
}

.estimate-label {
  font-size: 0.85rem;
  color: var(--text-muted);
  margin-top: 4px;
}
</style>
