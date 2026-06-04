import { useState, useEffect } from 'react';
import { FiPlus, FiEdit2, FiX, FiSearch, FiEye, FiXCircle, FiCheck, FiCheckCircle } from 'react-icons/fi';
import { toast } from 'react-toastify';
import { appointmentApi, patientApi, doctorApi } from '../services/api';

function Appointments() {
  const [appointments, setAppointments] = useState([]);
  const [patients, setPatients] = useState([]);
  const [doctors, setDoctors] = useState([]);
  const [patientMap, setPatientMap] = useState({});
  const [doctorMap, setDoctorMap] = useState({});
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [showModal, setShowModal] = useState(false);
  const [showDetail, setShowDetail] = useState(null);
  const [editingId, setEditingId] = useState(null);
  const [saving, setSaving] = useState(false);

  const [form, setForm] = useState({
    patient_id: '',
    doctor_id: '',
    appointment_date: '',
    appointment_slot: '',
    reason: '',
    notes: '',
    status: 'scheduled',
  });

  const [availableSlots, setAvailableSlots] = useState([]);
  const [loadingSlots, setLoadingSlots] = useState(false);

  useEffect(() => { loadAll(); }, []);

  async function loadAll() {
    try {
      const [appts, pats, docs] = await Promise.all([
        appointmentApi.getAll(),
        patientApi.getAll(),
        doctorApi.getAll(),
      ]);
      setAppointments(appts);
      setPatients(pats);
      setDoctors(docs);

      const pm = {};
      pats.forEach(p => { pm[p.id] = p; });
      setPatientMap(pm);

      const dm = {};
      docs.forEach(d => { dm[d.id] = d; });
      setDoctorMap(dm);
    } catch (err) {
      toast.error('Failed to load data');
    } finally {
      setLoading(false);
    }
  }

  function openCreate() {
    setEditingId(null);
    setForm({
      patient_id: '',
      doctor_id: '',
      appointment_date: '',
      appointment_slot: '',
      reason: '',
      notes: '',
      status: 'scheduled',
    });
    setAvailableSlots([]);
    setShowModal(true);
  }

  function openEdit(appt) {
    const dt = new Date(appt.appointment_time);
    const dateStr = dt.toISOString().split('T')[0];
    const timeStr = dt.toISOString().slice(0, 16);

    setEditingId(appt.id);
    setForm({
      patient_id: appt.patient_id,
      doctor_id: appt.doctor_id,
      appointment_date: dateStr,
      appointment_slot: timeStr,
      reason: appt.reason || '',
      notes: appt.notes || '',
      status: appt.status,
    });
    setAvailableSlots([]);
    setShowModal(true);
  }

  async function loadSlots() {
    if (!form.doctor_id || !form.appointment_date) return;
    setLoadingSlots(true);
    try {
      const data = await doctorApi.getAvailability(form.doctor_id, form.appointment_date);
      setAvailableSlots(data.slots || []);
    } catch (err) {
      setAvailableSlots([]);
    } finally {
      setLoadingSlots(false);
    }
  }

  useEffect(() => {
    if (showModal && form.doctor_id && form.appointment_date) {
      loadSlots();
    }
  }, [form.doctor_id, form.appointment_date]);

  async function handleSubmit(e) {
    e.preventDefault();

    const appointment_time = form.appointment_slot || `${form.appointment_date}T08:00:00`;

    const payload = {
      patient_id: parseInt(form.patient_id),
      doctor_id: parseInt(form.doctor_id),
      appointment_time: appointment_time,
      reason: form.reason,
      notes: form.notes,
    };

    if (editingId) {
      payload.status = form.status;
    }

    setSaving(true);
    try {
      if (editingId) {
        await appointmentApi.update(editingId, payload);
        toast.success('Appointment updated successfully');
      } else {
        await appointmentApi.create(payload);
        toast.success('Appointment created successfully');
      }
      setShowModal(false);
      loadAll();
    } catch (err) {
      toast.error(err.message);
    } finally {
      setSaving(false);
    }
  }

  async function handleCancel(id) {
    if (!confirm('Are you sure you want to cancel this appointment?')) return;
    try {
      await appointmentApi.cancel(id);
      toast.success('Appointment cancelled');
      loadAll();
    } catch (err) {
      toast.error(err.message);
    }
  }

  async function handleConfirm(id) {
    try {
      await appointmentApi.confirm(id);
      toast.success('Appointment confirmed by doctor');
      loadAll();
    } catch (err) {
      toast.error(err.message);
    }
  }

  async function handleComplete(id) {
    try {
      await appointmentApi.complete(id);
      toast.success('Appointment marked as completed');
      loadAll();
    } catch (err) {
      toast.error(err.message);
    }
  }

  function formatDateTime(dt) {
    if (!dt) return '—';
    return new Date(dt).toLocaleString('vi-VN', {
      day: '2-digit', month: '2-digit', year: 'numeric',
      hour: '2-digit', minute: '2-digit',
    });
  }

  const filtered = appointments.filter(a => {
    const patient = patientMap[a.patient_id];
    const doctor = doctorMap[a.doctor_id];
    const term = search.toLowerCase();

    const matchSearch = !term ||
      (patient && `${patient.first_name} ${patient.last_name}`.toLowerCase().includes(term)) ||
      (doctor && doctor.full_name.toLowerCase().includes(term)) ||
      (a.reason && a.reason.toLowerCase().includes(term));

    const matchStatus = !statusFilter || a.status === statusFilter;

    return matchSearch && matchStatus;
  });

  if (loading) {
    return (
      <div className="loading-container">
        <div className="spinner"></div>
        <div className="loading-text">Loading appointments...</div>
      </div>
    );
  }

  return (
    <div className="fade-in">
      <div className="page-header">
        <div className="page-header-actions">
          <div>
            <h1>Appointments</h1>
            <p>Schedule and manage appointments</p>
          </div>
          <button id="btn-add-appointment" className="btn btn-primary" onClick={openCreate}>
            <FiPlus /> Book Appointment
          </button>
        </div>
      </div>

      <div className="filter-row" style={{ marginBottom: 20 }}>
        <div className="search-bar" style={{ flex: 1, maxWidth: 400 }}>
          <FiSearch className="search-icon" />
          <input
            placeholder="Search by patient, doctor, reason..."
            value={search}
            onChange={e => setSearch(e.target.value)}
          />
        </div>
        <select
          className="form-select"
          style={{ width: 180 }}
          value={statusFilter}
          onChange={e => setStatusFilter(e.target.value)}
        >
          <option value="">All Statuses</option>
          <option value="scheduled">Scheduled</option>
          <option value="confirmed">Confirmed</option>
          <option value="completed">Completed</option>
          <option value="cancelled">Cancelled</option>
        </select>
      </div>

      {filtered.length === 0 ? (
        <div className="empty-state">
          <div className="empty-icon">📅</div>
          <h3>No appointments found</h3>
          <p>Book a new appointment or adjust your filters.</p>
        </div>
      ) : (
        <div className="table-container">
          <table>
            <thead>
              <tr>
                <th>#</th>
                <th>Patient</th>
                <th>Doctor</th>
                <th>Specialization</th>
                <th>Time</th>
                <th>Reason</th>
                <th>Status</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {filtered.map(a => (
                <tr key={a.id}>
                  <td style={{ color: 'var(--text-muted)' }}>{a.id}</td>
                  <td style={{ fontWeight: 600 }}>
                    {patientMap[a.patient_id]
                      ? `${patientMap[a.patient_id].first_name} ${patientMap[a.patient_id].last_name}`
                      : `Patient #${a.patient_id}`}
                  </td>
                  <td>{doctorMap[a.doctor_id]?.full_name || `Doctor #${a.doctor_id}`}</td>
                  <td style={{ color: 'var(--text-secondary)' }}>
                    {doctorMap[a.doctor_id]?.specialization || '—'}
                  </td>
                  <td>{formatDateTime(a.appointment_time)}</td>
                  <td style={{ color: 'var(--text-secondary)', maxWidth: 180, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                    {a.reason || '—'}
                  </td>
                  <td><span className={`badge badge-${a.status}`}>{a.status}</span></td>
                  <td>
                    <div className="action-buttons">
                      <button className="btn btn-sm btn-secondary btn-icon" title="View Details" onClick={() => setShowDetail(a)}>
                        <FiEye />
                      </button>
                      {/* Doctor: Confirm a scheduled appointment */}
                      {a.status === 'scheduled' && (
                        <button className="btn btn-sm btn-success btn-icon" title="Confirm (Doctor)" onClick={() => handleConfirm(a.id)}>
                          <FiCheck />
                        </button>
                      )}
                      {/* Doctor: Mark confirmed appointment as completed */}
                      {a.status === 'confirmed' && (
                        <button className="btn btn-sm btn-success btn-icon" title="Complete (Doctor)" onClick={() => handleComplete(a.id)}>
                          <FiCheckCircle />
                        </button>
                      )}
                      {/* Edit (only scheduled/confirmed) */}
                      {(a.status === 'scheduled' || a.status === 'confirmed') && (
                        <button className="btn btn-sm btn-secondary btn-icon" title="Edit" onClick={() => openEdit(a)}>
                          <FiEdit2 />
                        </button>
                      )}
                      {/* Cancel (only scheduled/confirmed) */}
                      {(a.status === 'scheduled' || a.status === 'confirmed') && (
                        <button className="btn btn-sm btn-danger btn-icon" title="Cancel" onClick={() => handleCancel(a.id)}>
                          <FiXCircle />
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
              <h2>Appointment Details</h2>
              <button className="modal-close" onClick={() => setShowDetail(null)}><FiX /></button>
            </div>
            <div className="modal-body">
              <div className="detail-grid">
                <div className="detail-item">
                  <div className="detail-label">Patient</div>
                  <div className="detail-value">
                    {patientMap[showDetail.patient_id]
                      ? `${patientMap[showDetail.patient_id].first_name} ${patientMap[showDetail.patient_id].last_name}`
                      : `Patient #${showDetail.patient_id}`}
                  </div>
                </div>
                <div className="detail-item">
                  <div className="detail-label">Patient Phone</div>
                  <div className="detail-value">
                    {patientMap[showDetail.patient_id]?.phone || '—'}
                  </div>
                </div>
                <div className="detail-item">
                  <div className="detail-label">Doctor</div>
                  <div className="detail-value">
                    {doctorMap[showDetail.doctor_id]?.full_name || `Doctor #${showDetail.doctor_id}`}
                  </div>
                </div>
                <div className="detail-item">
                  <div className="detail-label">Specialization</div>
                  <div className="detail-value">
                    {doctorMap[showDetail.doctor_id]?.specialization || '—'}
                  </div>
                </div>
                <div className="detail-item">
                  <div className="detail-label">Appointment Time</div>
                  <div className="detail-value">{formatDateTime(showDetail.appointment_time)}</div>
                </div>
                <div className="detail-item">
                  <div className="detail-label">Status</div>
                  <div className="detail-value">
                    <span className={`badge badge-${showDetail.status}`}>{showDetail.status}</span>
                  </div>
                </div>
                <div className="detail-item" style={{ gridColumn: '1 / -1' }}>
                  <div className="detail-label">Reason</div>
                  <div className="detail-value">{showDetail.reason || '—'}</div>
                </div>
                <div className="detail-item" style={{ gridColumn: '1 / -1' }}>
                  <div className="detail-label">Notes</div>
                  <div className="detail-value">{showDetail.notes || '—'}</div>
                </div>
                {showDetail.cancelled_at && (
                  <div className="detail-item">
                    <div className="detail-label">Cancelled At</div>
                    <div className="detail-value">{formatDateTime(showDetail.cancelled_at)}</div>
                  </div>
                )}
                <div className="detail-item">
                  <div className="detail-label">Created At</div>
                  <div className="detail-value">{formatDateTime(showDetail.created_at)}</div>
                </div>
                <div className="detail-item">
                  <div className="detail-label">Last Updated</div>
                  <div className="detail-value">{formatDateTime(showDetail.updated_at)}</div>
                </div>
              </div>

              {/* Action buttons in detail modal */}
              {(showDetail.status === 'scheduled' || showDetail.status === 'confirmed') && (
                <div style={{ marginTop: 20, display: 'flex', gap: 10, justifyContent: 'flex-end' }}>
                  {showDetail.status === 'scheduled' && (
                    <button className="btn btn-success" onClick={() => { handleConfirm(showDetail.id); setShowDetail(null); }}>
                      <FiCheck /> Confirm Appointment
                    </button>
                  )}
                  {showDetail.status === 'confirmed' && (
                    <button className="btn btn-success" onClick={() => { handleComplete(showDetail.id); setShowDetail(null); }}>
                      <FiCheckCircle /> Mark Complete
                    </button>
                  )}
                  <button className="btn btn-danger" onClick={() => { handleCancel(showDetail.id); setShowDetail(null); }}>
                    <FiXCircle /> Cancel
                  </button>
                </div>
              )}
            </div>
          </div>
        </div>
      )}

      {/* Create / Edit Modal */}
      {showModal && (
        <div className="modal-overlay" onClick={() => setShowModal(false)}>
          <div className="modal" onClick={e => e.stopPropagation()} style={{ maxWidth: 650 }}>
            <div className="modal-header">
              <h2>{editingId ? 'Edit Appointment' : 'Book Appointment'}</h2>
              <button className="modal-close" onClick={() => setShowModal(false)}><FiX /></button>
            </div>
            <form onSubmit={handleSubmit}>
              <div className="modal-body">
                <div className="form-grid">
                  <div className="form-group">
                    <label className="form-label">Patient *</label>
                    <select className="form-select" required value={form.patient_id}
                      onChange={e => setForm({ ...form, patient_id: e.target.value })}>
                      <option value="">Select patient</option>
                      {patients.filter(p => p.is_active).map(p => (
                        <option key={p.id} value={p.id}>{p.first_name} {p.last_name} ({p.medical_record_number})</option>
                      ))}
                    </select>
                  </div>
                  <div className="form-group">
                    <label className="form-label">Doctor *</label>
                    <select className="form-select" required value={form.doctor_id}
                      onChange={e => setForm({ ...form, doctor_id: e.target.value, appointment_slot: '' })}>
                      <option value="">Select doctor</option>
                      {doctors.filter(d => d.status === 'available').map(d => (
                        <option key={d.id} value={d.id}>{d.full_name} — {d.specialization}</option>
                      ))}
                    </select>
                  </div>
                  <div className="form-group">
                    <label className="form-label">Date *</label>
                    <input className="form-input" type="date" required value={form.appointment_date}
                      min={new Date().toISOString().split('T')[0]}
                      onChange={e => setForm({ ...form, appointment_date: e.target.value, appointment_slot: '' })} />
                  </div>

                  {editingId && (
                    <div className="form-group">
                      <label className="form-label">Status</label>
                      <select className="form-select" value={form.status}
                        onChange={e => setForm({ ...form, status: e.target.value })}>
                        <option value="scheduled">Scheduled</option>
                        <option value="confirmed">Confirmed</option>
                        <option value="completed">Completed</option>
                      </select>
                    </div>
                  )}
                </div>

                {/* Available Slots */}
                {form.doctor_id && form.appointment_date && (
                  <div className="form-group" style={{ marginTop: 8 }}>
                    <label className="form-label">Available Slots *</label>
                    {loadingSlots ? (
                      <p style={{ color: 'var(--text-muted)', fontSize: '0.85rem' }}>Loading slots...</p>
                    ) : availableSlots.length === 0 ? (
                      <p style={{ color: 'var(--warning)', fontSize: '0.85rem' }}>
                        No available slots for this date. The doctor may not work on this day.
                      </p>
                    ) : (
                      <div className="slots-grid">
                        {availableSlots.map((slot, i) => {
                          const slotTime = new Date(slot);
                          const label = slotTime.toLocaleTimeString('vi-VN', { hour: '2-digit', minute: '2-digit' });
                          const isSelected = form.appointment_slot === slot;
                          return (
                            <span
                              key={i}
                              className={`slot-chip ${isSelected ? 'selected' : ''}`}
                              onClick={() => setForm({ ...form, appointment_slot: slot })}
                            >
                              {label}
                            </span>
                          );
                        })}
                      </div>
                    )}
                  </div>
                )}

                <div className="form-group" style={{ marginTop: 16 }}>
                  <label className="form-label">Reason</label>
                  <input className="form-input" value={form.reason}
                    onChange={e => setForm({ ...form, reason: e.target.value })}
                    placeholder="Brief reason for visit" />
                </div>
                <div className="form-group">
                  <label className="form-label">Notes</label>
                  <textarea className="form-textarea" value={form.notes}
                    onChange={e => setForm({ ...form, notes: e.target.value })}
                    placeholder="Additional notes..." rows={3} />
                </div>
              </div>
              <div className="modal-footer">
                <button type="button" className="btn btn-secondary" onClick={() => setShowModal(false)}>Cancel</button>
                <button type="submit" className="btn btn-primary" disabled={saving || (!editingId && !form.appointment_slot)}>
                  {saving ? 'Saving...' : editingId ? 'Update' : 'Book'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}

export default Appointments;
