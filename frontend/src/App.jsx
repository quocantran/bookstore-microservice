import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { Toaster } from 'react-hot-toast';
import { useEffect } from 'react';
import { AuthProvider, useAuth } from './contexts/AuthContext';
import { CartProvider, useCart } from './contexts/CartContext';
import Navbar from './components/Navbar';
import Footer from './components/Footer';
import ChatbotWidget from './components/ChatbotWidget';
import Home from './pages/Home';
import Products from './pages/Products';
import ProductDetail from './pages/ProductDetail';
import Login from './pages/Login';
import Register from './pages/Register';
import Cart from './pages/Cart';
import Checkout from './pages/Checkout';
import Orders from './pages/Orders';
import OrderDetail from './pages/OrderDetail';
import Profile from './pages/Profile';
import AdminDashboard, {
  AdminOverview,
  AdminProducts,
  AdminOrders,
  AdminCustomers,
  AdminCategories,
} from './pages/admin/Dashboard';
import AdminOrderDetail from './pages/admin/AdminOrderDetail';
import AdminProductDetail from './pages/admin/AdminProductDetail';
import AdminInvoices from './pages/admin/AdminInvoices';
import AdminCustomerDetail from './pages/admin/AdminCustomerDetail';
import AdminStaff from './pages/admin/AdminStaff';
import AdminStaffDetail from './pages/admin/AdminStaffDetail';


/** Wires cart callbacks into AuthContext once both contexts are mounted */
function CartAuthBridge() {
  const { registerCartCallbacks, isAuthenticated, role, loading } = useAuth();
  const { initCartCount, clearCartCount } = useCart();

  // Register login/logout hooks into AuthContext
  useEffect(() => {
    registerCartCallbacks(initCartCount, clearCartCount);
  }, [registerCartCallbacks, initCartCount, clearCartCount]);

  // On first load (page refresh) — if already logged in as customer,
  // fetch cart count once after auth resolves
  useEffect(() => {
    if (!loading && isAuthenticated && role === 'CUSTOMER') {
      initCartCount();
    }
    if (!loading && !isAuthenticated) {
      clearCartCount();
    }
  }, [loading]); // only run once when loading flips to false

  return null;
}


/** Only CUSTOMER can access — staff/admin get redirected to /admin */
function CustomerRoute({ children }) {
  const { isAuthenticated, role, loading } = useAuth();
  if (loading) return null;
  if (!isAuthenticated) return <Navigate to="/login" replace />;
  if (role !== 'CUSTOMER') return <Navigate to="/admin" replace />;
  return children;
}

/** Only STAFF / ADMIN can access — others get redirected to /login */
function StaffRoute({ children }) {
  const { isAuthenticated, role, loading } = useAuth();
  if (loading) return null;
  if (!isAuthenticated) return <Navigate to="/login" replace />;
  if (role !== 'STAFF' && role !== 'SENIOR_STAFF' && role !== 'ADMIN') return <Navigate to="/" replace />;
  return children;
}

/** Requires login only — any role can access (used for /profile) */
function AuthRoute({ children }) {
  const { isAuthenticated, loading } = useAuth();
  if (loading) return null;
  if (!isAuthenticated) return <Navigate to="/login" replace />;
  return children;
}

/** Customer-facing public pages — staff/admin are redirected to /admin */
function PublicRoute({ children }) {
  const { role, loading } = useAuth();
  if (loading) return null;
  if (role === 'STAFF' || role === 'SENIOR_STAFF' || role === 'ADMIN') return <Navigate to="/admin" replace />;
  return children;
}
/** Block route rendering until auth/me resolves */
function AppRoutes() {
  const { loading } = useAuth();

  if (loading) {
    return (
      <div style={{
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        minHeight: 'calc(100vh - 64px - 120px)',
        flexDirection: 'column',
        gap: '16px',
      }}>
        <div className="spinner" />
        <p style={{ color: 'var(--text-muted)', fontSize: '0.95rem' }}>Đang tải...</p>
      </div>
    );
  }

  return (
    <Routes>
      {/* Public — staff/admin redirected to /admin */}
      <Route path="/" element={<PublicRoute><Home /></PublicRoute>} />
      <Route path="/products" element={<PublicRoute><Products /></PublicRoute>} />
      <Route path="/products/:id" element={<PublicRoute><ProductDetail /></PublicRoute>} />
      <Route path="/login" element={<Login />} />
      <Route path="/register" element={<Register />} />

      {/* Customer only */}
      <Route path="/cart" element={<CustomerRoute><Cart /></CustomerRoute>} />
      <Route path="/checkout" element={<CustomerRoute><Checkout /></CustomerRoute>} />
      <Route path="/orders" element={<CustomerRoute><Orders /></CustomerRoute>} />
      <Route path="/orders/:id" element={<CustomerRoute><OrderDetail /></CustomerRoute>} />
      <Route path="/profile" element={<AuthRoute><Profile /></AuthRoute>} />

      {/* Staff / Admin only */}
      <Route path="/admin" element={<AdminDashboard />}>
        <Route index element={<AdminOverview />} />
        <Route path="products" element={<AdminProducts />} />
        <Route path="products/:id" element={<AdminProductDetail />} />
        <Route path="orders" element={<AdminOrders />} />
        <Route path="orders/:id" element={<AdminOrderDetail />} />
        <Route path="invoices" element={<AdminInvoices />} />
        <Route path="categories" element={<AdminCategories />} />
        <Route path="customers" element={<AdminCustomers />} />
        <Route path="customers/:id" element={<AdminCustomerDetail />} />
        <Route path="staff" element={<AdminStaff />} />
        <Route path="staff/:id" element={<AdminStaffDetail />} />
      </Route>

      {/* 404 */}
      <Route path="*" element={
        <div className="container" style={{ textAlign: 'center', paddingTop: '80px' }}>
          <h1 style={{ fontSize: '4rem', fontWeight: '800', background: 'var(--accent-gradient)', WebkitBackgroundClip: 'text', WebkitTextFillColor: 'transparent' }}>404</h1>
          <p style={{ color: 'var(--text-muted)', marginTop: '16px' }}>Trang không tồn tại</p>
        </div>
      } />
    </Routes>
  );
}

function ChatbotAccess() {
  const { loading, role } = useAuth();
  if (loading) return null;
  // Ẩn chatbot đối với nhân viên & admin, luôn hiển thị cho khách và khách hàng thông thường
  if (role === 'STAFF' || role === 'SENIOR_STAFF' || role === 'ADMIN') return null;
  return <ChatbotWidget />;
}


function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <CartProvider>
          <CartAuthBridge />
          <Navbar />
          <main style={{ minHeight: 'calc(100vh - 64px - 120px)' }}>
            <AppRoutes />
          </main>
          <Footer />
          <Toaster position="top-right" toastOptions={{
            style: {
              background: '#1a1a2e',
              color: '#e8e8f0',
              border: '1px solid rgba(255,255,255,0.06)',
            },
          }} />
          <ChatbotAccess />
        </CartProvider>
      </AuthProvider>
    </BrowserRouter>
  );
}

export default App;
