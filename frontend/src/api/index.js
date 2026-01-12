import axios from 'axios'

const api = axios.create({
    baseURL: '/',
    timeout: 30000,
    headers: {
        'Content-Type': 'application/json'
    }
})

// Response interceptor for error handling
api.interceptors.response.use(
    response => response,
    error => {
        const message = error.response?.data?.detail || error.message
        console.error('API Error:', message)
        return Promise.reject(new Error(message))
    }
)

export default api
