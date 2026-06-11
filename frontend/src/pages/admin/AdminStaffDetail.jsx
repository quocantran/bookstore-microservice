import { useState, useEffect } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { adminAPI } from '../../api';
import { FiArrowLeft, FiUser, FiMail, FiShield, FiCalendar, FiCheckCircle, FiXCircle } from 'react-icons/fi';

export default function AdminStaffDetail() {
  const { id } = useParams();
  const navigate = useNavigate();
  const [staff, setStaff] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    adminAPI.staffDetail(id)
      .then(res => setStaff(res.data.staff || null))
      .catch(() => {})
      .finally(() => setLoading(false));
  }, [id]);

  if (loading) return <div className="loading-spinner"><div className="spinner"></div></div>;
  if (!staff) return (
    <div className="empty-state">
      <p>Không tìm thấy nhân viên</p>
      <button className="btn btn-secondary" onClick={() => navigate('/admin/staff')}><FiArrowLeft /> Quay lại</button>
    </div>
  );

  const ROLE_LABELS = { STAFF: 'Nhân viên', SENIOR_STAFF: 'Nhân viên cấp cao' };

  return (
    <div>
      <div className="admin-content-header">
        <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
          <button className="btn btn-secondary btn-sm" onClick={() => navigate('/admin/staff')}><FiArrowLeft size={16} /></button>
          <div>
            <h1>Chi tiết nhân viên</h1>
            <p>#{staff.id} — {staff.name}</p>
          </div>
        </div>
      </div>

      <div style={{ maxWidth: '600px' }}>
        <div className="card card-body" style={{ padding: '28px' }}>
          <h3 style={{ marginBottom: '20px', display: 'flex', alignItems: 'center', gap: '8px' }}>
            <FiUser size={18} color="var(--accent-primary)" /> Thông tin nhân viên
          </h3>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
            <InfoRow icon={<FiUser />} label="Họ tên" value={staff.name} />
            <InfoRow icon={<FiMail />} label="Email" value={staff.email} />
            <InfoRow icon={<FiShield />} label="Vai trò" value={ROLE_LABELS[staff.role] || staff.role} />
            <InfoRow icon={staff.is_active ? <FiCheckCircle color="#00e58f" /> : <FiXCircle color="#ff5252" />}
              label="Trạng thái"
              value={
                <span className={`badge ${staff.is_active ? 'badge-success' : 'badge-danger'}`}>
                  {staff.is_active ? 'Đang hoạt động' : 'Đã khóa'}
                </span>
              }
            />
            <InfoRow icon={<FiCalendar />} label="Ngày tạo"
              value={new Date(staff.created_at).toLocaleDateString('vi-VN', { day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit' })} />
          </div>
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
