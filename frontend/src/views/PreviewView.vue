<template>
  <div class="preview">
    <div class="card">
      <!-- Header with view mode toggle -->
      <div class="card-header">
        <h3 class="card-title">👁️ Preview</h3>
        <div class="view-controls">
          <button 
            @click="viewMode = 'chapter'" 
            :class="['btn-toggle', { active: viewMode === 'chapter' }]"
          >
            📖 By Chapter
          </button>
          <button 
            @click="viewMode = 'page'" 
            :class="['btn-toggle', { active: viewMode === 'page' }]"
          >
            📄 By Page
          </button>
        </div>
      </div>

      <!-- Chapter/Page selector -->
      <div class="selector-bar">
        <template v-if="viewMode === 'chapter'">
          <select v-model="selectedChapter" class="form-select">
            <option v-for="ch in chapters" :key="ch.id" :value="ch.id">
              {{ ch.title || `Chapter ${ch.order + 1}` }}
            </option>
          </select>
        </template>
        <template v-else>
          <div class="page-navigator">
            <button @click="goToPage(currentPage - 1)" :disabled="currentPage <= 1" class="btn btn-sm">
              ◀ 上一页
            </button>
            <span class="page-info">
              第 <input type="number" v-model.number="currentPage" min="1" :max="totalPages" class="page-input" /> 页
              / 共 {{ totalPages }} 页
            </span>
            <button @click="goToPage(currentPage + 1)" :disabled="currentPage >= totalPages" class="btn btn-sm">
              下一页 ▶
            </button>
          </div>
        </template>
      </div>

      <!-- Loading -->
      <div v-if="loading" class="text-center mt-4">
        <div class="spinner"></div>
      </div>

      <!-- Content preview -->
      <div v-else-if="blocks.length > 0" class="preview-content mt-4">
        <div v-for="block in blocks" :key="block.id" class="block-item">
          <!-- Page marker -->
          <div v-if="showPageMarker(block)" class="page-marker">
            📄 Page {{ block.page_number }}
          </div>
          
          <!-- Source content with HTML -->
          <div class="block-source">
            <span class="block-label">原文 <span v-if="block.tag_name" class="tag-badge">{{ block.tag_name }}</span></span>
            <div class="block-content" v-html="formatContent(block.original_html || block.source_text, false)"></div>
          </div>
          
          <!-- Translation content -->
          <div class="block-translation">
            <span class="block-label">Translation</span>
            <div v-if="block.translated_text" class="block-content" v-html="formatContent(block.original_html, block.translated_text)"></div>
            <p v-else class="text-muted">Not translated yet</p>
          </div>
        </div>
      </div>

      <p v-else class="text-muted text-center mt-4">
        {{ viewMode === 'chapter' ? 'Select a chapter to preview' : 'Select a page to preview' }}
      </p>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, watch, onMounted } from 'vue'
import api from '../api'

const props = defineProps(['project'])

// View mode: 'chapter' or 'page'
const viewMode = ref('chapter')

// Chapter mode state
const selectedChapter = ref(null)
const preview = ref(null)

// Page mode state
const currentPage = ref(1)
const totalPages = ref(0)
const pageBlocks = ref([])

const loading = ref(false)
const lastPageShown = ref(null)

const chapters = computed(() => props.project.chapters || [])
const blocks = computed(() => {
  if (viewMode.value === 'chapter') {
    return preview.value?.blocks || []
  } else {
    return pageBlocks.value || []
  }
})

// Show page marker when page changes
function showPageMarker(block) {
  if (viewMode.value !== 'chapter') return false
  if (block.page_number && block.page_number !== lastPageShown.value) {
    lastPageShown.value = block.page_number
    return true
  }
  return false
}

// Format content - use HTML if available
function formatContent(html, translatedText) {
  if (!html) return translatedText ? escapeHtml(translatedText) : ''
  
  if (translatedText === false) {
    // Show original HTML
    return html
  }
  
  if (translatedText) {
    // Simple replacement - in real use case, use the backend's replacement
    return `<div class="preserved-format">${escapeHtml(translatedText)}</div>`
  }
  
  return html
}

function escapeHtml(text) {
  if (!text) return ''
  return text
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
}

