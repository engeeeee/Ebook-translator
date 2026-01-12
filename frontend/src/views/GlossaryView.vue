<template>
  <div class="glossary">
    <div class="card">
      <div class="card-header">
        <h3 class="card-title">📝 Glossary Terms</h3>
        <button class="btn btn-primary" @click="showAddModal = true">+ Add Term</button>
      </div>
      
      <p class="text-muted mb-4">
        Define custom translations for names, places, and terminology.
      </p>

      <table v-if="terms.length > 0" class="table">
        <thead>
          <tr>
            <th>Source (Chinese)</th>
            <th>Target (English)</th>
            <th>Category</th>
            <th>Actions</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="term in terms" :key="term.id">
            <td>{{ term.source_term }}</td>
            <td>{{ term.target_term }}</td>
            <td><span class="badge badge-info">{{ term.category || 'general' }}</span></td>
            <td>
              <button class="btn btn-icon btn-danger" @click="deleteTerm(term.id)">🗑️</button>
            </td>
          </tr>
        </tbody>
      </table>

      <p v-else class="text-muted text-center">No glossary terms yet.</p>
    </div>

    <!-- Add Term Modal -->
    <div v-if="showAddModal" class="modal-overlay" @click.self="showAddModal = false">
      <div class="modal">
        <div class="modal-header">
          <h3 class="modal-title">Add Glossary Term</h3>
        </div>
        <form @submit.prevent="addTerm">
          <div class="form-group">
            <label class="form-label">Source Term (Chinese)</label>
            <input v-model="newTerm.source_term" class="form-input" required>
          </div>
          <div class="form-group">
            <label class="form-label">Target Term (English)</label>
            <input v-model="newTerm.target_term" class="form-input" required>
          </div>
          <div class="form-group">
            <label class="form-label">Category</label>
            <select v-model="newTerm.category" class="form-select">
              <option value="">General</option>
              <option value="character">Character</option>
              <option value="place">Place</option>
              <option value="organization">Organization</option>
              <option value="term">Terminology</option>
            </select>
          </div>
          <div class="modal-footer">
            <button type="button" class="btn btn-secondary" @click="showAddModal = false">Cancel</button>
            <button type="submit" class="btn btn-primary">Add Term</button>
          </div>
        </form>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed } from 'vue'
import api from '../api'

const props = defineProps(['project'])
const emit = defineEmits(['refresh'])

const showAddModal = ref(false)
const newTerm = ref({ source_term: '', target_term: '', category: '' })
const terms = computed(() => props.project.glossary_terms || [])

async function addTerm() {
  try {
    await api.post(`/api/projects/${props.project.id}/glossary`, newTerm.value)
    newTerm.value = { source_term: '', target_term: '', category: '' }
    showAddModal.value = false
    emit('refresh')
  } catch (e) {
    alert('Failed to add term: ' + e.message)
  }
}

async function deleteTerm(termId) {
  if (!confirm('Delete this term?')) return
  try {
    await api.delete(`/api/projects/${props.project.id}/glossary/${termId}`)
    emit('refresh')
  } catch (e) {
    alert('Failed to delete: ' + e.message)
  }
}
</script>
