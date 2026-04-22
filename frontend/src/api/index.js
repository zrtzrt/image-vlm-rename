import axios from 'axios'

const api = axios.create({
  baseURL: '/api',
  timeout: 120000,
})

api.interceptors.request.use((config) => {
  const token = localStorage.getItem('token')
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

api.interceptors.response.use(
  (res) => res,
  (err) => {
    if (err.response?.status === 401) {
      localStorage.removeItem('token')
      localStorage.removeItem('user')
      window.location.href = '/login'
    }
    return Promise.reject(err)
  }
)

// Auth
export const authApi = {
  login: (data) => api.post('/auth/login', data),
  profile: () => api.get('/auth/profile'),
  changePassword: (data) => api.post('/auth/change-password', data),
}

// Tasks
export const taskApi = {
  create: (formData) => api.post('/tasks', formData, { headers: { 'Content-Type': 'multipart/form-data' } }),
  list: (page = 1, perPage = 10) => api.get('/tasks', { params: { page, per_page: perPage } }),
  get: (id) => api.get(`/tasks/${id}`),
  recognize: (id) => api.post(`/tasks/${id}/recognize`),
  updateImage: (taskId, imageId, data) => api.put(`/tasks/${taskId}/images/${imageId}`, data),
  download: (id) => api.get(`/tasks/${id}/download`, { responseType: 'blob' }),
  delete: (id) => api.delete(`/tasks/${id}`),
  history: (page = 1, perPage = 20) => api.get('/tasks/history', { params: { page, per_page: perPage } }),
  myUsage: () => api.get('/tasks/usage'),
  imageUrl: (filePath) => `/api/tasks/images/${filePath}`,
}

// Settings
export const settingsApi = {
  getFormat: () => api.get('/settings/format'),
  setFormat: (format_template) => api.put('/settings/format', { format_template }),
}

// Admin
export const adminApi = {
  listUsers: () => api.get('/admin/users'),
  createUser: (data) => api.post('/admin/users', data),
  updateUserRole: (userId, role) => api.put(`/admin/users/${userId}/role`, { role }),
  resetUserPassword: (userId, newPassword) => api.post(`/admin/users/${userId}/reset-password`, { new_password: newPassword }),
  deleteUser: (userId) => api.delete(`/admin/users/${userId}`),
  globalUsage: () => api.get('/admin/usage'),
  allLogs: (page = 1, perPage = 20) => api.get('/admin/logs', { params: { page, per_page: perPage } }),
}

export default api
