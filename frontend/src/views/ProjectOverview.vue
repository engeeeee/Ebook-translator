<template>
  <div class="overview">
    <div v-if="project.status === 'created'" class="card">
      <h3 class="card-title">📋 Parse Ebook</h3>
      <p class="text-muted mb-4">
        First, we need to parse your ebook to extract chapters and content blocks.
      </p>
      <button class="btn btn-primary" @click="parseBook" :disabled="parsing">
        {{ parsing ? 'Parsing...' : 'Parse Ebook' }}
      </button>
    </div>

    <div v-else class="chapters-section">
      <h3 class="mb-4">📖 Chapters</h3>
      <div v-if="chapters.length === 0" class="text-muted">
        No chapters found.
      </div>
      <div v-else class="chapters-list">
        <div v-for="chapter in chapters" :key="chapter.id" class="chapter-item">
          <div class="chapter-info">
            <span class="chapter-order">#{{ chapter.order + 1 }}</span>
            <span class="chapter-title">{{ chapter.title || 'Untitled' }}</span>
          </div>
          <div class="chapter-stats">
            <span class="badge badge-info">{{ chapter.block_count }} blocks</span>
            <span v-if="chapter.translated_count > 0" class="badge badge-success">
              {{ Math.round(chapter.translated_count / chapter.block_count * 100) }}% done
            </span>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed } from 'vue'
import { useProjectStore } from '../stores/project'
import api from '../api'

const props = defineProps(['project'])
const emit = defineEmits(['refresh'])

const projectStore = useProjectStore()
const parsing = ref(false)
const chapters = computed(() => props.project.chapters || [])

async function parseBook() {
  parsing.value = true
  try {
    await projectStore.parseProject(props.project.id)
    emit('refresh')
  } catch (e) {
    alert('Parse failed: ' + e.message)
  } finally {
    parsing.value = false
  }
}
</script>

<style scoped>
.chapters-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.chapter-item {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 16px;
  background: var(--bg-card);
  border: 1px solid var(--border);
  border-radius: var(--radius-md);
}

.chapter-info {
  display: flex;
  align-items: center;
  gap: 12px;
}

.chapter-order {
  color: var(--text-muted);
  font-size: 0.9rem;
}

.chapter-stats {
  display: flex;
  gap: 8px;
}
</style>
