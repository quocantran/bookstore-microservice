import { useState, useEffect } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { orderAPI } from '../api';
import { useAuth } from '../contexts/AuthContext';

const STATUS_LABELS = {
  PENDING: { label: 'Chờ xử lý', class: 'badge-warning' },
  APPROVED: { label: 'Đã duyệt', class: 'badge-info' },
  SHIPPING: { label: 'Đang giao hàng', class: 'badge-info' },
  DELIVERED: { label: 'Đã giao đến nơi', class: 'badge-success' },
  PAID: { label: 'Đã thanh toán', class: 'badge-success' },
  CANCELLED: { label: 'Đã hủy', class: 'badge-danger' },
};

export default function Orders() {
  const { isAuthenticated } = useAuth();
  const navigate = useNavigate();
  const [orders, setOrders] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!isAuthenticated) { navigate('/login'); return; }
    orderAPI.list()
      .then(res => setOrders(res.data.orders || []))
      .catch(() => {})
      .finally(() => setLoading(false));
  }, [isAuthenticated]);

  if (loading) return <div className="loading-spinner"><div className="spinner"></div></div>;

  return (
    <div className="container" style={{ paddingTop: '32px', paddingBottom: '60px' }}>
      <h1 className="page-title">Đơn hàng của tôi</h1>

      {orders.length === 0 ? (
        <div className="empty-state">
          <p>Bạn chưa có đơn hàng nào</p>
          <Link to="/products" className="btn btn-primary" style={{ marginTop: '16px' }}>Mua sắm ngay</Link>
        </div>
      ) : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
          {orders.map(order => {
            const st = STATUS_LABELS[order.status] || { label: order.status, class: 'badge-info' };
            return (
              <Link to={`/orders/${order.id}`} key={order.id} className="card card-body" style={{ textDecoration: 'none', color: 'inherit' }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '12px' }}>
                  <div>
                    <span style={{ fontWeight: '700', fontSize: '1.05rem' }}>{order.order_number}</span>
                    <span className={`badge ${st.class}`} style={{ marginLeft: '12px' }}>{st.label}</span>
                  </div>
                  <div style={{ fontWeight: '700', color: 'var(--accent-secondary)' }}>
                    {Number(order.total_amount).toLocaleString('vi-VN')}₫
                  </div>
                </div>
                <div style={{ color: 'var(--text-muted)', fontSize: '0.85rem', marginTop: '8px' }}>
                  {new Date(order.created_at).toLocaleDateString('vi-VN')} · {(order.items || []).length} sản phẩm · {order.payment_method}
                </div>
              </Link>
            );
          })}
        </div>
      )}
    </div>
  );
}
