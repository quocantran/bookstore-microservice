import { useState, useEffect, useRef } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { cartAPI } from '../api';
import { useAuth } from '../contexts/AuthContext';
import { useCart } from '../contexts/CartContext';
import toast from 'react-hot-toast';
import { FiTrash2, FiShoppingBag } from 'react-icons/fi';

export default function Cart() {
  const { isAuthenticated, loading: authLoading } = useAuth();
  const { setCartCount } = useCart();
  const [cart, setCart] = useState(null);
  const [loading, setLoading] = useState(true);
  const navigate = useNavigate();
  const fetchedRef = useRef(false);

  const fetchCart = () => {
    setLoading(true);
    fetchedRef.current = true;
    cartAPI.get()
      .then(res => {
        const data = res.data.cart || {};
        setCart(data);
        // total_quantity = tong so luong, total_items = so loai san pham
        setCartCount(data.total_quantity ?? data.total_items ?? 0);
      })
      .catch(() => setCart({}))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    if (authLoading) return;               // Wait for auth resolution
    if (!isAuthenticated) { navigate('/login'); return; }
    if (!fetchedRef.current) fetchCart();  // Fetch only once
  }, [authLoading, isAuthenticated]);

  const handleUpdateQty = async (itemId, qty) => {
    if (qty < 1) return;
    try {
      await cartAPI.updateItem(itemId, qty);
      fetchCart();
    } catch { toast.error('Cập nhật thất bại'); }
  };

  const handleRemove = async (itemId) => {
    try {
      await cartAPI.removeItem(itemId);
      toast.success('Đã xóa sản phẩm');
      fetchCart();
    } catch { toast.error('Xóa thất bại'); }
  };

  if (loading) return <div className="loading-spinner"><div className="spinner"></div></div>;

  const items = cart?.items || [];
  const total = cart?.total_amount || 0;

  return (
    <div className="container" style={{ paddingTop: '32px', paddingBottom: '60px' }}>
      <div className="page-header">
        <h1 className="page-title">Giỏ hàng</h1>
        <p className="page-subtitle">{items.length} sản phẩm trong giỏ</p>
      </div>

      {items.length === 0 ? (
        <div className="empty-state">
          <FiShoppingBag size={48} />
          <p style={{ marginTop: '16px' }}>Giỏ hàng trống</p>
          <Link to="/products" className="btn btn-primary" style={{ marginTop: '16px' }}>Mua sắm ngay</Link>
        </div>
      ) : (
        <div style={{ display: 'grid', gridTemplateColumns: '2fr 1fr', gap: '32px' }}>
          {/* Items */}
          <div className="card">
            {items.map(item => (
              <div key={item.id} className="cart-item">
                <div className="cart-item-image">📦</div>
                <div className="cart-item-info">
                  <div className="cart-item-name">{item.product_name || item.book_title || 'Sản phẩm'}</div>
                  <div className="cart-item-price">
                    {Number(item.product_price || item.book_price || 0).toLocaleString('vi-VN')}₫
                  </div>
                </div>
                <div className="cart-quantity">
                  <button onClick={() => handleUpdateQty(item.id, item.quantity - 1)}>−</button>
                  <span style={{ fontWeight: '600' }}>{item.quantity}</span>
                  <button onClick={() => handleUpdateQty(item.id, item.quantity + 1)}>+</button>
                </div>
                <div style={{ fontWeight: '700', minWidth: '100px', textAlign: 'right' }}>
                  {Number(item.subtotal || 0).toLocaleString('vi-VN')}₫
                </div>
                <button onClick={() => handleRemove(item.id)} style={{ background: 'none', border: 'none', color: 'var(--danger)', cursor: 'pointer' }}>
                  <FiTrash2 size={18} />
                </button>
              </div>
            ))}
          </div>

          {/* Summary */}
          <div className="card card-body order-summary">
            <h3 style={{ marginBottom: '20px' }}>Tóm tắt đơn hàng</h3>
            <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '12px' }}>
              <span style={{ color: 'var(--text-muted)' }}>Tạm tính</span>
              <span>{Number(total).toLocaleString('vi-VN')}₫</span>
            </div>
            <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '24px' }}>
              <span style={{ color: 'var(--text-muted)' }}>Phí vận chuyển</span>
              <span>Tính khi checkout</span>
            </div>
            <div style={{ borderTop: '1px solid var(--border-color)', paddingTop: '16px', display: 'flex', justifyContent: 'space-between' }}>
              <span style={{ fontWeight: '700', fontSize: '1.1rem' }}>Tổng cộng</span>
              <span style={{ fontWeight: '800', fontSize: '1.3rem', color: 'var(--accent-secondary)' }}>
                {Number(total).toLocaleString('vi-VN')}₫
              </span>
            </div>
            <Link to="/checkout" className="btn btn-primary btn-lg" style={{ width: '100%', marginTop: '20px' }}>
              Thanh toán
            </Link>
          </div>
        </div>
      )}
    </div>
  );
}
