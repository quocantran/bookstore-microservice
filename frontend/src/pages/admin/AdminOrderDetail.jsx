import { useState, useEffect } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { orderAPI, paymentAPI, shippingAPI } from '../../api';
import toast from 'react-hot-toast';
import {
  FiArrowLeft, FiCheckCircle, FiTruck, FiPackage,
  FiCreditCard, FiXCircle, FiClock, FiUser, FiMapPin, FiHash
} from 'react-icons/fi';


/* ── Status flow config ────────────────────────────────── */
const BASE_STEPS = [
  { key: 'PENDING',   label: 'Chờ duyệt',     icon: FiClock },
  { key: 'APPROVED',  label: 'Đã duyệt',      icon: FiCheckCircle },
  { key: 'SHIPPING',  label: 'Đang giao hàng', icon: FiTruck },
  { key: 'DELIVERED', label: 'Đã giao hàng',   icon: FiPackage },
];

const STATUS_INDEX = { PENDING: 0, APPROVED: 1, SHIPPING: 2, DELIVERED: 3, PAID: 4 };

/* Determine where the cancel marker should appear on the progress bar.
   - Customer cancelled after delivery (payment FAILED) → last step (idx 4)
   - Staff cancelled early (from PENDING/APPROVED)       → first step (idx 0) */
function getCancelledAtIndex(order, payment) {
  // If payment was created and failed → customer cancelled after staff
  // completed the full delivery flow (PENDING→APPROVED→SHIPPING→DELIVERED)
  if (payment && payment.status === 'FAILED') {
    return 4; // Show cancel at the last progress step
  }
  // Staff cancelled the order early (while still PENDING or APPROVED)
  return 0;
}

const TRANSITIONS = {
  PENDING:   ['APPROVED', 'CANCELLED'],
  APPROVED:  ['SHIPPING', 'CANCELLED'],
  SHIPPING:  ['DELIVERED'],
  DELIVERED: [],   // Payment handled by customer
  PAID:      [],
  CANCELLED: [],
};

const TRANSITION_LABELS = {
  APPROVED:  'Duyệt đơn hàng',
  SHIPPING:  'Chuyển giao hàng',
  DELIVERED: 'Xác nhận đã giao',
  CANCELLED: 'Hủy đơn hàng',
};

const TRANSITION_ICONS = {
  APPROVED:  FiCheckCircle,
  SHIPPING:  FiTruck,
  DELIVERED: FiPackage,
  CANCELLED: FiXCircle,
};

/* Build step array with dynamic last step */
function getSteps(order, payment) {
  const isCancelled = order.status === 'CANCELLED';
  const isPaid = order.status === 'PAID' || payment?.status === 'SUCCESS';
  const isPaymentFailed = payment?.status === 'FAILED';

  if (isCancelled) {
    // For cancelled orders, show the normal flow but mark as cancelled
    const lastStep = { key: 'CANCELLED', label: 'Đã hủy', icon: FiXCircle, color: 'danger' };
    return [...BASE_STEPS, lastStep];
  }

  const lastStep = isPaid
    ? { key: 'PAID', label: 'Đã thanh toán', icon: FiCreditCard, color: 'success' }
    : isPaymentFailed
      ? { key: 'FAILED', label: 'Đã hủy thanh toán', icon: FiXCircle, color: 'danger' }
      : { key: 'FINAL', label: 'Thanh toán', icon: FiCreditCard, color: 'pending' };

  return [...BASE_STEPS, lastStep];
}


