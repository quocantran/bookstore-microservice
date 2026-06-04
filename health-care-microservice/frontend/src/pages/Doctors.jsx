import { useState, useEffect } from 'react';
import { FiPlus, FiEdit2, FiSearch, FiX, FiEye, FiClock, FiTrash2 } from 'react-icons/fi';
import { toast } from 'react-toastify';
import { doctorApi } from '../services/api';

const DAYS = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'];

const emptyForm = {
  full_name: '',
  specialization: '',
  years_experience: 0,
  email: '',
  phone: '',
  status: 'available',
  working_schedules: [],
};

const emptySchedule = {
  day_of_week: 0,
  start_time: '08:00',
  end_time: '12:00',
  slot_minutes: 30,
  is_active: true,
};

function Doctors() {
  const [doctors, setDoctors] = useState([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState('');
  const [showModal, setShowModal] = useState(false);
  const [showDetail, setShowDetail] = useState(null);
  const [showAvailability, setShowAvailability] = useState(null);
  const [availability, setAvailability] = useState(null);
  const [editingId, setEditingId] = useState(null);
  const [form, setForm] = useState({ ...emptyForm });
  const [saving, setSaving] = useState(false);

  useEffect(() => { loadDoctors(); }, []);

  async function loadDoctors() {
    try {
      const data = await doctorApi.getAll();
      setDoctors(data);
    } catch (err) {
      toast.error('Failed to load doctors');
    } finally {
      setLoading(false);
    }
  }

  function openCreate() {
    setEditingId(null);
    setForm({ ...emptyForm, working_schedules: [] });
    setShowModal(true);
  }

  function openEdit(doctor) {
    setEditingId(doctor.id);
    setForm({
      full_name: doctor.full_name,
      specialization: doctor.specialization,
      years_experience: doctor.years_experience,
      email: doctor.email,
      phone: doctor.phone,
      status: doctor.status,
      working_schedules: doctor.working_schedules.map(s => ({
        day_of_week: s.day_of_week,
        start_time: s.start_time,
        end_time: s.end_time,
        slot_minutes: s.slot_minutes,
        is_active: s.is_active,
      })),
    });
    setShowModal(true);
  }

  async function handleSubmit(e) {
    e.preventDefault();
    setSaving(true);
    try {
      if (editingId) {
        await doctorApi.update(editingId, form);
        toast.success('Doctor updated successfully');
      } else {
        await doctorApi.create(form);
        toast.success('Doctor created successfully');
      }
      setShowModal(false);
      loadDoctors();
    } catch (err) {
      toast.error(err.message);
    } finally {
      setSaving(false);
    }
  }

  function addSchedule() {
    setForm({
      ...form,
      working_schedules: [...form.working_schedules, { ...emptySchedule }],
    });
  }

  function removeSchedule(idx) {
    const schedules = form.working_schedules.filter((_, i) => i !== idx);
    setForm({ ...form, working_schedules: schedules });
  }

  function updateSchedule(idx, field, value) {
    const schedules = [...form.working_schedules];
    schedules[idx] = { ...schedules[idx], [field]: value };
    setForm({ ...form, working_schedules: schedules });
  }

  async function viewAvailability(doctor) {
    setShowAvailability(doctor);
    setAvailability(null);
    try {
      const data = await doctorApi.getAvailability(doctor.id);
      setAvailability(data);
    } catch (err) {
      toast.error('Failed to load availability');
    }
  }

  const filtered = doctors.filter(d => {
    const term = search.toLowerCase();
    return (
      d.full_name.toLowerCase().includes(term) ||
      d.specialization.toLowerCase().includes(term) ||
      d.email.toLowerCase().includes(term)
    );
  });

  if (loading) {
    return (
      <div className="loading-container">
        <div className="spinner"></div>
        <div className="loading-text">Loading doctors...</div>
      </div>
    );
  }

  return (
    <div className="fade-in">
      <div className="page-header">
        <div className="page-header-actions">
          <div>
            <h1>Doctors</h1>
            <p>Manage doctor profiles and schedules</p>
          </div>
          <button id="btn-add-doctor" className="btn btn-primary" onClick={openCreate}>
            <FiPlus /> Add Doctor
          </button>
        </div>
      </div>

      <div className="filter-row" style={{ marginBottom: 20 }}>
        <div className="search-bar" style={{ flex: 1, maxWidth: 400 }}>
          <FiSearch className="search-icon" />
          <input
            placeholder="Search by name, specialization, email..."
            value={search}
            onChange={e => setSearch(e.target.value)}
          />
        </div>
      </div>

      {filtered.length === 0 ? (
        <div className="empty-state">
          <div className="empty-icon">👨‍⚕️</div>
          <h3>No doctors found</h3>
          <p>Add a new doctor or adjust your search.</p>
        </div>
      ) : (
        <div className="table-container">
          <table>
            <thead>
              <tr>
                <th>Name</th>
                <th>Specialization</th>
                <th>Experience</th>
                <th>Phone</th>
                <th>Email</th>
                <th>Status</th>
                <th>Schedules</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {filtered.map(d => (
                <tr key={d.id}>
                  <td style={{ fontWeight: 600 }}>{d.full_name}</td>
                  <td>{d.specialization}</td>
                  <td>{d.years_experience} years</td>
                  <td>{d.phone}</td>
                  <td style={{ color: 'var(--text-secondary)' }}>{d.email}</td>
                  <td><span className={`badge badge-${d.status}`}>{d.status.replace('_', ' ')}</span></td>
                  <td style={{ color: 'var(--text-muted)' }}>{d.working_schedules?.length || 0} slots</td>
                  <td>
                    <div className="action-buttons">
                      <button className="btn btn-sm btn-secondary btn-icon" title="View" onClick={() => setShowDetail(d)}>
                        <FiEye />
                      </button>
                      <button className="btn btn-sm btn-secondary btn-icon" title="Availability" onClick={() => viewAvailability(d)}>
                        <FiClock />
                      </button>
                      <button className="btn btn-sm btn-secondary btn-icon" title="Edit" onClick={() => openEdit(d)}>
                        <FiEdit2 />
                      </button>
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
              <h2>Doctor Details</h2>
              <button className="modal-close" onClick={() => setShowDetail(null)}><FiX /></button>
            </div>
            <div className="modal-body">
              <div className="detail-grid">
                <div className="detail-item">
                  <div className="detail-label">Full Name</div>
                  <div className="detail-value">{showDetail.full_name}</div>
                </div>
                <div className="detail-item">
                  <div className="detail-label">Specialization</div>
                  <div className="detail-value">{showDetail.specialization}</div>
                </div>
                <div className="detail-item">
                  <div className="detail-label">Experience</div>
                  <div className="detail-value">{showDetail.years_experience} years</div>
                </div>
                <div className="detail-item">
                  <div className="detail-label">Status</div>
                  <div className="detail-value">
                    <span className={`badge badge-${showDetail.status}`}>{showDetail.status.replace('_', ' ')}</span>
                  </div>
                </div>
                <div className="detail-item">
                  <div className="detail-label">Phone</div>
                  <div className="detail-value">{showDetail.phone}</div>
                </div>
                <div className="detail-item">
                  <div className="detail-label">Email</div>
                  <div className="detail-value">{showDetail.email}</div>
                </div>
              </div>

              {showDetail.working_schedules?.length > 0 && (
                <div style={{ marginTop: 20 }}>
                  <h3 style={{ fontSize: '1rem', fontWeight: 600, marginBottom: 12, color: 'var(--text-secondary)' }}>
                    Working Schedules
                  </h3>
                  <div className="schedule-list">
                    {showDetail.working_schedules.map((s, i) => (
                      <div key={i} className="schedule-item">
                        <span className="schedule-day">{DAYS[s.day_of_week]}</span>
                        <span className="schedule-time">{s.start_time} — {s.end_time}</span>
                        <span className="schedule-slot">{s.slot_minutes} min/slot</span>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          </div>
        </div>
      )}

      {/* Availability Modal */}
      {showAvailability && (
        <div className="modal-overlay" onClick={() => setShowAvailability(null)}>
          <div className="modal" onClick={e => e.stopPropagation()} style={{ maxWidth: 650 }}>
            <div className="modal-header">
              <h2>Availability — {showAvailability.full_name}</h2>
              <button className="modal-close" onClick={() => setShowAvailability(null)}><FiX /></button>
            </div>
            <div className="modal-body">
              {!availability ? (
                <div className="loading-container">
                  <div className="spinner"></div>
                  <div className="loading-text">Loading availability...</div>
                </div>
              ) : availability.slots !== undefined ? (
                <div>
                  <p style={{ color: 'var(--text-secondary)', marginBottom: 12 }}>
                    Date: {availability.date}
                  </p>
                  {availability.slots.length === 0 ? (
                    <p style={{ color: 'var(--text-muted)' }}>No available slots for this date.</p>
                  ) : (
                    <div className="slots-grid">
                      {availability.slots.map((slot, i) => (
                        <span key={i} className="slot-chip">{new Date(slot).toLocaleTimeString('vi-VN', { hour: '2-digit', minute: '2-digit' })}</span>
                      ))}
                    </div>
                  )}
                </div>
              ) : (
                <div className="availability-section">
                  <h3>Next 7 Days</h3>
                  {availability.availability?.map((day, i) => (
                    <div key={i} className="date-slot-group">
                      <div className="date-label">
                        {new Date(day.date).toLocaleDateString('vi-VN', { weekday: 'long', day: '2-digit', month: '2-digit', year: 'numeric' })}
                      </div>
                      {day.slots.length === 0 ? (
                        <p style={{ color: 'var(--text-muted)', fontSize: '0.85rem', marginLeft: 8 }}>No slots</p>
                      ) : (
                        <div className="slots-grid">
                          {day.slots.map((slot, j) => (
                            <span key={j} className="slot-chip">
                              {new Date(slot).toLocaleTimeString('vi-VN', { hour: '2-digit', minute: '2-digit' })}
                            </span>
                          ))}
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        </div>
      )}

      {/* Create / Edit Modal */}
      {showModal && (
        <div className="modal-overlay" onClick={() => setShowModal(false)}>
          <div className="modal" onClick={e => e.stopPropagation()} style={{ maxWidth: 700 }}>
            <div className="modal-header">
              <h2>{editingId ? 'Edit Doctor' : 'Add New Doctor'}</h2>
              <button className="modal-close" onClick={() => setShowModal(false)}><FiX /></button>
            </div>
            <form onSubmit={handleSubmit}>
              <div className="modal-body">
                <div className="form-grid">
                  <div className="form-group full-width">
                    <label className="form-label">Full Name *</label>
                    <input className="form-input" required value={form.full_name}
                      onChange={e => setForm({ ...form, full_name: e.target.value })}
                      placeholder="BS. Nguyen Van A" />
                  </div>
                  <div className="form-group">
                    <label className="form-label">Specialization *</label>
                    <input className="form-input" required value={form.specialization}
                      onChange={e => setForm({ ...form, specialization: e.target.value })}
                      placeholder="Cardiology" />
                  </div>
                  <div className="form-group">
                    <label className="form-label">Years of Experience *</label>
                    <input className="form-input" type="number" min="0" required value={form.years_experience}
                      onChange={e => setForm({ ...form, years_experience: parseInt(e.target.value) || 0 })} />
                  </div>
                  <div className="form-group">
                    <label className="form-label">Email *</label>
                    <input className="form-input" type="email" required value={form.email}
                      onChange={e => setForm({ ...form, email: e.target.value })} placeholder="doctor@hospital.vn" />
                  </div>
                  <div className="form-group">
                    <label className="form-label">Phone *</label>
                    <input className="form-input" required value={form.phone}
                      onChange={e => setForm({ ...form, phone: e.target.value })} placeholder="0901111111" />
                  </div>
                  <div className="form-group full-width">
                    <label className="form-label">Status</label>
                    <select className="form-select" value={form.status}
                      onChange={e => setForm({ ...form, status: e.target.value })}>
                      <option value="available">Available</option>
                      <option value="unavailable">Unavailable</option>
                      <option value="on_leave">On Leave</option>
                    </select>
                  </div>
                </div>

                {/* Working Schedules */}
                <div style={{ marginTop: 20 }}>
                  <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 12 }}>
                    <label className="form-label" style={{ margin: 0 }}>Working Schedules</label>
                    <button type="button" className="btn btn-sm btn-secondary" onClick={addSchedule}>
                      <FiPlus /> Add Schedule
                    </button>
                  </div>
                  {form.working_schedules.map((s, idx) => (
                    <div key={idx} className="schedule-item" style={{ marginBottom: 8, gap: 8, flexWrap: 'wrap' }}>
                      <select className="form-select" style={{ width: 130, padding: '6px 10px', fontSize: '0.85rem' }}
                        value={s.day_of_week} onChange={e => updateSchedule(idx, 'day_of_week', parseInt(e.target.value))}>
                        {DAYS.map((d, i) => <option key={i} value={i}>{d}</option>)}
                      </select>
                      <input type="time" className="form-input" style={{ width: 110, padding: '6px 10px', fontSize: '0.85rem' }}
                        value={s.start_time} onChange={e => updateSchedule(idx, 'start_time', e.target.value)} />
                      <span style={{ color: 'var(--text-muted)' }}>—</span>
                      <input type="time" className="form-input" style={{ width: 110, padding: '6px 10px', fontSize: '0.85rem' }}
                        value={s.end_time} onChange={e => updateSchedule(idx, 'end_time', e.target.value)} />
                      <input type="number" className="form-input" style={{ width: 70, padding: '6px 10px', fontSize: '0.85rem' }}
                        value={s.slot_minutes} min="10" max="120"
                        onChange={e => updateSchedule(idx, 'slot_minutes', parseInt(e.target.value) || 30)} />
                      <span style={{ color: 'var(--text-muted)', fontSize: '0.8rem' }}>min</span>
                      <button type="button" className="btn btn-sm btn-danger btn-icon" onClick={() => removeSchedule(idx)}>
                        <FiTrash2 />
                      </button>
                    </div>
                  ))}
                  {form.working_schedules.length === 0 && (
                    <p style={{ color: 'var(--text-muted)', fontSize: '0.85rem' }}>No schedules added yet.</p>
                  )}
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

export default Doctors;
