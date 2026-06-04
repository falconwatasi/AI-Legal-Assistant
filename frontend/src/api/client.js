import axios from 'axios'

const api = axios.create({
  baseURL: '/api',
  timeout: 120000,
  headers: { 'Content-Type': 'application/json' },
})

api.interceptors.response.use(
  res => res,
  err => {
    const msg = err.response?.data?.message || err.response?.data?.detail || err.message
    return Promise.reject(new Error(msg))
  }
)

export const documentsApi = {
  upload:  (file) => {
    const fd = new FormData()
    fd.append('file', file)
    return api.post('/documents/upload', fd, { headers: { 'Content-Type': 'multipart/form-data' } })
  },
  list:    () => api.get('/documents'),
  get:     (id) => api.get(`/documents/${id}`),
  delete:  (id) => api.delete(`/documents/${id}`),
}

export const draftsApi = {
  generate: (body) => api.post('/drafts/generate', body),
  list:     () => api.get('/drafts'),
  get:      (id) => api.get(`/drafts/${id}`),
}

export const editsApi = {
  submit:   (body) => api.post('/edits/submit', body),
  patterns: () => api.get('/edits/patterns'),
  metrics:  () => api.get('/edits/metrics'),
  deletePattern: (id) => api.delete(`/edits/patterns/${id}`),
}

export const jobsApi = {
  get: (id) => api.get(`/jobs/${id}`),
  list: () => api.get('/jobs'),
}

export const healthApi = {
  check: () => api.get('/health'),
}

export default api