// Set default chapter
watch(chapters, (chs) => {
  if (chs.length > 0 && !selectedChapter.value) {
    selectedChapter.value = chs[0].id
  }
}, { immediate: true })

// Load chapter preview
watch(selectedChapter, async (chId) => {
  if (!chId || viewMode.value !== 'chapter') return
  loading.value = true
  lastPageShown.value = null
  try {
    const res = await api.get(`/api/projects/${props.project.id}/preview/${chId}`)
    preview.value = res.data
  } catch (e) {
    console.error('Preview error:', e)
  } finally {
    loading.value = false
  }
})

// Load pages info
async function loadPagesInfo() {
  try {
    const res = await api.get(`/api/projects/${props.project.id}/pages`)
    totalPages.value = res.data.total_pages || 0
  } catch (e) {
    console.error('Pages info error:', e)
  }
}

// Load page content
async function loadPage(pageNum) {
  loading.value = true
  try {
    const res = await api.get(`/api/projects/${props.project.id}/page/${pageNum}`)
    pageBlocks.value = res.data
  } catch (e) {
    console.error('Page load error:', e)
  } finally {
    loading.value = false
  }
}

function goToPage(page) {
  if (page >= 1 && page <= totalPages.value) {
    currentPage.value = page
  }
}

// Watch view mode change
watch(viewMode, async (mode) => {
  if (mode === 'page') {
    await loadPagesInfo()
    if (totalPages.value > 0) {
      await loadPage(currentPage.value)
    }
  } else if (mode === 'chapter' && selectedChapter.value) {
    // Reload chapter
    const res = await api.get(`/api/projects/${props.project.id}/preview/${selectedChapter.value}`)
    preview.value = res.data
  }
})

// Watch page change
watch(currentPage, async (page) => {
  if (viewMode.value === 'page' && page >= 1 && page <= totalPages.value) {
    await loadPage(page)
  }
})
</script>

<style scoped>
.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 12px;
}

.view-controls {
  display: flex;
  gap: 4px;
}

.btn-toggle {
  padding: 6px 12px;
  border: 1px solid var(--border);
  background: var(--bg-card);
  color: var(--text-secondary);
  border-radius: var(--radius-sm);
  cursor: pointer;
  font-size: 0.85rem;
  transition: all 0.2s;
}

.btn-toggle.active {
  background: var(--primary);
  color: white;
  border-color: var(--primary);
}

.selector-bar {
  padding: 12px 0;
  border-bottom: 1px solid var(--border);
}

.page-navigator {
  display: flex;
  align-items: center;
  gap: 12px;
  justify-content: center;
}

.page-info {
  display: flex;
  align-items: center;
  gap: 4px;
}

.page-input {
  width: 60px;
  padding: 4px 8px;
  border: 1px solid var(--border);
  border-radius: var(--radius-sm);
  text-align: center;
}

.preview-content {
  max-height: 600px;
  overflow-y: auto;
}

.block-item {
  border-bottom: 1px solid var(--border);
  padding: 16px 0;
}

.block-item:last-child {
  border-bottom: none;
}

.page-marker {
  background: var(--primary-light, #e3f2fd);
  color: var(--primary);
  padding: 4px 12px;
  border-radius: var(--radius-sm);
  font-size: 0.8rem;
  margin-bottom: 12px;
  display: inline-block;
}

.block-source, .block-translation {
  margin-bottom: 12px;
}

.block-label {
  font-size: 0.75rem;
  font-weight: 500;
  text-transform: uppercase;
  color: var(--text-muted);
  margin-bottom: 4px;
  display: block;
}

.tag-badge {
  background: var(--bg-secondary);
  padding: 2px 6px;
  border-radius: 3px;
  font-size: 0.7rem;
  margin-left: 4px;
}

.block-content {
  line-height: 1.6;
}

.block-source .block-content {
  color: var(--text-muted);
}

.block-translation .block-content {
  color: var(--text-primary);
}

/* Preserve original HTML styling */
.block-content :deep(strong),
.block-content :deep(b) {
  font-weight: bold;
}

.block-content :deep(em),
.block-content :deep(i) {
  font-style: italic;
}

.block-content :deep(u) {
  text-decoration: underline;
}

.block-content :deep(a) {
  color: var(--primary);
  text-decoration: underline;
}
</style>
