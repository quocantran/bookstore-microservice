import { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { useAuth } from '../../contexts/AuthContext';
import { adminAPI } from '../../api';
import toast from 'react-hot-toast';
import { FiPlus, FiEye, FiTrash2, FiX } from 'react-icons/fi';

export default function AdminStaff() {
  const { isAdmin, isSeniorStaff, user } = useAuth();
  const canManageStaff = isAdmin || isSeniorStaff;
  const navigate = useNavigate();
  const [staffList, setStaffList] = useState([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState('');
  const [showForm, setShowForm] = useState(false);
  const [form, setForm] = useState({ name: '', email: '', password: '', role: 'STAFF' });

  const fetchStaff = () => {
    setLoading(true);
    adminAPI.staffList()
      .then(res => setStaffList(res.data.staff || []))
      .catch(() => {})
      .finally(() => setLoading(false));
  };

  useEffect(() => { fetchStaff(); }, []);

  const filtered = staffList.filter(s =>
    !search || s.name?.toLowerCase().includes(search.toLowerCase()) || s.email?.toLowerCase().includes(search.toLowerCase())
  );

  const handleCreate = async (e) => {
    e.preventDefault();
    try {
      await adminAPI.staffCreate(form);
      toast.success('Thêm nhân viên thành công!');
      setShowForm(false);
      setForm({ name: '', email: '', password: '', role: 'STAFF' });
      fetchStaff();
    } catch (err) {
      const detail = err.response?.data?.details || err.response?.data;
      toast.error('Thất bại: ' + (typeof detail === 'object' ? JSON.stringify(detail) : detail || 'Lỗi'));
    }
  };

  const handleDelete = async (id, name) => {
    if (!confirm(`Bạn có chắc muốn xóa nhân viên "${name}"?`)) return;
    try {
      await adminAPI.staffDelete(id);
      toast.success('Đã xóa nhân viên');
      fetchStaff();
    } catch { toast.error('Xóa thất bại'); }
  };

  const ROLE_LABELS = { STAFF: 'Nhân viên', SENIOR_STAFF: 'NV Cấp cao' };
  const ROLE_COLORS = { STAFF: 'badge-info', SENIOR_STAFF: 'badge-warning' };

  if (loading) return <div className="loading-spinner"><div className="spinner"></div></div>;

  return (
    <div>
      <div className="admin-content-header">
        <div>
          <h1>Nhân viên</h1>
          <p>{staffList.length} nhân viên trên hệ thống</p>
        </div>
        <div style={{ display: 'flex', gap: '10px', alignItems: 'center' }}>
          <input type="text" className="form-input" placeholder="Tìm nhân viên..." value={search}
            onChange={e => setSearch(e.target.value)} style={{ width: '220px', fontSize: '0.85rem' }} />
          {canManageStaff && (
            <button className="btn btn-primary" onClick={() => setShowForm(!showForm)}>
              {showForm ? <><FiX /> Đóng</> : <><FiPlus /> Thêm</>}
            </button>
          )}
        </div>
      </div>

      {/* Create Form */}
      {showForm && canManageStaff && (
        <form onSubmit={handleCreate} className="card card-body" style={{ marginBottom: '20px', padding: '24px' }}>
          <h3 style={{ marginBottom: '16px' }}>Thêm nhân viên mới</h3>
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '16px' }}>
            <div className="form-group">
              <label className="form-label">Họ tên *</label>
              <input type="text" className="form-input" value={form.name}
                onChange={e => setForm({ ...form, name: e.target.value })} required />
            </div>
            <div className="form-group">
              <label className="form-label">Email *</label>
              <input type="email" className="form-input" value={form.email}
                onChange={e => setForm({ ...form, email: e.target.value })} required />
            </div>
            <div className="form-group">
              <label className="form-label">Mật khẩu *</label>
              <input type="password" className="form-input" value={form.password}
                onChange={e => setForm({ ...form, password: e.target.value })} required minLength={6} />
            </div>
            <div className="form-group">
              <label className="form-label">Vai trò</label>
              <select className="form-input" value={form.role} onChange={e => setForm({ ...form, role: e.target.value })}>
                <option value="STAFF">Nhân viên</option>
                <option value="SENIOR_STAFF">Nhân viên cấp cao</option>
              </select>
            </div>
          </div>
          <div style={{ display: 'flex', gap: '12px', marginTop: '12px' }}>
            <button type="submit" className="btn btn-primary">Tạo nhân viên</button>
            <button type="button" className="btn btn-secondary" onClick={() => setShowForm(false)}>Hủy</button>
          </div>
        </form>
      )}

      {/* Staff Table */}
      <div className="card" style={{ overflow: 'auto' }}>
        <table className="table">
          <thead>
            <tr>
              <th>ID</th><th>Tên</th><th>Email</th><th>Vai trò</th><th>Trạng thái</th><th>Ngày tạo</th><th>Thao tác</th>
            </tr>
          </thead>
          <tbody>
            {filtered.map(s => (
              <tr key={s.id} style={{ cursor: 'pointer' }} onClick={() => navigate(`/admin/staff/${s.id}`)}>
                <td>{s.id}</td>
                <td style={{ fontWeight: '600' }}>{s.name}</td>
                <td>{s.email}</td>
                <td><span className={`badge ${ROLE_COLORS[s.role] || 'badge-info'}`}>{ROLE_LABELS[s.role] || s.role}</span></td>
                <td>
                  <span className={`badge ${s.is_active ? 'badge-success' : 'badge-danger'}`}>
                    {s.is_active ? 'Hoạt động' : 'Khóa'}
                  </span>
                </td>
                <td>{new Date(s.created_at).toLocaleDateString('vi-VN')}</td>
                <td>
                  <div style={{ display: 'flex', gap: '6px' }} onClick={e => e.stopPropagation()}>
                    <button className="btn btn-secondary btn-sm" onClick={() => navigate(`/admin/staff/${s.id}`)}><FiEye size={14} /></button>
                    {canManageStaff && s.id !== (user?.id || user?.user_id) && (
                      <button className="btn btn-danger btn-sm" onClick={() => handleDelete(s.id, s.name)}><FiTrash2 size={14} /></button>
                    )}
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        {filtered.length === 0 && <div className="empty-state"><p>Không tìm thấy nhân viên</p></div>}
      </div>
    </div>
  );
}
