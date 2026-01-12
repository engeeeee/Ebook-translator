<template>
  <div class="page">
    <div class="container">
      <header class="page-header text-center">
        <h1 class="page-title">📚 Ebook Translator</h1>
        <p class="page-subtitle">Transform your Chinese ebooks into fluent English translations</p>
      </header>

      <!-- Upload Section -->
      <div class="upload-section">
        <div 
          class="file-upload"
          :class="{ dragover: isDragging }"
          @dragover.prevent="isDragging = true"
          @dragleave="isDragging = false"
          @drop.prevent="handleDrop"
          @click="triggerUpload"
        >
          <input 
            ref="fileInput"
            type="file" 
            accept=".epub,.txt,.md,.html,.htm"
            @change="handleFileSelect"
            class="sr-only"
          >
          <div class="file-upload-icon">📤</div>
          <p class="file-upload-text">
            Drag & drop your ebook here, or click to browse
          </p>
          <p class="file-upload-hint">
            Supports EPUB, TXT, MD, HTML formats
          </p>
        </div>
      </div>

      <!-- Upload Form (shown when file selected) -->
      <div v-if="selectedFile" class="card mt-6">
        <div class="card-header">
          <h3 class="card-title">📄 {{ selectedFile.name }}</h3>
          <span class="badge badge-info">{{ formatFileSize(selectedFile.size) }}</span>
        </div>
        
        <form @submit.prevent="uploadFile" class="upload-form">
          <div class="grid grid-2">
            <div class="form-group">
              <label class="form-label">Title</label>
              <input 
                v-model="form.title"
                type="text" 
                class="form-input"
                placeholder="Book title"
              >
            </div>
            <div class="form-group">
              <label class="form-label">Author</label>
              <input 
                v-model="form.author"
                type="text" 
                class="form-input"
                placeholder="Author name"
              >
            </div>
          </div>
          
          <div class="grid grid-2">
            <div class="form-group">
              <label class="form-label">Source Language</label>
              <select v-model="form.source_language" class="form-select">
                <option value="zh">Chinese</option>
                <option value="ja">Japanese</option>
                <option value="ko">Korean</option>
              </select>
            </div>
            <div class="form-group">
              <label class="form-label">Target Language</label>
              <select v-model="form.target_language" class="form-select">
                <option value="en">English</option>
              </select>
            </div>
          </div>
          
          <div class="flex gap-4 justify-end">
            <button type="button" class="btn btn-secondary" @click="clearSelection">
              Cancel
            </button>
            <button type="submit" class="btn btn-primary" :disabled="uploading">
              <span v-if="uploading">Uploading...</span>
              <span v-else>Create Project</span>
            </button>
          </div>
        </form>
      </div>

      <!-- Recent Projects -->
      <section class="projects-section mt-6">
        <h2 class="mb-4">Recent Projects</h2>
        
        <div v-if="projectStore.loading" class="text-center">
          <div class="spinner"></div>
        </div>
        
        <div v-else-if="projectStore.projects.length === 0" class="text-center text-muted">
          <p>No projects yet. Upload an ebook to get started!</p>
        </div>
        
        <div v-else class="grid grid-2 gap-4">
          <div 
            v-for="project in projectStore.projects"
            :key="project.id"
            class="card project-card"
            @click="goToProject(project.id)"
          >
            <div class="project-header">
              <h4>{{ project.title }}</h4>
              <span :class="['badge', statusBadgeClass(project.status)]">
                {{ project.status }}
              </span>
            </div>
            <p class="text-muted">{{ project.author || 'Unknown author' }}</p>
            <div class="project-meta mt-2">
              <span>📖 {{ project.total_chapters }} chapters</span>
              <span>📝 {{ project.total_characters.toLocaleString() }} chars</span>
            </div>
          </div>
        </div>
      </section>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { useProjectStore } from '../stores/project'

const router = useRouter()
const projectStore = useProjectStore()

// State
const fileInput = ref(null)
const selectedFile = ref(null)
const isDragging = ref(false)
const uploading = ref(false)

const form = ref({
  title: '',
  author: '',
  source_language: 'zh',
  target_language: 'en'
})

// Methods
function triggerUpload() {
  fileInput.value?.click()
}

function handleFileSelect(event) {
  const file = event.target.files[0]
  if (file) selectFile(file)
}

function handleDrop(event) {
  isDragging.value = false
  const file = event.dataTransfer.files[0]
  if (file) selectFile(file)
}

function selectFile(file) {
  const ext = file.name.split('.').pop().toLowerCase()
  const allowed = ['epub', 'txt', 'md', 'html', 'htm']
  
  if (!allowed.includes(ext)) {
    alert('Unsupported file format. Please use EPUB, TXT, MD, or HTML.')
    return
  }
  
  selectedFile.value = file
  form.value.title = file.name.replace(/\.[^/.]+$/, '')
}

function clearSelection() {
  selectedFile.value = null
  form.value = { title: '', author: '', source_language: 'zh', target_language: 'en' }
  if (fileInput.value) fileInput.value.value = ''
}

async function uploadFile() {
  if (!selectedFile.value) return
  
  uploading.value = true
  const formData = new FormData()
  formData.append('file', selectedFile.value)
  formData.append('title', form.value.title)
  formData.append('author', form.value.author)
  formData.append('source_language', form.value.source_language)
  formData.append('target_language', form.value.target_language)
  
  try {
    const project = await projectStore.createProject(formData)
    clearSelection()
    router.push(`/project/${project.id}`)
  } catch (e) {
    alert('Upload failed: ' + e.message)
  } finally {
    uploading.value = false
  }
}

function goToProject(id) {
  router.push(`/project/${id}`)
}

function formatFileSize(bytes) {
  if (bytes < 1024) return bytes + ' B'
  if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + ' KB'
  return (bytes / (1024 * 1024)).toFixed(1) + ' MB'
}

function statusBadgeClass(status) {
  const map = {
    created: 'badge-info',
    parsing: 'badge-warning',
    parsed: 'badge-info',
    translating: 'badge-warning',
    translated: 'badge-success',
    completed: 'badge-success',
    failed: 'badge-error'
  }
  return map[status] || 'badge-info'
}

// Load projects on mount
onMounted(() => {
  projectStore.fetchProjects()
})
</script>

<style scoped>
.upload-section {
  max-width: 600px;
  margin: 0 auto;
}

.upload-form {
  margin-top: 16px;
}

.project-card {
  cursor: pointer;
}

.project-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 8px;
}

.project-meta {
  display: flex;
  gap: 16px;
  font-size: 0.85rem;
  color: var(--text-muted);
}
</style>
