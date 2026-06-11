import axios from 'axios';

const API_BASE = '/api';

const api = axios.create({
  baseURL: API_BASE,
  headers: { 'Content-Type': 'application/json' },
});

// Attach JWT token to every request
api.interceptors.request.use((config) => {
  const token = localStorage.getItem('access_token');
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

// Auto-refresh token on 401
api.interceptors.response.use(
  (response) => response,
  async (error) => {
    if (error.response?.status === 401) {
      const refreshToken = localStorage.getItem('refresh_token');
      if (refreshToken) {
        try {
          const res = await axios.post(`${API_BASE}/auth/refresh/`, { refresh_token: refreshToken });
          if (res.data.access_token) {
            localStorage.setItem('access_token', res.data.access_token);
            error.config.headers.Authorization = `Bearer ${res.data.access_token}`;
            return api(error.config);
          }
        } catch {
          localStorage.clear();
          window.location.href = '/login';
        }
      }
    }
    return Promise.reject(error);
  }
);

// Auth
export const authAPI = {
  register: (data) => api.post('/auth/register/', data),
  login: (data) => api.post('/auth/login/', data),
  staffLogin: (data) => api.post('/auth/staff-login/', data),
  me: () => api.get('/auth/me/'),
  refresh: (token) => api.post('/auth/refresh/', { refresh_token: token }),
};

// Products
export const productAPI = {
  list: (params) => api.get('/products/', { params }),
  detail: (id) => api.get(`/products/${id}/`),
  create: (data) => api.post('/products/', data),
  update: (id, data) => api.put(`/products/${id}/`, data),
  delete: (id) => api.delete(`/products/${id}/`),
  reviews: (id) => api.get(`/products/${id}/reviews/`),
  writeReview: (id, data) => api.post(`/products/${id}/reviews/`, data),
};

// Categories
export const categoryAPI = {
  list: (params) => api.get('/categories/', { params }),
  create: (data) => api.post('/categories/', data),
  update: (id, data) => api.put(`/categories/${id}/`, data),
  delete: (id) => api.delete(`/categories/${id}/`),
};

// Cart
export const cartAPI = {
  get: () => api.get('/cart/'),
  addItem: (productId, quantity = 1) => api.post('/cart/', { product_id: productId, quantity }),
  updateItem: (itemId, quantity) => api.put(`/cart/${itemId}/`, { quantity }),
  removeItem: (itemId) => api.delete(`/cart/${itemId}/`),
};

// Orders
export const orderAPI = {
  list: () => api.get('/orders/'),
  detail: (id) => api.get(`/orders/${id}/`),
  create: (data) => api.post('/orders/', data),
  updateStatus: (id, status) => api.put(`/orders/${id}/`, { status }),
};

// Profile
export const profileAPI = {
  get: () => api.get('/profile/'),
  update: (data) => api.put('/profile/', data),
  listAddresses: () => api.get('/addresses/'),
  createAddress: (data) => api.post('/addresses/', data),
  deleteAddress: (id) => api.delete(`/addresses/${id}/`),
  setDefaultAddress: (id) => api.post(`/addresses/${id}/`),
};

// Shipping
export const shippingAPI = {
  methods: () => api.get('/shipping-methods/'),
  track: (tracking) => api.get('/track/', { params: { tracking } }),
};

// Admin
export const adminAPI = {
  customers: () => api.get('/admin/customers/'),
  customerDetail: (id) => api.get(`/admin/customers/${id}/`),
  staffList: () => api.get('/admin/staff/'),
  staffCreate: (data) => api.post('/admin/staff/', data),
  staffDetail: (id) => api.get(`/admin/staff/${id}/`),
  staffDelete: (id) => api.delete(`/admin/staff/${id}/`),
};

// Payments
export const paymentAPI = {
  getByOrder: (orderId) => api.get(`/payments/order/${orderId}/`),
  create: (orderId, customerId, amount) => api.post('/payments/', { order_id: orderId, customer_id: customerId, amount }),
  confirm: (paymentId) => api.put(`/payments/${paymentId}/confirm/`),
  fail: (paymentId) => api.put(`/payments/${paymentId}/fail/`),
};

// Recommendations
export const recommendationAPI = {
  popular: (params) => api.get('/recommendations/popular/', { params }),
  customer: (customerId, params) => api.get(`/recommendations/customer/${customerId}/`, { params }),
  similar: (productId, params) => api.get(`/recommendations/products/${productId}/similar/`, { params }),
  recordView: (productId) => api.post('/recommendations/record-view/', { product_id: productId }),
};

export const aiAPI = {
  chatbot: (data) => api.post('/ai/chatbot/', data),
  chatHistory: (sessionId) => api.get(`/ai/chatbot/history/${sessionId}/`),
  userSession: () => api.get('/ai/chatbot/session/'),
};

export default api;
