import { useState, useEffect } from 'react';
import { profileAPI } from '../api';
import { useAuth } from '../contexts/AuthContext';
import toast from 'react-hot-toast';
import { FiTrash2, FiStar, FiUser, FiMail, FiPhone, FiMapPin } from 'react-icons/fi';
import { useNavigate } from 'react-router-dom';

export default function Profile() {
  const { isAuthenticated, user, role, updateUser, isStaff, isAdmin } = useAuth();
  const navigate = useNavigate();
  const [profile,      setProfile]      = useState(null);
  const [addresses,    setAddresses]    = useState([]);
  const [editForm,     setEditForm]     = useState({ name: '', phone: '', address: '' });
  const [addrForm,     setAddrForm]     = useState({ label: '', recipient_name: '', phone: '', address_line: '', city: '' });
  const [showAddrForm, setShowAddrForm] = useState(false);
  const [saving,       setSaving]       = useState(false);

  useEffect(() => {
    if (!isAuthenticated) { navigate('/login'); return; }
    fetchProfile();
  }, [isAuthenticated]);

  const fetchProfile = () => {
    profileAPI.get().then(res => {
      const c = res.data.customer || {};
      setProfile(c);
      setEditForm({ name: c.name || '', phone: c.phone || '', address: c.address || '' });
      setAddresses(res.data.addresses || []);
    }).catch(() => {});
  };

  const handleUpdate = async (e) => {
    e.preventDefault();
    setSaving(true);
    try {
      const res = await profileAPI.update(editForm);
      toast.success('Cập nhật thành công!');

      // Update auth context immediately — new name shows everywhere without re-login
      if (res.data.access_token || res.data.user) {
        updateUser({ user: res.data.user, access_token: res.data.access_token });
      }
      fetchProfile();
    } catch {
      toast.error('Cập nhật thất bại');
    } finally {
      setSaving(false);
    }
  };

  const handleAddAddress = async (e) => {
    e.preventDefault();
    try {
      await profileAPI.createAddress(addrForm);
      toast.success('Thêm địa chỉ thành công!');
      setShowAddrForm(false);
      setAddrForm({ label: '', recipient_name: '', phone: '', address_line: '', city: '' });
      fetchProfile();
    } catch { toast.error('Thêm địa chỉ thất bại'); }
  };

  if (!profile) return <div className="loading-spinner"><div className="spinner"></div></div>;

  return (
    <div className="container" style={{ paddingTop: '32px', paddingBottom: '60px', maxWidth: '800px' }}>
      <h1 className="page-title">Hồ sơ cá nhân</h1>
      <p className="page-subtitle" style={{ marginBottom: '32px' }}>
        <span className={`badge badge-info`}>{role}</span> · {profile.email}
      </p>

      {/* Edit Profile */}
      <div className="card card-body" style={{ marginBottom: '24px' }}>
        <h3 style={{ marginBottom: '20px', display: 'flex', alignItems: 'center', gap: '8px' }}>
          <FiUser /> Thông tin cá nhân
        </h3>

        {/* Email — read-only (login credential) */}
        <div className="form-group">
          <label className="form-label" style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
            <FiMail size={14} /> Email <span style={{ color: 'var(--text-muted)', fontSize: '0.8rem' }}>(không thể thay đổi)</span>
          </label>
          <input
            type="email"
            className="form-input"
            value={profile.email || ''}
            disabled
            style={{ opacity: 0.6, cursor: 'not-allowed' }}
          />
        </div>

        <form onSubmit={handleUpdate}>
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '16px' }}>
            <div className="form-group">
              <label className="form-label" style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
                <FiUser size={14} /> Họ tên *
              </label>
              <input
                type="text"
                className="form-input"
                required
                value={editForm.name}
                onChange={e => setEditForm({ ...editForm, name: e.target.value })}
              />
            </div>
            {!isStaff && !isAdmin ? (
              <div className="form-group">
                <label className="form-label" style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
                  <FiPhone size={14} /> Số điện thoại
                </label>
                <input
                  type="text"
                  className="form-input"
                  placeholder="0912 345 678"
                  value={editForm.phone}
                  onChange={e => setEditForm({ ...editForm, phone: e.target.value })}
                />
              </div>
            ) : (
              <div className="form-group">
                <label className="form-label" style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
                  <FiUser size={14} /> Vai trò <span style={{ color: 'var(--text-muted)', fontSize: '0.8rem' }}>(không thể thay đổi)</span>
                </label>
                <input
                  type="text"
                  className="form-input"
                  value={profile.role || role || 'STAFF'}
                  disabled
                  style={{ opacity: 0.6, cursor: 'not-allowed' }}
                />
              </div>
            )}
          </div>

          {!isStaff && !isAdmin && (
            <div className="form-group">
              <label className="form-label" style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
                <FiMapPin size={14} /> Địa chỉ mặc định
              </label>
              <textarea
                className="form-input"
                placeholder="Số nhà, đường, phường/xã, quận/huyện, tỉnh/thành phố"
                rows={2}
                value={editForm.address}
                onChange={e => setEditForm({ ...editForm, address: e.target.value })}
                style={{ resize: 'vertical' }}
              />
            </div>
          )}

          <button type="submit" className="btn btn-primary" disabled={saving}>
            {saving ? 'Đang lưu...' : 'Lưu thông tin'}
          </button>
        </form>
      </div>

      {/* Addresses — only for customers */}
      {!isStaff && !isAdmin && (
        <div className="card card-body">
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '16px' }}>
            <h3 style={{ display: 'flex', alignItems: 'center', gap: '8px' }}><FiMapPin /> Sổ địa chỉ giao hàng</h3>
            <button className="btn btn-secondary btn-sm" onClick={() => setShowAddrForm(!showAddrForm)}>
              {showAddrForm ? 'Đóng' : '+ Thêm địa chỉ'}
            </button>
          </div>

          {showAddrForm && (
            <form onSubmit={handleAddAddress} style={{ marginBottom: '20px', padding: '16px', background: 'var(--bg-secondary)', borderRadius: 'var(--radius-sm)' }}>
              <div className="form-group">
                <input type="text" className="form-input" placeholder="Nhãn (VD: Nhà, Công ty)" value={addrForm.label}
                  onChange={e => setAddrForm({ ...addrForm, label: e.target.value })} />
              </div>
              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '12px' }}>
                <input type="text" className="form-input" placeholder="Tên người nhận" value={addrForm.recipient_name}
                  onChange={e => setAddrForm({ ...addrForm, recipient_name: e.target.value })} required />
                <input type="text" className="form-input" placeholder="Số điện thoại" value={addrForm.phone}
                  onChange={e => setAddrForm({ ...addrForm, phone: e.target.value })} required />
              </div>
              <div className="form-group" style={{ marginTop: '12px' }}>
                <textarea className="form-input" placeholder="Địa chỉ chi tiết (số nhà, đường, phường...)" value={addrForm.address_line}
                  onChange={e => setAddrForm({ ...addrForm, address_line: e.target.value })} required style={{ minHeight: '60px' }} />
              </div>
              <div className="form-group">
                <input type="text" className="form-input" placeholder="Thành phố / Tỉnh" value={addrForm.city}
                  onChange={e => setAddrForm({ ...addrForm, city: e.target.value })} />
              </div>
              <button type="submit" className="btn btn-primary btn-sm">Lưu địa chỉ</button>
            </form>
          )}

          {addresses.length > 0 ? addresses.map(addr => (
            <div key={addr.id} style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', padding: '12px 0', borderBottom: '1px solid var(--border-color)' }}>
              <div>
                <div style={{ fontWeight: '600' }}>
                  {addr.label || 'Địa chỉ'} {addr.is_default && <FiStar style={{ color: '#f59e0b', verticalAlign: 'middle' }} size={14} />}
                </div>
                <div style={{ color: 'var(--text-muted)', fontSize: '0.85rem', marginTop: '2px' }}>
                  {addr.recipient_name} · {addr.phone}
                </div>
                <div style={{ color: 'var(--text-secondary)', fontSize: '0.85rem' }}>
                  {addr.address_line}{addr.city ? `, ${addr.city}` : ''}
                </div>
              </div>
              <div style={{ display: 'flex', gap: '8px' }}>
                {!addr.is_default && (
                  <button className="btn btn-secondary btn-sm" onClick={async () => {
                    await profileAPI.setDefaultAddress(addr.id);
                    fetchProfile();
                  }}>Mặc định</button>
                )}
                <button onClick={async () => { await profileAPI.deleteAddress(addr.id); fetchProfile(); }}
                  style={{ background: 'none', border: 'none', color: 'var(--danger)', cursor: 'pointer' }}>
                  <FiTrash2 size={16} />
                </button>
              </div>
            </div>
          )) : (
            <p style={{ color: 'var(--text-muted)' }}>Chưa có địa chỉ giao hàng nào</p>
          )}
        </div>
      )}
    </div>
  );
}
