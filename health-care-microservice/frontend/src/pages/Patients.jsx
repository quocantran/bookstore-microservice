import { useState, useEffect } from 'react';
import { FiPlus, FiEdit2, FiTrash2, FiSearch, FiX, FiEye } from 'react-icons/fi';
import { toast } from 'react-toastify';
import { patientApi } from '../services/api';

const emptyForm = {
  medical_record_number: '',
  first_name: '',
  last_name: '',
  date_of_birth: '',
  gender: 'male',
  phone: '',
  email: '',
  address: '',
  emergency_contact_name: '',
  emergency_contact_phone: '',
};

function Patients() {
  const [patients, setPatients] = useState([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState('');
  const [showModal, setShowModal] = useState(false);
  const [showDetail, setShowDetail] = useState(null);
  const [editingId, setEditingId] = useState(null);
  const [form, setForm] = useState({ ...emptyForm });
  const [saving, setSaving] = useState(false);

  useEffect(() => { loadPatients(); }, []);

  async function loadPatients() {
    try {
      const data = await patientApi.getAll(true);
      setPatients(data);
    } catch (err) {
      toast.error('Failed to load patients');
    } finally {
      setLoading(false);
    }
  }

  function openCreate() {
    setEditingId(null);
    setForm({ ...emptyForm });
    setShowModal(true);
  }

  function openEdit(patient) {
    setEditingId(patient.id);
    setForm({
      medical_record_number: patient.medical_record_number,
      first_name: patient.first_name,
      last_name: patient.last_name,
      date_of_birth: patient.date_of_birth,
      gender: patient.gender,
      phone: patient.phone,
      email: patient.email,
      address: patient.address || '',
      emergency_contact_name: patient.emergency_contact_name || '',
      emergency_contact_phone: patient.emergency_contact_phone || '',
    });
    setShowModal(true);
  }

  async function handleSubmit(e) {
    e.preventDefault();
    setSaving(true);
    try {
      if (editingId) {
        await patientApi.update(editingId, form);
        toast.success('Patient updated successfully');
      } else {
        await patientApi.create(form);
        toast.success('Patient created successfully');
      }
      setShowModal(false);
      loadPatients();
    } catch (err) {
      toast.error(err.message);
    } finally {
      setSaving(false);
    }
  }

  async function handleDelete(id) {
    if (!confirm('Are you sure you want to deactivate this patient?')) return;
    try {
      await patientApi.delete(id);
      toast.success('Patient deactivated');
      loadPatients();
    } catch (err) {
      toast.error(err.message);
    }
  }

  const filtered = patients.filter(p => {
    const term = search.toLowerCase();
    return (
      p.first_name.toLowerCase().includes(term) ||
      p.last_name.toLowerCase().includes(term) ||
      p.medical_record_number.toLowerCase().includes(term) ||
      p.email.toLowerCase().includes(term) ||
      p.phone.includes(term)
    );
  });

  if (loading) {
    return (
      <div className="loading-container">
        <div className="spinner"></div>
        <div className="loading-text">Loading patients...</div>
      </div>
    );
  }

  return (
    <div className="fade-in">
      <div className="page-header">
        <div className="page-header-actions">
          <div>
            <h1>Patients</h1>
            <p>Manage patient records</p>
          </div>
          <button id="btn-add-patient" className="btn btn-primary" onClick={openCreate}>
            <FiPlus /> Add Patient
          </button>
        </div>
      </div>

      <div className="filter-row" style={{ marginBottom: 20 }}>
        <div className="search-bar" style={{ flex: 1, maxWidth: 400 }}>
          <FiSearch className="search-icon" />
          <input
            placeholder="Search by name, MRN, email, phone..."
            value={search}
            onChange={e => setSearch(e.target.value)}
          />
        </div>
      </div>

      {filtered.length === 0 ? (
        <div className="empty-state">
          <div className="empty-icon">👤</div>
          <h3>No patients found</h3>
          <p>Add a new patient or adjust your search.</p>
        </div>
      ) : (
        <div className="table-container">
          <table>
            <thead>
              <tr>
                <th>MRN</th>
                <th>Name</th>
                <th>Date of Birth</th>
                <th>Gender</th>
                <th>Phone</th>
                <th>Email</th>
                <th>Status</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {filtered.map(p => (
                <tr key={p.id}>
                  <td style={{ fontWeight: 600, color: 'var(--primary-light)' }}>{p.medical_record_number}</td>
                  <td>{p.first_name} {p.last_name}</td>
                  <td>{p.date_of_birth}</td>
                  <td><span className={`badge badge-${p.gender}`}>{p.gender}</span></td>
                  <td>{p.phone}</td>
                  <td style={{ color: 'var(--text-secondary)' }}>{p.email}</td>
                  <td>
                    <span className={`badge ${p.is_active ? 'badge-active' : 'badge-inactive'}`}>
                      {p.is_active ? 'Active' : 'Inactive'}
                    </span>
                  </td>
                  <td>
                    <div className="action-buttons">
                      <button className="btn btn-sm btn-secondary btn-icon" title="View" onClick={() => setShowDetail(p)}>
                        <FiEye />
                      </button>
                      <button className="btn btn-sm btn-secondary btn-icon" title="Edit" onClick={() => openEdit(p)}>
                        <FiEdit2 />
                      </button>
                      {p.is_active && (
                        <button className="btn btn-sm btn-danger btn-icon" title="Deactivate" onClick={() => handleDelete(p.id)}>
                          <FiTrash2 />
                        </button>
                      )}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {/* Detail Modal */}
      {showDetail && (
        <div className="modal-overlay" onClick={() => setShowDetail(null)}>
          <div className="modal" onClick={e => e.stopPropagation()} style={{ maxWidth: 650 }}>
            <div className="modal-header">
              <h2>Patient Details</h2>
              <button className="modal-close" onClick={() => setShowDetail(null)}><FiX /></button>
            </div>
            <div className="modal-body">
              <div className="detail-grid">
                <div className="detail-item">
                  <div className="detail-label">Medical Record #</div>
                  <div className="detail-value">{showDetail.medical_record_number}</div>
                </div>
                <div className="detail-item">
                  <div className="detail-label">Full Name</div>
                  <div className="detail-value">{showDetail.first_name} {showDetail.last_name}</div>
                </div>
                <div className="detail-item">
                  <div className="detail-label">Date of Birth</div>
                  <div className="detail-value">{showDetail.date_of_birth}</div>
                </div>
                <div className="detail-item">
                  <div className="detail-label">Gender</div>
                  <div className="detail-value"><span className={`badge badge-${showDetail.gender}`}>{showDetail.gender}</span></div>
                </div>
                <div className="detail-item">
                  <div className="detail-label">Phone</div>
                  <div className="detail-value">{showDetail.phone}</div>
                </div>
                <div className="detail-item">
                  <div className="detail-label">Email</div>
                  <div className="detail-value">{showDetail.email}</div>
                </div>
                <div className="detail-item full-width" style={{ gridColumn: '1 / -1' }}>
                  <div className="detail-label">Address</div>
                  <div className="detail-value">{showDetail.address || '—'}</div>
                </div>
                <div className="detail-item">
                  <div className="detail-label">Emergency Contact</div>
                  <div className="detail-value">{showDetail.emergency_contact_name || '—'}</div>
                </div>
                <div className="detail-item">
                  <div className="detail-label">Emergency Phone</div>
                  <div className="detail-value">{showDetail.emergency_contact_phone || '—'}</div>
                </div>
                <div className="detail-item">
                  <div className="detail-label">Status</div>
                  <div className="detail-value">
                    <span className={`badge ${showDetail.is_active ? 'badge-active' : 'badge-inactive'}`}>
                      {showDetail.is_active ? 'Active' : 'Inactive'}
                    </span>
                  </div>
                </div>
                <div className="detail-item">
                  <div className="detail-label">Created At</div>
                  <div className="detail-value">{new Date(showDetail.created_at).toLocaleString('vi-VN')}</div>
                </div>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Create / Edit Modal */}
      {showModal && (
        <div className="modal-overlay" onClick={() => setShowModal(false)}>
          <div className="modal" onClick={e => e.stopPropagation()}>
            <div className="modal-header">
              <h2>{editingId ? 'Edit Patient' : 'Add New Patient'}</h2>
              <button className="modal-close" onClick={() => setShowModal(false)}><FiX /></button>
            </div>
            <form onSubmit={handleSubmit}>
              <div className="modal-body">
                <div className="form-grid">
                  <div className="form-group">
                    <label className="form-label">Medical Record Number *</label>
                    <input className="form-input" required value={form.medical_record_number}
                      onChange={e => setForm({ ...form, medical_record_number: e.target.value })}
                      placeholder="MRN-001" />
                  </div>
                  <div className="form-group">
                    <label className="form-label">Gender *</label>
                    <select className="form-select" required value={form.gender}
                      onChange={e => setForm({ ...form, gender: e.target.value })}>
                      <option value="male">Male</option>
                      <option value="female">Female</option>
                      <option value="other">Other</option>
                    </select>
                  </div>
                  <div className="form-group">
                    <label className="form-label">First Name *</label>
                    <input className="form-input" required value={form.first_name}
                      onChange={e => setForm({ ...form, first_name: e.target.value })} />
                  </div>
                  <div className="form-group">
                    <label className="form-label">Last Name *</label>
                    <input className="form-input" required value={form.last_name}
                      onChange={e => setForm({ ...form, last_name: e.target.value })} />
                  </div>
                  <div className="form-group">
                    <label className="form-label">Date of Birth *</label>
                    <input className="form-input" type="date" required value={form.date_of_birth}
                      onChange={e => setForm({ ...form, date_of_birth: e.target.value })} />
                  </div>
                  <div className="form-group">
                    <label className="form-label">Phone *</label>
                    <input className="form-input" required value={form.phone}
                      onChange={e => setForm({ ...form, phone: e.target.value })} placeholder="0901234567" />
                  </div>
                  <div className="form-group full-width">
                    <label className="form-label">Email *</label>
                    <input className="form-input" type="email" required value={form.email}
                      onChange={e => setForm({ ...form, email: e.target.value })} placeholder="patient@email.com" />
                  </div>
                  <div className="form-group full-width">
                    <label className="form-label">Address</label>
                    <textarea className="form-textarea" value={form.address}
                      onChange={e => setForm({ ...form, address: e.target.value })} rows={2} />
                  </div>
                  <div className="form-group">
                    <label className="form-label">Emergency Contact Name</label>
                    <input className="form-input" value={form.emergency_contact_name}
                      onChange={e => setForm({ ...form, emergency_contact_name: e.target.value })} />
                  </div>
                  <div className="form-group">
                    <label className="form-label">Emergency Contact Phone</label>
                    <input className="form-input" value={form.emergency_contact_phone}
                      onChange={e => setForm({ ...form, emergency_contact_phone: e.target.value })} />
                  </div>
                </div>
              </div>
              <div className="modal-footer">
                <button type="button" className="btn btn-secondary" onClick={() => setShowModal(false)}>Cancel</button>
                <button type="submit" className="btn btn-primary" disabled={saving}>
                  {saving ? 'Saving...' : editingId ? 'Update' : 'Create'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}

export default Patients;
