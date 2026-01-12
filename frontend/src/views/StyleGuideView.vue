<template>
  <div class="style-guide">
    <div class="card">
      <h3 class="card-title mb-4">🎨 Translation Style Guide</h3>
      
      <form @submit.prevent="saveStyle">
        <div class="form-group">
          <label class="form-label">Translation Tone</label>
          <select v-model="style.tone" class="form-select">
            <option value="formal">Formal - Professional, published quality</option>
            <option value="casual">Casual - Conversational, approachable</option>
            <option value="academic">Academic - Scholarly, precise terminology</option>
            <option value="fiction">Fiction - Literary, engaging narrative</option>
            <option value="technical">Technical - Clear, precise documentation</option>
          </select>
        </div>

        <div class="form-group">
          <label class="form-label">Quote Style</label>
          <select v-model="style.quote_style" class="form-select">
            <option value="double">"Double quotes" (American style)</option>
            <option value="single">'Single quotes' (British style)</option>
            <option value="guillemet">«Guillemets» (French style)</option>
          </select>
        </div>

        <div class="form-group">
          <label class="form-label">Custom Instructions</label>
          <textarea 
            v-model="style.custom_instructions" 
            class="form-textarea"
            placeholder="Add any specific instructions for the translator..."
          ></textarea>
        </div>

        <div class="flex justify-end gap-4">
          <button type="submit" class="btn btn-primary" :disabled="saving">
            {{ saving ? 'Saving...' : 'Save Style Guide' }}
          </button>
        </div>
      </form>
    </div>
  </div>
</template>

<script setup>
import { ref, watch } from 'vue'
import api from '../api'

const props = defineProps(['project'])

const saving = ref(false)
const style = ref({
  tone: 'formal',
  quote_style: 'double',
  preferences: {},
  custom_instructions: ''
})

// Load existing style guide
watch(() => props.project.style_guide, (sg) => {
  if (sg) {
    style.value = { ...style.value, ...sg }
  }
}, { immediate: true })

async function saveStyle() {
  saving.value = true
  try {
    await api.put(`/api/projects/${props.project.id}/style`, style.value)
    alert('Style guide saved!')
  } catch (e) {
    alert('Failed to save: ' + e.message)
  } finally {
    saving.value = false
  }
}
</script>
