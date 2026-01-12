<template>
  <div class="page">
    <div class="container">
      <!-- Loading -->
      <div v-if="loading" class="text-center mt-6">
        <div class="spinner"></div>
        <p class="mt-4 text-muted">Loading project...</p>
      </div>

      <!-- Project Content -->
      <div v-else-if="project">
        <!-- Header -->
        <header class="project-header">
          <div>
            <router-link to="/" class="back-link">← Back to Projects</router-link>
            <h1 class="page-title mt-2">{{ project.title }}</h1>
            <p class="text-muted">{{ project.author || 'Unknown author' }}</p>
          </div>
          <span :class="['badge', statusBadgeClass]">{{ project.status }}</span>
        </header>

        <!-- Stats -->
        <div class="grid grid-4 mt-4">
          <div class="stat-card">
            <div class="stat-value">{{ project.total_chapters }}</div>
            <div class="stat-label">Chapters</div>
          </div>
          <div class="stat-card">
            <div class="stat-value">{{ project.total_blocks.toLocaleString() }}</div>
            <div class="stat-label">Blocks</div>
          </div>
          <div class="stat-card">
            <div class="stat-value">{{ project.total_characters.toLocaleString() }}</div>
            <div class="stat-label">Characters</div>
          </div>
          <div class="stat-card">
            <div class="stat-value">${{ project.actual_cost.toFixed(2) || '0.00' }}</div>
            <div class="stat-label">Cost</div>
          </div>
        </div>

        <!-- Navigation Tabs -->
        <nav class="tabs mt-6">
          <router-link 
            :to="`/project/${project.id}`"
            class="tab"
            :class="{ active: $route.name === 'ProjectOverview' }"
          >
            Overview
          </router-link>
          <router-link 
            :to="`/project/${project.id}/glossary`"
            class="tab"
            :class="{ active: $route.name === 'Glossary' }"
          >
            Glossary
          </router-link>
          <router-link 
            :to="`/project/${project.id}/style`"
            class="tab"
            :class="{ active: $route.name === 'StyleGuide' }"
          >
            Style Guide
          </router-link>
          <router-link 
            :to="`/project/${project.id}/translate`"
            class="tab"
            :class="{ active: $route.name === 'Translate' }"
          >
            Translate
          </router-link>
          <router-link 
            :to="`/project/${project.id}/preview`"
            class="tab"
            :class="{ active: $route.name === 'Preview' }"
          >
            Preview
          </router-link>
          <router-link 
            :to="`/project/${project.id}/export`"
            class="tab"
            :class="{ active: $route.name === 'Export' }"
          >
            Export
          </router-link>
        </nav>

        <!-- Child View -->
        <router-view :project="project" @refresh="loadProject" />
      </div>

      <!-- Error -->
      <div v-else class="text-center mt-6">
        <p class="text-error">Project not found</p>
        <router-link to="/" class="btn btn-secondary mt-4">Go Home</router-link>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, watch } from 'vue'
import { useRoute } from 'vue-router'
import { useProjectStore } from '../stores/project'

const route = useRoute()
const projectStore = useProjectStore()

const loading = ref(true)
const project = computed(() => projectStore.currentProject)

const statusBadgeClass = computed(() => {
  const map = {
    created: 'badge-info',
    parsing: 'badge-warning',
    parsed: 'badge-info',
    translating: 'badge-warning',
    translated: 'badge-success',
    completed: 'badge-success',
    failed: 'badge-error'
  }
  return map[project.value?.status] || 'badge-info'
})

async function loadProject() {
  loading.value = true
  try {
    await projectStore.fetchProject(route.params.id)
  } catch (e) {
    console.error('Failed to load project:', e)
  } finally {
    loading.value = false
  }
}

// Load on mount and route change
watch(() => route.params.id, loadProject, { immediate: true })
</script>

<style scoped>
.project-header {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
}

.back-link {
  font-size: 0.9rem;
  color: var(--text-muted);
}

.back-link:hover {
  color: var(--primary-light);
}

.stat-card {
  background: var(--bg-card);
  border: 1px solid var(--border);
  border-radius: var(--radius-md);
  padding: 20px;
  text-align: center;
}

.stat-value {
  font-size: 1.75rem;
  font-weight: 600;
  color: var(--primary-light);
}

.stat-label {
  font-size: 0.85rem;
  color: var(--text-muted);
  margin-top: 4px;
}
</style>