export default function AdminOrderDetail() {
  const { id } = useParams();
  const navigate = useNavigate();
  const [order, setOrder] = useState(null);
  const [payment, setPayment] = useState(null);
  const [shipment, setShipment] = useState(null);
  const [loading, setLoading] = useState(true);
  const [actionLoading, setActionLoading] = useState(false);

  useEffect(() => { fetchOrder(); }, [id]);

  const fetchOrder = () => {
    setLoading(true);
    orderAPI.detail(id)
      .then(res => {
        const o = res.data.order || res.data;
        setOrder(o);
        paymentAPI.getByOrder(o.id)
          .then(r => setPayment(r.data.payment || r.data))
          .catch(() => {});
        if (o.tracking_number) {
          shippingAPI.track(o.tracking_number)
            .then(r => setShipment(r.data.shipment || r.data))
            .catch(() => {});
        }
      })
      .catch(() => toast.error('Không thể tải đơn hàng'))
      .finally(() => setLoading(false));
  };

  const handleStatusChange = async (newStatus) => {
    if (newStatus === 'CANCELLED' && !confirm('Bạn có chắc muốn HỦY đơn hàng này?')) return;
    setActionLoading(true);
    try {
      await orderAPI.updateStatus(order.id, newStatus);
      toast.success(`Đã cập nhật → ${TRANSITION_LABELS[newStatus] || newStatus}`);
      fetchOrder();
    } catch (err) {
      toast.error(err.response?.data?.message || 'Cập nhật thất bại');
    } finally {
      setActionLoading(false);
    }
  };

  if (loading) return <div className="loading-spinner"><div className="spinner"></div></div>;
  if (!order) return <div style={{ padding: '40px', textAlign: 'center', color: 'var(--text-muted)' }}>Không tìm thấy đơn hàng</div>;

  const isCancelled = order.status === 'CANCELLED';
  const steps = getSteps(order, payment);
  const cancelIdx = isCancelled ? getCancelledAtIndex(order, payment) : -1;
  const currentIdx = isCancelled ? cancelIdx : (STATUS_INDEX[order.status] ?? -1);
  const items = order.items || order.order_items || [];
  const lastStepColor = steps[4]?.color; // 'success' | 'danger' | 'pending'
  // For cancelled orders: was it a late cancel (customer, after delivery) or early cancel (staff)?
  const isLateCancel = isCancelled && cancelIdx === 4;

  return (
    <div>
      {/* Header */}
      <div style={{ display: 'flex', alignItems: 'center', gap: '16px', marginBottom: '28px' }}>
        <button className="btn btn-secondary" onClick={() => navigate('/admin/orders')}
          style={{ width: '40px', height: '40px', padding: 0, display: 'flex', alignItems: 'center', justifyContent: 'center', borderRadius: '12px' }}>
          <FiArrowLeft size={18} />
        </button>
        <div>
          <h1 style={{ margin: 0, fontSize: '1.6rem' }}>Đơn hàng #{order.order_number}</h1>
          <p style={{ margin: 0, color: 'var(--text-muted)', fontSize: '0.9rem' }}>
            Ngày tạo: {new Date(order.created_at).toLocaleString('vi-VN')}
          </p>
        </div>
      </div>

      {/* ── Progress Bar ─────────────────────────────────── */}
      <div className="card card-body" style={{ marginBottom: '24px', padding: '32px 24px' }}>
        <div style={{ position: 'relative' }}>
          {/* Background track */}
          <div style={{
            position: 'absolute', top: '24px', left: '36px', right: '36px',
            height: '4px', background: 'rgba(255,255,255,0.06)', borderRadius: '4px',
            zIndex: 0,
          }} />
          {/* Active track — hidden for early-cancel, shown for late-cancel & normal orders */}
          {(!isCancelled || isLateCancel) && (
            <div style={{
              position: 'absolute', top: '24px', left: '36px',
              width: `calc(${(Math.min(currentIdx, steps.length - 1) / (steps.length - 1)) * 100}%)`,
              height: '4px', borderRadius: '4px', zIndex: 1,
              background: (isLateCancel || (lastStepColor === 'danger' && currentIdx >= 4))
                ? 'linear-gradient(90deg, #00e58f, #ff9800, #ff5252)'
                : 'linear-gradient(90deg, #00e58f, #00cfff)',
              transition: 'width 0.6s cubic-bezier(0.4,0,0.2,1)',
            }} />
          )}
          {/* Step circles */}
          <div style={{ display: 'flex', justifyContent: 'space-between', position: 'relative', zIndex: 2 }}>
            {steps.map((step, idx) => {
              const Icon = step.icon;

              // ── Cancelled order logic ──
              if (isCancelled) {
                const isCancelMarker = idx === cancelIdx;
                // For late cancel: steps before cancelIdx are completed (green)
                // For early cancel: no steps are completed
                const isCompletedBefore = isLateCancel && idx < cancelIdx;

                let circleBg = 'rgba(255,255,255,0.06)';
                let iconColor = 'rgba(255,255,255,0.25)';
                let borderStyle = '2px solid transparent';
                let shadow = 'none';
                let labelColor = 'var(--text-muted)';
                let displayLabel = step.label;
                let DisplayIcon = Icon;

                if (isCancelMarker) {
                  // The step where cancellation happened → red
                  circleBg = 'linear-gradient(135deg, #ff5252 0%, #d32f2f 100%)';
                  iconColor = '#fff';
                  borderStyle = '3px solid rgba(255,82,82,0.4)';
                  shadow = '0 0 20px rgba(255,82,82,0.35)';
                  labelColor = '#ff5252';
                  displayLabel = 'Đã hủy';
                  DisplayIcon = FiXCircle;
                } else if (isCompletedBefore) {
                  // Steps completed before cancellation → green
                  circleBg = 'linear-gradient(135deg, #00e58f 0%, #00cfff 100%)';
                  iconColor = '#0a1026';
                  labelColor = '#00e58f';
                }

                return (
                  <div key={step.key} style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', flex: 1 }}>
                    <div style={{
                      width: isCancelMarker ? '52px' : '48px',
                      height: isCancelMarker ? '52px' : '48px',
                      borderRadius: '50%',
                      display: 'flex', alignItems: 'center', justifyContent: 'center',
                      background: circleBg,
                      border: borderStyle,
                      boxShadow: shadow,
                      transition: 'all 0.4s ease',
                    }}>
                      <DisplayIcon size={isCancelMarker ? 22 : 20} color={iconColor} />
                    </div>
                    <span style={{
                      marginTop: '10px', fontSize: '0.78rem',
                      fontWeight: isCancelMarker ? '700' : '500',
                      color: labelColor,
                      textAlign: 'center', lineHeight: '1.3',
                    }}>{displayLabel}</span>
                  </div>
                );
              }

              // ── Normal (non-cancelled) order logic ──
              const isActive = idx <= currentIdx;
              const isCurrent = idx === currentIdx;
              const isLastDanger = idx === 4 && step.color === 'danger' && isActive;
              const isLastPending = idx === 4 && step.color === 'pending';

              let circleBg = 'rgba(255,255,255,0.06)';
              let iconColor = 'rgba(255,255,255,0.25)';
              let borderStyle = '2px solid transparent';
              let shadow = 'none';
              let labelColor = 'var(--text-muted)';

              if (isLastDanger) {
                circleBg = 'linear-gradient(135deg, #ff5252 0%, #d32f2f 100%)';
                iconColor = '#fff';
                borderStyle = '3px solid rgba(255,82,82,0.4)';
                shadow = '0 0 20px rgba(255,82,82,0.35)';
                labelColor = '#ff5252';
              } else if (isLastPending) {
                circleBg = 'rgba(255,255,255,0.04)';
                iconColor = 'rgba(255,255,255,0.15)';
                borderStyle = '2px dashed rgba(255,255,255,0.15)';
                labelColor = 'var(--text-muted)';
              } else if (isActive) {
                circleBg = 'linear-gradient(135deg, #00e58f 0%, #00cfff 100%)';
                iconColor = '#0a1026';
                if (isCurrent) {
                  borderStyle = '3px solid rgba(0,229,143,0.4)';
                  shadow = '0 0 20px rgba(0,229,143,0.3)';
                }
                labelColor = '#00e58f';
              }

              return (
                <div key={step.key} style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', flex: 1 }}>
                  <div style={{
                    width: isCurrent ? '52px' : '48px',
                    height: isCurrent ? '52px' : '48px',
                    borderRadius: '50%',
                    display: 'flex', alignItems: 'center', justifyContent: 'center',
                    background: circleBg,
                    border: borderStyle,
                    boxShadow: shadow,
                    transition: 'all 0.4s ease',
                  }}>
                    <Icon size={isCurrent ? 22 : 20} color={iconColor} />
                  </div>
                  <span style={{
                    marginTop: '10px', fontSize: '0.78rem',
                    fontWeight: isCurrent ? '700' : '500',
                    color: labelColor,
                    textAlign: 'center', lineHeight: '1.3',
                  }}>{step.label}</span>
                  {isLastPending && (
                    <span style={{
                      fontSize: '0.65rem', color: 'var(--text-muted)',
                      marginTop: '2px', fontStyle: 'italic',
                    }}>Chờ KH xác nhận</span>
                  )}
                </div>
              );
            })}
          </div>
        </div>
      </div>

      {/* ── Action Buttons ───────────────────────────────── */}
      {(TRANSITIONS[order.status] || []).length > 0 && (
        <div style={{ display: 'flex', gap: '12px', marginBottom: '24px', flexWrap: 'wrap' }}>
          {(TRANSITIONS[order.status] || []).map(s => {
            const BtnIcon = TRANSITION_ICONS[s] || FiCheckCircle;
            const isDanger = s === 'CANCELLED';
            return (
              <button key={s}
                className={`btn ${isDanger ? 'btn-danger' : 'btn-primary'}`}
                style={{
                  flex: isDanger ? 'none' : 1, minWidth: '180px',
                  display: 'flex', alignItems: 'center', justifyContent: 'center', gap: '8px',
                  padding: '14px 24px', fontSize: '0.95rem', fontWeight: '600',
                  ...(isDanger ? {} : {
                    background: 'linear-gradient(135deg, #00e58f 0%, #00cfff 100%)',
                    border: 'none', color: '#0a1026',
                  }),
                }}
                onClick={() => handleStatusChange(s)}
                disabled={actionLoading}
              >
                <BtnIcon size={18} />
                {actionLoading ? 'Đang xử lý...' : TRANSITION_LABELS[s]}
              </button>
            );
          })}
        </div>
      )}

      {/* Note for DELIVERED status */}
      {order.status === 'DELIVERED' && lastStepColor === 'pending' && (
        <div className="card card-body" style={{
          marginBottom: '24px', padding: '16px 20px',
          background: 'rgba(255,193,7,0.08)', borderColor: 'rgba(255,193,7,0.2)',
        }}>
          <p style={{ margin: 0, color: '#ffc107', fontSize: '0.9rem', display: 'flex', alignItems: 'center', gap: '8px' }}>
            <FiClock size={16} />
            Đơn hàng đã giao thành công. Đang chờ khách hàng xác nhận thanh toán.
          </p>
        </div>
      )}

      {/* ── Order Info Grid ───────────────────────────────── */}
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '20px', marginBottom: '24px' }}>
        {/* Customer & Recipient info */}
        <div className="card card-body">
          <h3 style={{ display: 'flex', alignItems: 'center', gap: '8px', marginBottom: '16px', fontSize: '1rem' }}>
            <FiUser size={18} color="#00e58f" /> Thông tin khách hàng
          </h3>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
            <InfoRow label="Mã khách hàng" value={`#${order.customer_id}`} />
            <InfoRow label="Mã đơn hàng" value={order.order_number} />
            <InfoRow label="Người nhận" value={order.recipient_name || '—'} />
            <InfoRow label="Số điện thoại" value={order.recipient_phone || '—'} />
            <InfoRow label="Phương thức giao" value={order.shipping_method_name || order.shipping_method || '—'} />
            {order.tracking_number && <InfoRow label="Mã vận đơn" value={order.tracking_number} />}
          </div>
        </div>

        {/* Payment & shipping info */}
        <div className="card card-body">
          <h3 style={{ display: 'flex', alignItems: 'center', gap: '8px', marginBottom: '16px', fontSize: '1rem' }}>
            <FiCreditCard size={18} color="#00cfff" /> Thanh toán & Giao hàng
          </h3>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
            <InfoRow label="Tổng tiền" value={`${Number(order.total_amount).toLocaleString('vi-VN')}₫`} highlight />
            <InfoRow label="Phí ship" value={order.shipping_cost ? `${Number(order.shipping_cost).toLocaleString('vi-VN')}₫` : 'Miễn phí'} />
            {payment && (
              <InfoRow label="Thanh toán"
                value={payment.status === 'SUCCESS' ? 'Đã thanh toán' : payment.status === 'FAILED' ? 'Đã hủy' : 'Chờ thanh toán'}
                valueColor={payment.status === 'SUCCESS' ? '#00e58f' : payment.status === 'FAILED' ? '#ff5252' : '#ffc107'}
              />
            )}
            {shipment && <InfoRow label="Trạng thái ship" value={shipment.status} />}
          </div>
        </div>
      </div>

      {/* ── Shipping address ─────────────────────────────── */}
      {order.shipping_address && (
        <div className="card card-body" style={{ marginBottom: '24px' }}>
          <h3 style={{ display: 'flex', alignItems: 'center', gap: '8px', marginBottom: '12px', fontSize: '1rem' }}>
            <FiMapPin size={18} color="#ff9800" /> Địa chỉ giao hàng
          </h3>
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '12px', fontSize: '0.9rem' }}>
            <div>
              <div style={{ color: 'var(--text-muted)' }}>Người nhận</div>
              <div style={{ fontWeight: '600' }}>{order.recipient_name || '—'}</div>
            </div>
            <div>
              <div style={{ color: 'var(--text-muted)' }}>Số điện thoại</div>
              <div style={{ fontWeight: '600' }}>{order.recipient_phone || '—'}</div>
            </div>
            <div style={{ gridColumn: '1 / -1' }}>
              <div style={{ color: 'var(--text-muted)' }}>Địa chỉ</div>
              <div style={{ fontWeight: '600' }}>{order.shipping_address}</div>
            </div>
          </div>
        </div>
      )}

      {/* ── Order items ──────────────────────────────────── */}
      <div className="card" style={{ overflow: 'auto' }}>
        <div style={{ padding: '20px 24px 12px', borderBottom: '1px solid rgba(255,255,255,0.06)' }}>
          <h3 style={{ margin: 0, display: 'flex', alignItems: 'center', gap: '8px', fontSize: '1rem' }}>
            <FiHash size={18} color="#ba68c8" /> Danh sách sản phẩm ({items.length})
          </h3>
        </div>
        <table className="table">
          <thead>
            <tr>
              <th>Sản phẩm</th>
              <th style={{ textAlign: 'center' }}>Số lượng</th>
              <th style={{ textAlign: 'right' }}>Đơn giá</th>
              <th style={{ textAlign: 'right' }}>Thành tiền</th>
            </tr>
          </thead>
          <tbody>
            {items.map((item, idx) => (
              <tr key={idx}>
                <td>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
                    <div style={{
                      width: '44px', height: '44px', borderRadius: '10px',
                      background: 'rgba(0,229,143,0.08)',
                      display: 'flex', alignItems: 'center', justifyContent: 'center',
                      flexShrink: 0,
                    }}>
                      <FiPackage size={20} color="#00e58f" />
                    </div>
                    <div>
                      <div style={{ fontWeight: '600', fontSize: '0.92rem' }}>{item.product_name || `SP #${item.product_id}`}</div>
                      <div style={{ color: 'var(--text-muted)', fontSize: '0.8rem' }}>ID: {item.product_id}</div>
                    </div>
                  </div>
                </td>
                <td style={{ textAlign: 'center', fontWeight: '600' }}>×{item.quantity}</td>
                <td style={{ textAlign: 'right' }}>{Number(item.product_price || 0).toLocaleString('vi-VN')}₫</td>
                <td style={{ textAlign: 'right', fontWeight: '700', color: '#00e58f' }}>
                  {(Number(item.product_price || 0) * item.quantity).toLocaleString('vi-VN')}₫
                </td>
              </tr>
            ))}
          </tbody>
          <tfoot>
            <tr>
              <td colSpan={3} style={{ textAlign: 'right', fontWeight: '600', color: 'var(--text-muted)' }}>Tổng cộng:</td>
              <td style={{ textAlign: 'right', fontWeight: '800', fontSize: '1.1rem', color: '#00e58f' }}>
                {Number(order.total_amount).toLocaleString('vi-VN')}₫
              </td>
            </tr>
          </tfoot>
        </table>
      </div>

      {/* ── Notes ────────────────────────────────────────── */}
      {order.notes && (
        <div className="card card-body" style={{ marginTop: '20px' }}>
          <h3 style={{ marginBottom: '8px', fontSize: '1rem' }}>📝 Ghi chú</h3>
          <p style={{ color: 'var(--text-secondary)', fontSize: '0.9rem', margin: 0 }}>{order.notes}</p>
        </div>
      )}
    </div>
  );
}


/* ── Helper component ────────────────────────────────── */
function InfoRow({ label, value, highlight, valueColor }) {
  return (
    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
      <span style={{ color: 'var(--text-muted)', fontSize: '0.88rem' }}>{label}</span>
      <span style={{
        fontWeight: highlight ? '700' : '600',
        fontSize: highlight ? '1.05rem' : '0.92rem',
        color: valueColor || (highlight ? '#00e58f' : 'var(--text-primary)'),
      }}>{value}</span>
    </div>
  );
}
