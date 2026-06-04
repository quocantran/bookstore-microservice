import { useState } from 'react';
import { FiEdit2, FiX } from 'react-icons/fi';
import { toast } from 'react-toastify';
import { useAuth } from '../../context/AuthContext';
import { patientApi } from '../../services/api';

function PatientProfile() {
  const { user, updateUser } = useAuth();
  const [editing, setEditing] = useState(false);
  const [form, setForm] = useState({ ...user });
  const [saving, setSaving] = useState(false);

  async function handleSave(e) {
    e.preventDefault();
    setSaving(true);
    try {
      const updated = await patientApi.update(user.id, {
        first_name: form.first_name, last_name: form.last_name,
        phone: form.phone, address: form.address,
        emergency_contact_name: form.emergency_contact_name,
        emergency_contact_phone: form.emergency_contact_phone,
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
          <div><h1>My Profile</h1><p>View and edit your information</p></div>
          {!editing && <button className="btn btn-primary" onClick={() => { setForm({ ...user }); setEditing(true); }}><FiEdit2 /> Edit</button>}
        </div>
      </div>

      {!editing ? (
        <div className="card">
          <div className="detail-grid">
            <div className="detail-item"><div className="detail-label">Medical Record #</div><div className="detail-value">{user.medical_record_number}</div></div>
            <div className="detail-item"><div className="detail-label">Name</div><div className="detail-value">{user.first_name} {user.last_name}</div></div>
            <div className="detail-item"><div className="detail-label">Date of Birth</div><div className="detail-value">{user.date_of_birth}</div></div>
            <div className="detail-item"><div className="detail-label">Gender</div><div className="detail-value"><span className={`badge badge-${user.gender}`}>{user.gender}</span></div></div>
            <div className="detail-item"><div className="detail-label">Phone</div><div className="detail-value">{user.phone}</div></div>
            <div className="detail-item"><div className="detail-label">Email</div><div className="detail-value">{user.email}</div></div>
            <div className="detail-item" style={{ gridColumn: '1/-1' }}><div className="detail-label">Address</div><div className="detail-value">{user.address || '-'}</div></div>
            <div className="detail-item"><div className="detail-label">Emergency Contact</div><div className="detail-value">{user.emergency_contact_name || '-'}</div></div>
            <div className="detail-item"><div className="detail-label">Emergency Phone</div><div className="detail-value">{user.emergency_contact_phone || '-'}</div></div>
          </div>
        </div>
      ) : (
        <div className="card">
          <form onSubmit={handleSave}>
            <div className="form-grid">
              <div className="form-group"><label className="form-label">First Name</label><input className="form-input" required value={form.first_name} onChange={e => setForm({ ...form, first_name: e.target.value })} /></div>
              <div className="form-group"><label className="form-label">Last Name</label><input className="form-input" required value={form.last_name} onChange={e => setForm({ ...form, last_name: e.target.value })} /></div>
              <div className="form-group"><label className="form-label">Phone</label><input className="form-input" required value={form.phone} onChange={e => setForm({ ...form, phone: e.target.value })} /></div>
              <div className="form-group"><label className="form-label">Email</label><input className="form-input" disabled value={form.email} /></div>
              <div className="form-group full-width"><label className="form-label">Address</label><textarea className="form-textarea" value={form.address || ''} onChange={e => setForm({ ...form, address: e.target.value })} rows={2} /></div>
              <div className="form-group"><label className="form-label">Emergency Contact</label><input className="form-input" value={form.emergency_contact_name || ''} onChange={e => setForm({ ...form, emergency_contact_name: e.target.value })} /></div>
              <div className="form-group"><label className="form-label">Emergency Phone</label><input className="form-input" value={form.emergency_contact_phone || ''} onChange={e => setForm({ ...form, emergency_contact_phone: e.target.value })} /></div>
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

export default PatientProfile;
