import { useState, useEffect } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { adminAPI } from '../../api';
import { FiArrowLeft, FiUser, FiMail, FiPhone, FiMapPin, FiCalendar } from 'react-icons/fi';

export default function AdminCustomerDetail() {
  const { id } = useParams();
  const navigate = useNavigate();
  const [customer, setCustomer] = useState(null);
  const [addresses, setAddresses] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    adminAPI.customerDetail(id)
      .then(res => {
        setCustomer(res.data.customer || null);
        setAddresses(res.data.addresses || []);
      })
      .catch(() => {})
      .finally(() => setLoading(false));
  }, [id]);

  if (loading) return <div className="loading-spinner"><div className="spinner"></div></div>;
  if (!customer) return (
    <div className="empty-state">
      <p>Không tìm thấy khách hàng</p>
      <button className="btn btn-secondary" onClick={() => navigate('/admin/customers')}><FiArrowLeft /> Quay lại</button>
    </div>
  );

  return (
    <div>
      <div className="admin-content-header">
        <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
          <button className="btn btn-secondary btn-sm" onClick={() => navigate('/admin/customers')}><FiArrowLeft size={16} /></button>
          <div>
            <h1>Chi tiết khách hàng</h1>
            <p>#{customer.id} — {customer.name}</p>
          </div>
        </div>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '20px' }}>
        {/* Customer Info Card */}
        <div className="card card-body" style={{ padding: '28px' }}>
          <h3 style={{ marginBottom: '20px', display: 'flex', alignItems: 'center', gap: '8px' }}>
            <FiUser size={18} color="var(--accent-primary)" /> Thông tin cá nhân
          </h3>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
            <InfoRow icon={<FiUser />} label="Họ tên" value={customer.name} />
            <InfoRow icon={<FiMail />} label="Email" value={customer.email} />
            <InfoRow icon={<FiPhone />} label="Số điện thoại" value={customer.phone || 'Chưa cập nhật'} />
            <InfoRow icon={<FiMapPin />} label="Địa chỉ" value={customer.address || 'Chưa cập nhật'} />
            <InfoRow icon={<FiCalendar />} label="Ngày đăng ký" value={new Date(customer.created_at).toLocaleDateString('vi-VN', { day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit' })} />
            {customer.updated_at && (
              <InfoRow icon={<FiCalendar />} label="Cập nhật lần cuối" value={new Date(customer.updated_at).toLocaleDateString('vi-VN', { day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit' })} />
            )}
          </div>
        </div>

        {/* Addresses Card */}
        <div className="card card-body" style={{ padding: '28px' }}>
          <h3 style={{ marginBottom: '20px', display: 'flex', alignItems: 'center', gap: '8px' }}>
            <FiMapPin size={18} color="#8b5cf6" /> Sổ địa chỉ ({addresses.length})
          </h3>
          {addresses.length === 0 ? (
            <p style={{ color: 'var(--text-muted)', fontSize: '0.9rem' }}>Khách hàng chưa có địa chỉ nào</p>
          ) : (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
              {addresses.map(addr => (
                <div key={addr.id} style={{
                  padding: '14px 16px',
                  background: 'rgba(255,255,255,0.03)',
                  borderRadius: '10px',
                  border: addr.is_default ? '1px solid rgba(0,229,143,0.3)' : '1px solid rgba(255,255,255,0.06)',
                }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '6px' }}>
                    <span style={{ fontWeight: '600', fontSize: '0.9rem' }}>
                      {addr.label || 'Địa chỉ'} — {addr.recipient_name}
                    </span>
                    {addr.is_default && <span className="badge badge-success" style={{ fontSize: '0.72rem' }}>Mặc định</span>}
                  </div>
                  <div style={{ color: 'var(--text-muted)', fontSize: '0.85rem' }}>{addr.phone}</div>
                  <div style={{ color: 'var(--text-muted)', fontSize: '0.85rem', marginTop: '2px' }}>
                    {addr.address_line}{addr.city ? `, ${addr.city}` : ''}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

function InfoRow({ icon, label, value }) {
  return (
    <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
      <div style={{ color: 'var(--text-muted)', width: '20px', flexShrink: 0 }}>{icon}</div>
      <div>
        <div style={{ fontSize: '0.78rem', color: 'var(--text-muted)', marginBottom: '2px' }}>{label}</div>
        <div style={{ fontSize: '0.92rem', fontWeight: '500' }}>{value}</div>
      </div>
    </div>
  );
}
