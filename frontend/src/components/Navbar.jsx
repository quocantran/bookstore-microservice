import { Link, useLocation, useNavigate } from 'react-router-dom';
import { FiShoppingCart, FiUser, FiLogOut, FiPackage, FiSettings, FiHome, FiGrid } from 'react-icons/fi';
import { useAuth } from '../contexts/AuthContext';
import { useCart } from '../contexts/CartContext';

export default function Navbar() {
  const { user, role, isAuthenticated, isStaff, logout } = useAuth();
  const { cartCount } = useCart();   // Read from cache, no API call
  const location = useLocation();
  const navigate = useNavigate();

  const handleLogout = () => {
    logout();
    navigate('/');
  };

  const isActive = (path) => location.pathname === path ? 'active' : '';

  return (
    <nav className="navbar">
      <div className="navbar-inner">
        <Link to="/" className="navbar-brand">🛒 ShopVN</Link>

        <ul className="navbar-nav">
          {role !== 'STAFF' && role !== 'SENIOR_STAFF' && role !== 'ADMIN' && (
            <>
              <li><Link to="/" className={isActive('/')}><FiHome size={16} /> Trang chủ</Link></li>
              <li><Link to="/products" className={isActive('/products')}><FiGrid size={16} /> Sản phẩm</Link></li>
            </>
          )}

          {isAuthenticated ? (
            <>
              {role === 'CUSTOMER' && (
                <>
                  <li>
                    <Link to="/cart" className={isActive('/cart')}>
                      <FiShoppingCart size={16} /> Giỏ hàng
                      {cartCount > 0 && <span className="navbar-cart-badge">{cartCount}</span>}
                    </Link>
                  </li>
                  <li><Link to="/orders" className={isActive('/orders')}><FiPackage size={16} /> Đơn hàng</Link></li>
                </>
              )}

              {isStaff && (
                <li><Link to="/admin" className={location.pathname.startsWith('/admin') ? 'active' : ''}>
                  <FiSettings size={16} /> Quản lý
                </Link></li>
              )}

              <li><Link to="/profile" className={isActive('/profile')}><FiUser size={16} /> {user?.name || 'Profile'}</Link></li>
              <li><button onClick={handleLogout}><FiLogOut size={16} /> Đăng xuất</button></li>
            </>
          ) : (
            <>
              <li><Link to="/login" className={isActive('/login')}>Đăng nhập</Link></li>
              <li><Link to="/register" className={`btn btn-primary btn-sm ${isActive('/register')}`}>Đăng ký</Link></li>
            </>
          )}
        </ul>
      </div>
    </nav>
  );
}
