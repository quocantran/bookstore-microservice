import { useState } from 'react';
import { FiEdit2 } from 'react-icons/fi';
import { toast } from 'react-toastify';
import { useAuth } from '../../context/AuthContext';
import { doctorApi } from '../../services/api';

function DoctorProfile() {
  const { user, updateUser } = useAuth();
  const [editing, setEditing] = useState(false);
  const [form, setForm] = useState({ ...user });
  const [saving, setSaving] = useState(false);

  async function handleSave(e) {
    e.preventDefault();
    setSaving(true);
    try {
      const updated = await doctorApi.update(user.id, {
        full_name: form.full_name,
        specialization: form.specialization,
        years_experience: parseInt(form.years_experience),
        phone: form.phone,
        status: form.status,
      });
      updateUser(updated);
      setEditing(false);
      toast.success('Profile updated');
    } catch (e) { toast.error(e.message); }
    finally { setSaving(false); }
  }

  return (
    <div className="fade-in">
      <div className="page-header">
        <div className="page-header-actions">
          <div><h1>My Profile</h1><p>View and edit your doctor profile</p></div>
          {!editing && <button className="btn btn-primary" onClick={() => { setForm({ ...user }); setEditing(true); }}><FiEdit2 /> Edit</button>}
        </div>
      </div>

      {!editing ? (
        <div className="card">
          <div className="detail-grid">
            <div className="detail-item"><div className="detail-label">Full Name</div><div className="detail-value">{user.full_name}</div></div>
            <div className="detail-item"><div className="detail-label">Specialization</div><div className="detail-value">{user.specialization}</div></div>
            <div className="detail-item"><div className="detail-label">Experience</div><div className="detail-value">{user.years_experience} years</div></div>
            <div className="detail-item"><div className="detail-label">Status</div><div className="detail-value"><span className={`badge badge-${user.status}`}>{user.status.replace('_', ' ')}</span></div></div>
            <div className="detail-item"><div className="detail-label">Phone</div><div className="detail-value">{user.phone}</div></div>
            <div className="detail-item"><div className="detail-label">Email</div><div className="detail-value">{user.email}</div></div>
          </div>
        </div>
      ) : (
        <div className="card">
          <form onSubmit={handleSave}>
            <div className="form-grid">
              <div className="form-group full-width"><label className="form-label">Full Name</label><input className="form-input" required value={form.full_name} onChange={e => setForm({ ...form, full_name: e.target.value })} /></div>
              <div className="form-group"><label className="form-label">Specialization</label><input className="form-input" required value={form.specialization} onChange={e => setForm({ ...form, specialization: e.target.value })} /></div>
              <div className="form-group"><label className="form-label">Years Experience</label><input className="form-input" type="number" min="0" required value={form.years_experience} onChange={e => setForm({ ...form, years_experience: e.target.value })} /></div>
              <div className="form-group"><label className="form-label">Phone</label><input className="form-input" required value={form.phone} onChange={e => setForm({ ...form, phone: e.target.value })} /></div>
              <div className="form-group"><label className="form-label">Email</label><input className="form-input" disabled value={form.email} /></div>
              <div className="form-group full-width"><label className="form-label">Status</label>
                <select className="form-select" value={form.status} onChange={e => setForm({ ...form, status: e.target.value })}>
                  <option value="available">Available</option><option value="unavailable">Unavailable</option><option value="on_leave">On Leave</option>
                </select>
              </div>
            </div>
            <div style={{ display: 'flex', gap: 12, marginTop: 20 }}>
              <button type="submit" className="btn btn-primary" disabled={saving}>{saving ? 'Saving...' : 'Save'}</button>
              <button type="button" className="btn btn-secondary" onClick={() => setEditing(false)}>Cancel</button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}

export default DoctorProfile;
