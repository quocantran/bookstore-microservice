import axios from 'axios';

const api = axios.create({ timeout: 10000 });

api.interceptors.response.use(
  (r) => r,
  (error) => {
    const message = error.response?.data?.message || error.message || 'An error occurred';
    return Promise.reject(new Error(message));
  }
);

// ── Auth ──
export const authApi = {
  loginPatient: (email) => api.post('/api/patients/login', { email }).then(r => r.data),
  loginDoctor: (email) => api.post('/api/doctors/login', { email }).then(r => r.data),
};

// ── Patient ──
export const patientApi = {
  getAll: (includeInactive = false) =>
    api.get(`/api/patients${includeInactive ? '?include_inactive=true' : ''}`).then(r => r.data),
  getById: (id) => api.get(`/api/patients/${id}`).then(r => r.data),
  create: (data) => api.post('/api/patients', data).then(r => r.data),
  update: (id, data) => api.put(`/api/patients/${id}`, data).then(r => r.data),
  delete: (id) => api.delete(`/api/patients/${id}`).then(r => r.data),
};

// ── Doctor ──
export const doctorApi = {
  getAll: () => api.get('/api/doctors').then(r => r.data),
  getById: (id) => api.get(`/api/doctors/${id}`).then(r => r.data),
  create: (data) => api.post('/api/doctors', data).then(r => r.data),
  update: (id, data) => api.put(`/api/doctors/${id}`, data).then(r => r.data),
  getAvailability: (id, date) => {
    const params = date ? `?date=${date}` : '';
    return api.get(`/api/doctors/${id}/availability${params}`).then(r => r.data);
  },
};

// ── Appointment ──
export const appointmentApi = {
  getAll: (filters = {}) => {
    const p = new URLSearchParams();
    if (filters.patient_id) p.append('patient_id', filters.patient_id);
    if (filters.doctor_id) p.append('doctor_id', filters.doctor_id);
    if (filters.status) p.append('status', filters.status);
    const q = p.toString();
    return api.get(`/api/appointments${q ? '?' + q : ''}`).then(r => r.data);
  },
  getById: (id) => api.get(`/api/appointments/${id}`).then(r => r.data),
  create: (data) => api.post('/api/appointments', data).then(r => r.data),
  update: (id, data) => api.put(`/api/appointments/${id}`, data).then(r => r.data),
  cancel: (id) => api.delete(`/api/appointments/${id}`).then(r => r.data),
  confirm: (id, data = {}) => api.post(`/api/appointments/${id}/confirm`, data).then(r => r.data),
  complete: (id, data = {}) => api.post(`/api/appointments/${id}/complete`, data).then(r => r.data),
};
