import { useState, useEffect } from 'react';
import { FiCheck, FiCheckCircle, FiXCircle, FiEye, FiX, FiSearch } from 'react-icons/fi';
import { toast } from 'react-toastify';
import { useAuth } from '../../context/AuthContext';
import { appointmentApi, patientApi } from '../../services/api';

function DoctorAppointments() {
  const { user } = useAuth();
  const [appointments, setAppointments] = useState([]);
  const [patients, setPatients] = useState({});
  const [loading, setLoading] = useState(true);
  const [filter, setFilter] = useState('');
  const [search, setSearch] = useState('');
  const [showDetail, setShowDetail] = useState(null);

  useEffect(() => { load(); }, []);

  async function load() {
    try {
      const [appts, pats] = await Promise.all([
        appointmentApi.getAll({ doctor_id: user.id }),
        patientApi.getAll(),
      ]);
      const pm = {};
      pats.forEach(p => { pm[p.id] = p; });
      setPatients(pm);
      setAppointments(appts);
    } catch { toast.error('Failed to load'); }
    finally { setLoading(false); }
  }

  async function handleConfirm(id) {
    try { await appointmentApi.confirm(id); toast.success('Appointment confirmed'); load(); }
    catch (e) { toast.error(e.message); }
  }

  async function handleComplete(id) {
    try { await appointmentApi.complete(id); toast.success('Appointment completed'); load(); }
    catch (e) { toast.error(e.message); }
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

  const filtered = appointments.filter(a => {
    const p = patients[a.patient_id];
    const matchStatus = !filter || a.status === filter;
    const t = search.toLowerCase();
    const matchSearch = !t ||
      (p && `${p.first_name} ${p.last_name}`.toLowerCase().includes(t)) ||
      (a.reason && a.reason.toLowerCase().includes(t));
    return matchStatus && matchSearch;
  });

  if (loading) return <div className="loading-container"><div className="spinner"></div></div>;

  return (
    <div className="fade-in">
      <div className="page-header"><h1>My Appointments</h1><p>Manage patient appointments</p></div>

      <div className="filter-row" style={{ marginBottom: 20 }}>
        <div className="search-bar" style={{ flex: 1, maxWidth: 350 }}>
          <FiSearch className="search-icon" />
          <input placeholder="Search patient, reason..." value={search} onChange={e => setSearch(e.target.value)} />
        </div>
        <select className="form-select" style={{ width: 180 }} value={filter} onChange={e => setFilter(e.target.value)}>
          <option value="">All Statuses</option>
          <option value="scheduled">Scheduled</option>
          <option value="confirmed">Confirmed</option>
          <option value="completed">Completed</option>
          <option value="cancelled">Cancelled</option>
        </select>
      </div>

      {filtered.length === 0 ? (
        <div className="empty-state"><div className="empty-icon">📋</div><h3>No appointments found</h3></div>
      ) : (
        <div className="table-container">
          <table>
            <thead><tr><th>#</th><th>Patient</th><th>Phone</th><th>Time</th><th>Reason</th><th>Status</th><th>Actions</th></tr></thead>
            <tbody>
              {filtered.map(a => {
                const p = patients[a.patient_id];
                return (
                  <tr key={a.id}>
                    <td style={{ color: 'var(--text-muted)' }}>{a.id}</td>
                    <td style={{ fontWeight: 600 }}>{p ? `${p.first_name} ${p.last_name}` : '-'}</td>
                    <td style={{ color: 'var(--text-secondary)' }}>{p?.phone || '-'}</td>
                    <td>{fmt(a.appointment_time)}</td>
                    <td style={{ color: 'var(--text-secondary)', maxWidth: 160, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{a.reason || '-'}</td>
                    <td><span className={`badge badge-${a.status}`}>{a.status}</span></td>
                    <td>
                      <div className="action-buttons">
                        <button className="btn btn-sm btn-secondary btn-icon" title="Details" onClick={() => setShowDetail(a)}><FiEye /></button>
                        {a.status === 'scheduled' && (
                          <button className="btn btn-sm btn-success btn-icon" title="Confirm" onClick={() => handleConfirm(a.id)}><FiCheck /></button>
                        )}
                        {a.status === 'confirmed' && (
                          <button className="btn btn-sm btn-success btn-icon" title="Complete" onClick={() => handleComplete(a.id)}><FiCheckCircle /></button>
                        )}
                        {(a.status === 'scheduled' || a.status === 'confirmed') && (
                          <button className="btn btn-sm btn-danger btn-icon" title="Cancel" onClick={() => handleCancel(a.id)}><FiXCircle /></button>
                        )}
                      </div>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}

      {showDetail && (
        <div className="modal-overlay" onClick={() => setShowDetail(null)}>
          <div className="modal" onClick={e => e.stopPropagation()} style={{ maxWidth: 600 }}>
            <div className="modal-header"><h2>Appointment Details</h2><button className="modal-close" onClick={() => setShowDetail(null)}><FiX /></button></div>
            <div className="modal-body">
              <div className="detail-grid">
                <div className="detail-item"><div className="detail-label">Patient</div><div className="detail-value">{patients[showDetail.patient_id] ? `${patients[showDetail.patient_id].first_name} ${patients[showDetail.patient_id].last_name}` : '-'}</div></div>
                <div className="detail-item"><div className="detail-label">Patient Phone</div><div className="detail-value">{patients[showDetail.patient_id]?.phone || '-'}</div></div>
                <div className="detail-item"><div className="detail-label">Patient Email</div><div className="detail-value">{patients[showDetail.patient_id]?.email || '-'}</div></div>
                <div className="detail-item"><div className="detail-label">Gender</div><div className="detail-value">{patients[showDetail.patient_id]?.gender || '-'}</div></div>
                <div className="detail-item"><div className="detail-label">Time</div><div className="detail-value">{fmt(showDetail.appointment_time)}</div></div>
                <div className="detail-item"><div className="detail-label">Status</div><div className="detail-value"><span className={`badge badge-${showDetail.status}`}>{showDetail.status}</span></div></div>
                <div className="detail-item" style={{ gridColumn: '1/-1' }}><div className="detail-label">Reason</div><div className="detail-value">{showDetail.reason || '-'}</div></div>
                <div className="detail-item" style={{ gridColumn: '1/-1' }}><div className="detail-label">Notes</div><div className="detail-value">{showDetail.notes || '-'}</div></div>
              </div>
              {(showDetail.status === 'scheduled' || showDetail.status === 'confirmed') && (
                <div style={{ marginTop: 20, display: 'flex', gap: 10, justifyContent: 'flex-end' }}>
                  {showDetail.status === 'scheduled' && <button className="btn btn-success" onClick={() => { handleConfirm(showDetail.id); setShowDetail(null); }}><FiCheck /> Confirm</button>}
                  {showDetail.status === 'confirmed' && <button className="btn btn-success" onClick={() => { handleComplete(showDetail.id); setShowDetail(null); }}><FiCheckCircle /> Complete</button>}
                  <button className="btn btn-danger" onClick={() => { handleCancel(showDetail.id); setShowDetail(null); }}><FiXCircle /> Cancel</button>
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export default DoctorAppointments;
