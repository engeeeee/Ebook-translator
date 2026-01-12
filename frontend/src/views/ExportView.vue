<template>
  <div class="export">
    <div class="card">
      <h3 class="card-title mb-4">📥 Export Translated Book</h3>

      <div v-if="!['translated', 'completed'].includes(project.status)" class="alert alert-error">
        Please complete translation before exporting.
      </div>

      <div v-else>
        <div class="form-group">
          <label class="form-label">Export Format</label>
          <div class="format-options">
            <label class="format-option" :class="{ active: format === 'html' }">
              <input type="radio" v-model="format" value="html" class="sr-only">
              <span class="format-icon">🌐</span>
              <span class="format-name">HTML</span>
              <span class="format-desc">Web-readable format</span>
            </label>
            <label class="format-option" :class="{ active: format === 'epub' }">
              <input type="radio" v-model="format" value="epub" class="sr-only">
              <span class="format-icon">📖</span>
              <span class="format-name">EPUB</span>
              <span class="format-desc">eReader compatible</span>
            </label>
          </div>
        </div>

        <button class="btn btn-primary mt-4" @click="exportBook" :disabled="exporting">
          {{ exporting ? 'Exporting...' : '📥 Download ' + format.toUpperCase() }}
        </button>

        <div v-if="downloadUrl" class="mt-4 alert alert-success">
          ✅ Export ready! <a :href="downloadUrl" download>Click here to download</a>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { useProjectStore } from '../stores/project'

const props = defineProps(['project'])

const projectStore = useProjectStore()
const format = ref('html')
const exporting = ref(false)
const downloadUrl = ref(null)

async function exportBook() {
  exporting.value = true
  try {
    const result = await projectStore.exportProject(props.project.id, format.value)
    downloadUrl.value = result.download_url
  } catch (e) {
    alert('Export failed: ' + e.message)
  } finally {
    exporting.value = false
  }
}
</script>

<style scoped>
.format-options {
  display: flex;
  gap: 16px;
}

.format-option {
  flex: 1;
  padding: 20px;
  background: var(--bg-input);
  border: 2px solid var(--border);
  border-radius: var(--radius-md);
  cursor: pointer;
  text-align: center;
  transition: all var(--transition-fast);
}

.format-option:hover {
  border-color: var(--border-light);
}

.format-option.active {
  border-color: var(--primary);
  background: rgba(99, 102, 241, 0.1);
}

.format-icon {
  font-size: 2rem;
  display: block;
  margin-bottom: 8px;
}

.format-name {
  font-weight: 600;
  display: block;
}

.format-desc {
  font-size: 0.85rem;
  color: var(--text-muted);
}
</style>
