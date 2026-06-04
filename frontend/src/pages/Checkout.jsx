import { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { cartAPI, orderAPI, shippingAPI, profileAPI } from '../api';
import { useAuth } from '../contexts/AuthContext';
import toast from 'react-hot-toast';

export default function Checkout() {
  const { isAuthenticated } = useAuth();
  const navigate = useNavigate();
  const [cart, setCart] = useState(null);
  const [shippingMethods, setShippingMethods] = useState([]);
  const [addresses, setAddresses] = useState([]);

  // 'saved' = chọn từ địa chỉ có sẵn, 'new' = nhập địa chỉ mới
  const [addrMode, setAddrMode] = useState('saved');
  const [selectedAddrId, setSelectedAddrId] = useState('');

  const [form, setForm] = useState({
    shipping_address: '',
    shipping_method: 'STANDARD',
    recipient_name: '',
    recipient_phone: '',
    notes: '',
  });
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (!isAuthenticated) { navigate('/login'); return; }
    cartAPI.get().then(res => setCart(res.data.cart || {})).catch(() => {});
    shippingAPI.methods().then(res => setShippingMethods(res.data.methods || [])).catch(() => {});
    profileAPI.listAddresses().then(res => {
      const addrs = res.data.addresses || [];
      setAddresses(addrs);
      // Pre-select default address
      const def = addrs.find(a => a.is_default) || addrs[0];
      if (def) {
        setSelectedAddrId(String(def.id));
        setForm(f => ({
          ...f,
          shipping_address: def.address_line || '',
          recipient_name: def.recipient_name || '',
          recipient_phone: def.phone || '',
        }));
        setAddrMode('saved');
      } else {
        setAddrMode('new');
      }
    }).catch(() => { setAddrMode('new'); });
  }, [isAuthenticated]);

  // When user picks a saved address from the select
  const handleSelectSavedAddr = (id) => {
    setSelectedAddrId(id);
    const addr = addresses.find(a => String(a.id) === id);
    if (addr) {
      setForm(f => ({
        ...f,
        shipping_address: addr.address_line || '',
        recipient_name: addr.recipient_name || '',
        recipient_phone: addr.phone || '',
      }));
    }
  };

  // When switching to 'new' mode, clear address fields
  const handleModeChange = (mode) => {
    setAddrMode(mode);
    if (mode === 'new') {
      setForm(f => ({ ...f, shipping_address: '', recipient_name: '', recipient_phone: '' }));
    } else if (mode === 'saved' && selectedAddrId) {
      handleSelectSavedAddr(selectedAddrId);
    }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!form.shipping_address.trim()) { toast.error('Vui lòng nhập địa chỉ giao hàng'); return; }
    if (!form.recipient_name.trim()) { toast.error('Vui lòng nhập tên người nhận'); return; }
    if (!form.recipient_phone.trim()) { toast.error('Vui lòng nhập số điện thoại'); return; }
    setLoading(true);
    try {
      const res = await orderAPI.create(form);
      if (res.data.success) {
        toast.success('Đặt hàng thành công!');
        navigate('/orders');
      } else {
        toast.error(res.data.message || 'Đặt hàng thất bại');
      }
    } catch (err) {
      toast.error(err.response?.data?.message || 'Đặt hàng thất bại');
    } finally {
      setLoading(false);
    }
  };

  if (!cart) return <div className="loading-spinner"><div className="spinner"></div></div>;

  const items = cart.items || [];
  const total = cart.total_amount || 0;
  const hasSavedAddresses = addresses.length > 0;

  return (
    <div className="container" style={{ paddingTop: '32px', paddingBottom: '60px' }}>
      <h1 className="page-title">Thanh toán</h1>

      <form onSubmit={handleSubmit}>
        <div className="checkout-layout">
          <div>
            {/* Shipping Address Card */}
            <div className="card card-body" style={{ marginBottom: '24px' }}>
              <h3 style={{ marginBottom: '16px' }}>Địa chỉ giao hàng</h3>

              {/* Radio: Chọn từ địa chỉ có sẵn / Nhập mới */}
              <div style={{ display: 'flex', flexDirection: 'column', gap: '12px', marginBottom: '20px' }}>
                {hasSavedAddresses && (
                  <label style={{ display: 'flex', alignItems: 'center', gap: '10px', cursor: 'pointer', padding: '12px 16px', borderRadius: '10px', border: `2px solid ${addrMode === 'saved' ? 'var(--accent-primary)' : 'var(--border-color)'}`, background: addrMode === 'saved' ? 'rgba(99,102,241,0.08)' : 'transparent', transition: 'all 0.2s' }}>
                    <input
                      type="radio"
                      name="addrMode"
                      value="saved"
                      checked={addrMode === 'saved'}
                      onChange={() => handleModeChange('saved')}
                      style={{ accentColor: 'var(--accent-primary)', width: '18px', height: '18px' }}
                    />
                    <span style={{ fontWeight: '600' }}>📍 Dùng địa chỉ đã lưu</span>
                  </label>
                )}
                <label style={{ display: 'flex', alignItems: 'center', gap: '10px', cursor: 'pointer', padding: '12px 16px', borderRadius: '10px', border: `2px solid ${addrMode === 'new' ? 'var(--accent-primary)' : 'var(--border-color)'}`, background: addrMode === 'new' ? 'rgba(99,102,241,0.08)' : 'transparent', transition: 'all 0.2s' }}>
                  <input
                    type="radio"
                    name="addrMode"
                    value="new"
                    checked={addrMode === 'new'}
                    onChange={() => handleModeChange('new')}
                    style={{ accentColor: 'var(--accent-primary)', width: '18px', height: '18px' }}
                  />
                  <span style={{ fontWeight: '600' }}>✏️ Nhập địa chỉ khác</span>
                </label>
              </div>

              {/* Saved address select — only when addrMode=saved */}
              {addrMode === 'saved' && hasSavedAddresses && (
                <div className="form-group" style={{ marginBottom: '16px' }}>
                  <label className="form-label">Chọn địa chỉ</label>
                  <select
                    className="form-input"
                    value={selectedAddrId}
                    onChange={e => handleSelectSavedAddr(e.target.value)}
                  >
                    {addresses.map(a => (
                      <option key={a.id} value={String(a.id)}>
                        {a.recipient_name || 'Người nhận'} — {a.address_line}
                        {a.is_default ? ' ⭐ (Mặc định)' : ''}
                      </option>
                    ))}
                  </select>
                  {/* Preview selected address info */}
                  {selectedAddrId && (() => {
                    const addr = addresses.find(a => String(a.id) === selectedAddrId);
                    return addr ? (
                      <div style={{ marginTop: '12px', padding: '12px', borderRadius: '8px', background: 'var(--bg-secondary)', fontSize: '0.88rem', color: 'var(--text-secondary)', lineHeight: '1.6' }}>
                        <div><strong>Người nhận:</strong> {addr.recipient_name || '—'}</div>
                        <div><strong>SĐT:</strong> {addr.phone || '—'}</div>
                        <div><strong>Địa chỉ:</strong> {addr.address_line}</div>
                      </div>
                    ) : null;
                  })()}
                </div>
              )}

              {/* New address inputs — only when addrMode=new */}
              {addrMode === 'new' && (
                <>
                  <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '16px' }}>
                    <div className="form-group">
                      <label className="form-label">Tên người nhận <span style={{ color: 'var(--danger)' }}>*</span></label>
                      <input
                        type="text"
                        className="form-input"
                        placeholder="Nguyễn Văn A"
                        value={form.recipient_name}
                        onChange={e => setForm({ ...form, recipient_name: e.target.value })}
                      />
                    </div>
                    <div className="form-group">
                      <label className="form-label">Số điện thoại <span style={{ color: 'var(--danger)' }}>*</span></label>
                      <input
                        type="tel"
                        className="form-input"
                        placeholder="0901234567"
                        value={form.recipient_phone}
                        onChange={e => setForm({ ...form, recipient_phone: e.target.value })}
                      />
                    </div>
                  </div>
                  <div className="form-group">
                    <label className="form-label">Địa chỉ giao hàng <span style={{ color: 'var(--danger)' }}>*</span></label>
                    <textarea
                      className="form-input"
                      placeholder="Số nhà, tên đường, phường/xã, quận/huyện, tỉnh/thành phố"
                      value={form.shipping_address}
                      onChange={e => setForm({ ...form, shipping_address: e.target.value })}
                      style={{ minHeight: '72px' }}
                    />
                  </div>
                </>
              )}
            </div>

            {/* Shipping & Payment */}
            <div className="card card-body" style={{ marginBottom: '24px' }}>
              <h3 style={{ marginBottom: '16px' }}>Phương thức</h3>
              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '16px' }}>
                <div className="form-group">
                  <label className="form-label">Vận chuyển</label>
                  <select className="form-input" value={form.shipping_method}
                    onChange={e => setForm({ ...form, shipping_method: e.target.value })}>
                    {shippingMethods.length > 0 ? shippingMethods.map(m => (
                      <option key={m.id || m.name} value={m.name}>
                        {m.display_name || m.name} — {Number(m.base_cost).toLocaleString('vi-VN')}₫
                      </option>
                    )) : (
                      <>
                        <option value="STANDARD">Standard — 50.000₫</option>
                        <option value="EXPRESS">Express — 100.000₫</option>
                      </>
                    )}
                  </select>
                </div>
                <div className="form-group">
                  <label className="form-label">Thanh toán</label>
                  <div className="form-input" style={{ display: 'flex', alignItems: 'center', gap: '8px', cursor: 'default', background: 'var(--bg-secondary)' }}>
                    💰 Thanh toán khi nhận hàng (COD)
                  </div>
                </div>
              </div>
              <div className="form-group">
                <label className="form-label">Ghi chú</label>
                <textarea className="form-input" value={form.notes} placeholder="Ghi chú cho đơn hàng..."
                  onChange={e => setForm({ ...form, notes: e.target.value })} style={{ minHeight: '60px' }} />
              </div>
            </div>
          </div>

          {/* Order Summary */}
          <div className="card card-body order-summary">
            <h3 style={{ marginBottom: '16px' }}>Đơn hàng ({items.length} sản phẩm)</h3>
            {items.map(item => (
              <div key={item.id} style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '12px', fontSize: '0.9rem' }}>
                <span style={{ flex: 1 }}>{item.product_name || item.book_title} x{item.quantity}</span>
                <span style={{ fontWeight: '600' }}>{Number(item.subtotal).toLocaleString('vi-VN')}₫</span>
              </div>
            ))}
            <div style={{ borderTop: '1px solid var(--border-color)', paddingTop: '16px', marginTop: '12px' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                <span style={{ fontWeight: '700' }}>Tổng cộng</span>
                <span style={{ fontWeight: '800', fontSize: '1.2rem', color: 'var(--accent-secondary)' }}>
                  {Number(total).toLocaleString('vi-VN')}₫
                </span>
              </div>
            </div>
            <button type="submit" className="btn btn-primary btn-lg" style={{ width: '100%', marginTop: '20px' }} disabled={loading}>
              {loading ? 'Đang đặt hàng...' : 'Đặt hàng'}
            </button>
          </div>
        </div>
      </form>
    </div>
  );
}
