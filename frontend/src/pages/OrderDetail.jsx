import { useState, useEffect } from 'react';
import { useParams, Link } from 'react-router-dom';
import { orderAPI, shippingAPI, paymentAPI } from '../api';
import { useAuth } from '../contexts/AuthContext';
import { FiArrowLeft, FiPackage, FiTruck, FiCreditCard, FiXCircle } from 'react-icons/fi';
import toast from 'react-hot-toast';

const STATUS_LABELS = {
  PENDING: { label: 'Chờ xử lý', class: 'badge-warning' },
  APPROVED: { label: 'Đã duyệt', class: 'badge-info' },
  SHIPPING: { label: 'Đang giao hàng', class: 'badge-info' },
  DELIVERED: { label: 'Đã giao đến nơi', class: 'badge-success' },
  PAID: { label: 'Đã thanh toán', class: 'badge-success' },
  CANCELLED: { label: 'Đã hủy', class: 'badge-danger' },
};

export default function OrderDetail() {
  const { id } = useParams();
  const { isAuthenticated } = useAuth();
  const [order, setOrder] = useState(null);
  const [payment, setPayment] = useState(null);
  const [shipment, setShipment] = useState(null);
  const [loading, setLoading] = useState(true);
  const [actionLoading, setActionLoading] = useState(false);

  const fetchOrder = () => {
    setLoading(true);
    orderAPI.detail(id)
      .then(res => {
        const o = res.data.order || res.data;
        setOrder(o);
        // Fetch payment for this order
        paymentAPI.getByOrder(o.id)
          .then(pRes => setPayment(pRes.data.payment))
          .catch(() => setPayment(null));
        // Fetch shipment tracking
        if (o.tracking_number) {
          shippingAPI.track(o.tracking_number)
            .then(sRes => setShipment(sRes.data.shipment))
            .catch(() => { });
        }
      })
      .catch(() => { })
      .finally(() => setLoading(false));
  };

  useEffect(() => { fetchOrder(); }, [id]);

  const handleConfirmPayment = async () => {
    setActionLoading(true);
    try {
      let paymentId = payment?.id;

      // If no payment record yet (legacy order), create one first
      if (!paymentId) {
        const createRes = await paymentAPI.create(order.id, order.customer_id, order.total_amount);
        paymentId = createRes.data.payment?.id;
      }

      await paymentAPI.confirm(paymentId);
      toast.success('Thanh toán thành công!');
      fetchOrder();
    } catch {
      toast.error('Thanh toán thất bại');
    } finally {
      setActionLoading(false);
    }
  };

  const handleCancelPayment = async () => {
    setActionLoading(true);
    try {
      let paymentId = payment?.id;

      // If no payment record yet (legacy order), create one first
      if (!paymentId) {
        const createRes = await paymentAPI.create(order.id, order.customer_id, order.total_amount);
        paymentId = createRes.data.payment?.id;
      }

      await paymentAPI.fail(paymentId);
      toast.success('Đã hủy thanh toán');
      fetchOrder();
    } catch {
      toast.error('Hủy thất bại');
    } finally {
      setActionLoading(false);
    }
  };

  if (loading) return <div className="loading-spinner"><div className="spinner"></div></div>;
  if (!order) return (
    <div className="container" style={{ paddingTop: '60px' }}>
      <div className="empty-state"><p>Đơn hàng không tồn tại</p></div>
    </div>
  );

  const st = STATUS_LABELS[order.status] || { label: order.status, class: 'badge-info' };
  const items = order.items || [];
  // Show payment actions when DELIVERED and payment is PENDING or not yet created
  const showPaymentActions = order.status === 'DELIVERED' &&
    (!payment || payment.status === 'PENDING');

  return (
    <div className="container" style={{ paddingTop: '32px', paddingBottom: '60px' }}>
      <Link to="/orders" style={{ display: 'inline-flex', alignItems: 'center', gap: '6px', marginBottom: '24px', color: 'var(--text-secondary)' }}>
        <FiArrowLeft /> Quay lại danh sách
      </Link>

      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '24px', flexWrap: 'wrap', gap: '12px' }}>
        <div>
          <h1 style={{ fontSize: '1.6rem', fontWeight: '800' }}>
            <FiPackage style={{ marginRight: '8px' }} />
            {order.order_number || `Đơn hàng #${order.id}`}
          </h1>
          <p style={{ color: 'var(--text-muted)', marginTop: '4px' }}>
            Ngày tạo: {new Date(order.created_at).toLocaleString('vi-VN')}
          </p>
        </div>
        <span className={`badge ${st.class}`} style={{ fontSize: '1rem', padding: '8px 16px' }}>{st.label}</span>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: '2fr 1fr', gap: '24px' }}>
        {/* Items */}
        <div>
          <div className="card card-body" style={{ marginBottom: '24px' }}>
            <h3 style={{ marginBottom: '16px' }}>Sản phẩm ({items.length})</h3>
            {items.map((item, idx) => (
              <div key={idx} style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', padding: '12px 0', borderBottom: idx < items.length - 1 ? '1px solid var(--border-color)' : 'none' }}>
                <div>
                  <div style={{ fontWeight: '600' }}>{item.product_name || item.book_title}</div>
                  <div style={{ color: 'var(--text-muted)', fontSize: '0.85rem' }}>
                    {Number(item.product_price || item.book_price || 0).toLocaleString('vi-VN')}₫ × {item.quantity}
                  </div>
                </div>
                <div style={{ fontWeight: '700' }}>
                  {Number(item.subtotal || (item.product_price || item.book_price || 0) * item.quantity).toLocaleString('vi-VN')}₫
                </div>
              </div>
            ))}
          </div>

          {/* Shipping Info */}
          {order.shipping_address && (
            <div className="card card-body">
              <h3 style={{ marginBottom: '16px' }}><FiTruck style={{ marginRight: '8px' }} /> Vận chuyển</h3>
              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '12px', fontSize: '0.9rem' }}>
                <div>
                  <div style={{ color: 'var(--text-muted)' }}>Người nhận</div>
                  <div style={{ fontWeight: '600' }}>{order.recipient_name || '-'}</div>
                </div>
                <div>
                  <div style={{ color: 'var(--text-muted)' }}>Số điện thoại</div>
                  <div style={{ fontWeight: '600' }}>{order.recipient_phone || '-'}</div>
                </div>
                <div style={{ gridColumn: '1 / -1' }}>
                  <div style={{ color: 'var(--text-muted)' }}>Địa chỉ</div>
                  <div style={{ fontWeight: '600' }}>{order.shipping_address}</div>
                </div>
                {order.tracking_number && (
                  <div>
                    <div style={{ color: 'var(--text-muted)' }}>Mã vận đơn</div>
                    <div style={{ fontWeight: '600', color: 'var(--accent-primary)' }}>{order.tracking_number}</div>
                  </div>
                )}
              </div>
            </div>
          )}
        </div>

        {/* Order Summary Sidebar */}
        <div>
          <div className="card card-body order-summary">
            <h3 style={{ marginBottom: '16px' }}>Tóm tắt</h3>
            <div style={{ display: 'flex', flexDirection: 'column', gap: '10px', fontSize: '0.9rem' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                <span style={{ color: 'var(--text-muted)' }}>Phương thức thanh toán</span>
                <span style={{ fontWeight: '600' }}>{order.payment_method || 'COD'}</span>
              </div>
              <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                <span style={{ color: 'var(--text-muted)' }}>Phương thức vận chuyển</span>
                <span style={{ fontWeight: '600' }}>{order.shipping_method || 'STANDARD'}</span>
              </div>
              {order.shipping_cost > 0 && (
                <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                  <span style={{ color: 'var(--text-muted)' }}>Phí vận chuyển</span>
                  <span style={{ fontWeight: '600' }}>{Number(order.shipping_cost).toLocaleString('vi-VN')}₫</span>
                </div>
              )}

              {/* Payment status */}
              {payment && (
                <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                  <span style={{ color: 'var(--text-muted)' }}>Đã thanh toán</span>
                  <span className={`badge ${payment.status === 'SUCCESS' ? 'badge-success' : payment.status === 'FAILED' ? 'badge-danger' : 'badge-warning'}`}>
                    {payment.status === 'SUCCESS' ? 'Đã thanh toán' : payment.status === 'FAILED' ? 'Đã hủy' : 'Chờ thanh toán'}
                  </span>
                </div>
              )}

              <div style={{ borderTop: '1px solid var(--border-color)', paddingTop: '12px', display: 'flex', justifyContent: 'space-between' }}>
                <span style={{ fontWeight: '700', fontSize: '1.05rem' }}>Tổng cộng</span>
                <span style={{ fontWeight: '800', fontSize: '1.3rem', color: 'var(--accent-secondary)' }}>
                  {Number(order.total_amount).toLocaleString('vi-VN')}₫
                </span>
              </div>
            </div>
          </div>

          {/* COD Payment Actions — only when DELIVERED */}
          {showPaymentActions && (
            <div className="card card-body" style={{ marginTop: '16px' }}>
              <h3 style={{ marginBottom: '12px' }}><FiCreditCard style={{ marginRight: '8px' }} /> Xác nhận thanh toán</h3>
              <p style={{ color: 'var(--text-muted)', fontSize: '0.85rem', marginBottom: '16px' }}>
                Đơn hàng đã giao thành công. Vui lòng xác nhận thanh toán COD.
              </p>
              <div style={{ display: 'flex', gap: '12px' }}>
                <button
                  className="btn btn-primary"
                  style={{ flex: 1 }}
                  onClick={handleConfirmPayment}
                  disabled={actionLoading}
                >
                  <FiCreditCard style={{ marginRight: '6px' }} />
                  {actionLoading ? 'Đang xử lý...' : 'Xác nhận đã nhận hàng'}
                </button>
                <button
                  className="btn btn-secondary"
                  style={{ flex: 1, borderColor: 'var(--danger)', color: 'var(--danger)' }}
                  onClick={handleCancelPayment}
                  disabled={actionLoading}
                >
                  <FiXCircle style={{ marginRight: '6px' }} />
                  Hủy thanh toán
                </button>
              </div>
            </div>
          )}

          {order.notes && (
            <div className="card card-body" style={{ marginTop: '16px' }}>
              <h3 style={{ marginBottom: '8px' }}>Ghi chú</h3>
              <p style={{ color: 'var(--text-secondary)', fontSize: '0.9rem' }}>{order.notes}</p>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
