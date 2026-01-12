import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import api from '../api'

export const useProjectStore = defineStore('project', () => {
    // State
    const projects = ref([])
    const currentProject = ref(null)
    const loading = ref(false)
    const error = ref(null)

    // Getters
    const projectCount = computed(() => projects.value.length)

    // Actions
    async function fetchProjects(page = 1, pageSize = 20) {
        loading.value = true
        error.value = null
        try {
            const response = await api.get('/api/projects', {
                params: { page, page_size: pageSize }
            })
            projects.value = response.data.items
            return response.data
        } catch (e) {
            error.value = e.message
            throw e
        } finally {
            loading.value = false
        }
    }

    async function fetchProject(id) {
        loading.value = true
        error.value = null
        try {
            const response = await api.get(`/api/projects/${id}`)
            currentProject.value = response.data
            return response.data
        } catch (e) {
            error.value = e.message
            throw e
        } finally {
            loading.value = false
        }
    }

    async function createProject(formData) {
        loading.value = true
        error.value = null
        try {
            const response = await api.post('/api/projects', formData, {
                headers: { 'Content-Type': 'multipart/form-data' }
            })
            projects.value.unshift(response.data)
            return response.data
        } catch (e) {
            error.value = e.message
            throw e
        } finally {
            loading.value = false
        }
    }

    async function deleteProject(id) {
        loading.value = true
        try {
            await api.delete(`/api/projects/${id}`)
            projects.value = projects.value.filter(p => p.id !== id)
            if (currentProject.value?.id === id) {
                currentProject.value = null
            }
        } finally {
            loading.value = false
        }
    }

    async function parseProject(id) {
        const response = await api.post(`/api/projects/${id}/parse`)
        await fetchProject(id)
        return response.data
    }

    async function startTranslation(id, options = {}) {
        const response = await api.post(`/api/projects/${id}/translate`, options)
        await fetchProject(id)
        return response.data
    }

    async function getCostEstimate(id) {
        const response = await api.get(`/api/projects/${id}/estimate`)
        return response.data
    }

    async function exportProject(id, format = 'html') {
        const response = await api.post(`/api/projects/${id}/export`, { format })
        return response.data
    }

    return {
        projects,
        currentProject,
        loading,
        error,
        projectCount,
        fetchProjects,
        fetchProject,
        createProject,
        deleteProject,
        parseProject,
        startTranslation,
        getCostEstimate,
        exportProject
    }
})
