import { useState } from 'react';
import { Link } from 'react-router-dom';
import { FiShoppingCart, FiAlertTriangle } from 'react-icons/fi';
import { cartAPI } from '../api';
import { useAuth } from '../contexts/AuthContext';
import { useCart } from '../contexts/CartContext';
import toast from 'react-hot-toast';

const DOMAIN_ICONS = { BOOK: '📚', ELECTRONICS: '💻', FASHION: '👗' };
const DOMAIN_BADGE = { BOOK: 'badge-book', ELECTRONICS: 'badge-electronics', FASHION: 'badge-fashion' };

export default function ProductCard({ product }) {
  const { isAuthenticated, role } = useAuth();
  const { cartCount, setCartCount } = useCart();
  const [imgError, setImgError] = useState(false);
  const domain = product.domain || 'BOOK';
  const icon = DOMAIN_ICONS[domain] || '📦';
  const price = Number(product.price || 0);

  const handleAddToCart = async (e) => {
    e.preventDefault();
    if (!isAuthenticated || role !== 'CUSTOMER') {
      toast.error('Vui lòng đăng nhập để mua hàng');
      return;
    }
    try {
      await cartAPI.addItem(product.id);
      setCartCount(cartCount + 1);   // Update badge count immediately
      toast.success('Đã thêm vào giỏ hàng!');
    } catch {
      toast.error('Thêm vào giỏ hàng thất bại');
    }
  };

  return (
    <Link to={`/products/${product.id}`} className="card product-card">
      <div className="product-image">
        {product.image_url && !imgError ? (
          <img src={product.image_url} alt={product.name} onError={() => setImgError(true)} />
        ) : (
          <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: '6px' }}>
            {product.image_url && imgError ? (
              <>
                <FiAlertTriangle size={32} color="rgba(255,255,255,0.2)" />
                <span style={{ fontSize: '0.7rem', color: 'var(--text-muted)' }}>Không tải được ảnh</span>
              </>
            ) : (
              <span>{icon}</span>
            )}
          </div>
        )}
      </div>
      <div className="product-info">
        <span className={`badge ${DOMAIN_BADGE[domain]}`}>{domain}</span>
        <h3 className="product-name">{product.name}</h3>
        <p className="product-category">{product.category_name}</p>
        <div className="product-price">{price.toLocaleString('vi-VN')}₫</div>
        <div className="product-actions">
          <button className="btn btn-primary btn-sm" style={{ flex: 1 }} onClick={handleAddToCart}>
            <FiShoppingCart size={14} /> Mua ngay
          </button>
        </div>
      </div>
    </Link>
  );
}
