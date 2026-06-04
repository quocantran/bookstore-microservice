import { useState, useEffect } from 'react';
import { FiXCircle, FiEye, FiX } from 'react-icons/fi';
import { toast } from 'react-toastify';
import { useAuth } from '../../context/AuthContext';
import { appointmentApi, doctorApi } from '../../services/api';

function MyAppointments() {
  const { user } = useAuth();
  const [appointments, setAppointments] = useState([]);
  const [doctors, setDoctors] = useState({});
  const [loading, setLoading] = useState(true);
  const [filter, setFilter] = useState('');
  const [showDetail, setShowDetail] = useState(null);

  useEffect(() => { load(); }, []);

  async function load() {
    try {
      const [appts, docs] = await Promise.all([
        appointmentApi.getAll({ patient_id: user.id }),
        doctorApi.getAll(),
      ]);
      const dm = {};
      docs.forEach(d => { dm[d.id] = d; });
      setDoctors(dm);
      setAppointments(appts);
    } catch { toast.error('Failed to load'); }
    finally { setLoading(false); }
  }

  async function handleCancel(id) {
    if (!confirm('Cancel this appointment?')) return;
    try { await appointmentApi.cancel(id); toast.success('Cancelled'); load(); }
    catch (e) { toast.error(e.message); }
  }

  function fmt(dt) {
    if (!dt) return '-';
    return new Date(dt).toLocaleString('vi-VN', { day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit' });
  }

  const filtered = filter ? appointments.filter(a => a.status === filter) : appointments;

  if (loading) return <div className="loading-container"><div className="spinner"></div></div>;

  return (
    <div className="fade-in">
      <div className="page-header">
        <h1>My Appointments</h1>
        <p>View and manage your appointments</p>
      </div>

      <div className="filter-row" style={{ marginBottom: 20 }}>
        <select className="form-select" style={{ width: 180 }} value={filter} onChange={e => setFilter(e.target.value)}>
          <option value="">All</option>
          <option value="scheduled">Scheduled</option>
          <option value="confirmed">Confirmed</option>
          <option value="completed">Completed</option>
          <option value="cancelled">Cancelled</option>
        </select>
      </div>

      {filtered.length === 0 ? (
        <div className="empty-state"><div className="empty-icon">📅</div><h3>No appointments</h3><p>Browse doctors to book your first appointment.</p></div>
      ) : (
        <div className="table-container">
          <table>
            <thead><tr><th>#</th><th>Doctor</th><th>Specialization</th><th>Time</th><th>Reason</th><th>Status</th><th>Actions</th></tr></thead>
            <tbody>
              {filtered.map(a => (
                <tr key={a.id}>
                  <td style={{ color: 'var(--text-muted)' }}>{a.id}</td>
                  <td style={{ fontWeight: 600 }}>{doctors[a.doctor_id]?.full_name || '-'}</td>
                  <td style={{ color: 'var(--text-secondary)' }}>{doctors[a.doctor_id]?.specialization || '-'}</td>
                  <td>{fmt(a.appointment_time)}</td>
                  <td style={{ color: 'var(--text-secondary)' }}>{a.reason || '-'}</td>
                  <td><span className={`badge badge-${a.status}`}>{a.status}</span></td>
                  <td>
                    <div className="action-buttons">
                      <button className="btn btn-sm btn-secondary btn-icon" title="View" onClick={() => setShowDetail(a)}><FiEye /></button>
                      {(a.status === 'scheduled' || a.status === 'confirmed') && (
                        <button className="btn btn-sm btn-danger btn-icon" title="Cancel" onClick={() => handleCancel(a.id)}><FiXCircle /></button>
                      )}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {showDetail && (
        <div className="modal-overlay" onClick={() => setShowDetail(null)}>
          <div className="modal" onClick={e => e.stopPropagation()} style={{ maxWidth: 550 }}>
            <div className="modal-header">
              <h2>Appointment Details</h2>
              <button className="modal-close" onClick={() => setShowDetail(null)}><FiX /></button>
            </div>
            <div className="modal-body">
              <div className="detail-grid">
                <div className="detail-item"><div className="detail-label">Doctor</div><div className="detail-value">{doctors[showDetail.doctor_id]?.full_name || '-'}</div></div>
                <div className="detail-item"><div className="detail-label">Specialization</div><div className="detail-value">{doctors[showDetail.doctor_id]?.specialization || '-'}</div></div>
                <div className="detail-item"><div className="detail-label">Time</div><div className="detail-value">{fmt(showDetail.appointment_time)}</div></div>
                <div className="detail-item"><div className="detail-label">Status</div><div className="detail-value"><span className={`badge badge-${showDetail.status}`}>{showDetail.status}</span></div></div>
                <div className="detail-item" style={{ gridColumn: '1/-1' }}><div className="detail-label">Reason</div><div className="detail-value">{showDetail.reason || '-'}</div></div>
                <div className="detail-item" style={{ gridColumn: '1/-1' }}><div className="detail-label">Notes</div><div className="detail-value">{showDetail.notes || '-'}</div></div>
                <div className="detail-item"><div className="detail-label">Created</div><div className="detail-value">{fmt(showDetail.created_at)}</div></div>
                {showDetail.cancelled_at && <div className="detail-item"><div className="detail-label">Cancelled</div><div className="detail-value">{fmt(showDetail.cancelled_at)}</div></div>}
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export default MyAppointments;
