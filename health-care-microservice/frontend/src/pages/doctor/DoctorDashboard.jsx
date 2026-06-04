import { useState, useEffect } from 'react';
import { FiCalendar, FiClock, FiCheckCircle, FiAlertCircle } from 'react-icons/fi';
import { toast } from 'react-toastify';
import { useAuth } from '../../context/AuthContext';
import { appointmentApi, patientApi } from '../../services/api';

function DoctorDashboard() {
  const { user } = useAuth();
  const [appointments, setAppointments] = useState([]);
  const [patients, setPatients] = useState({});
  const [loading, setLoading] = useState(true);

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
    } catch { } finally { setLoading(false); }
  }

  async function quickConfirm(id) {
    try { await appointmentApi.confirm(id); toast.success('Confirmed'); load(); }
    catch (e) { toast.error(e.message); }
  }

  const pending = appointments.filter(a => a.status === 'scheduled');
  const confirmed = appointments.filter(a => a.status === 'confirmed');
  const completedCount = appointments.filter(a => a.status === 'completed').length;
  const todayStr = new Date().toISOString().split('T')[0];
  const todayAppts = appointments.filter(a =>
    (a.status === 'confirmed' || a.status === 'scheduled') &&
    a.appointment_time?.startsWith(todayStr)
  );

  function fmt(dt) {
    if (!dt) return '-';
    return new Date(dt).toLocaleString('vi-VN', { day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit' });
  }

  if (loading) return <div className="loading-container"><div className="spinner"></div></div>;

  return (
    <div className="fade-in">
      <div className="page-header">
        <h1>Welcome, Dr. {user.full_name}</h1>
        <p>{user.specialization} - {user.years_experience} years experience</p>
      </div>

      <div className="stats-grid">
        <div className="stat-card">
          <div className="stat-icon" style={{ background: 'rgba(245,158,11,0.15)', color: '#f59e0b' }}><FiAlertCircle /></div>
          <div className="stat-info"><div className="stat-value">{pending.length}</div><div className="stat-label">Pending Confirmation</div></div>
        </div>
        <div className="stat-card">
          <div className="stat-icon appointments"><FiCalendar /></div>
          <div className="stat-info"><div className="stat-value">{confirmed.length}</div><div className="stat-label">Confirmed</div></div>
        </div>
        <div className="stat-card">
          <div className="stat-icon doctors"><FiCheckCircle /></div>
          <div className="stat-info"><div className="stat-value">{completedCount}</div><div className="stat-label">Completed</div></div>
        </div>
        <div className="stat-card">
          <div className="stat-icon pending"><FiClock /></div>
          <div className="stat-info"><div className="stat-value">{todayAppts.length}</div><div className="stat-label">Today</div></div>
        </div>
      </div>

      {/* Pending appointments needing confirmation */}
      {pending.length > 0 && (
        <div className="card" style={{ marginBottom: 24 }}>
          <div className="card-header"><h2 className="card-title" style={{ color: '#f59e0b' }}>Pending Confirmation ({pending.length})</h2></div>
          <div className="table-container" style={{ border: 'none' }}>
            <table>
              <thead><tr><th>Patient</th><th>Phone</th><th>Time</th><th>Reason</th><th>Action</th></tr></thead>
              <tbody>
                {pending.map(a => (
                  <tr key={a.id}>
                    <td style={{ fontWeight: 600 }}>{patients[a.patient_id] ? `${patients[a.patient_id].first_name} ${patients[a.patient_id].last_name}` : '-'}</td>
                    <td>{patients[a.patient_id]?.phone || '-'}</td>
                    <td>{fmt(a.appointment_time)}</td>
                    <td style={{ color: 'var(--text-secondary)' }}>{a.reason || '-'}</td>
                    <td><button className="btn btn-sm btn-success" onClick={() => quickConfirm(a.id)}><FiCheckCircle /> Confirm</button></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      <div className="card">
        <div className="card-header"><h2 className="card-title">Today's Appointments</h2></div>
        {todayAppts.length === 0 ? (
          <div className="empty-state"><div className="empty-icon">📋</div><h3>No appointments today</h3></div>
        ) : (
          <div className="table-container" style={{ border: 'none' }}>
            <table>
              <thead><tr><th>Patient</th><th>Time</th><th>Reason</th><th>Status</th></tr></thead>
              <tbody>
                {todayAppts.map(a => (
                  <tr key={a.id}>
                    <td style={{ fontWeight: 600 }}>{patients[a.patient_id] ? `${patients[a.patient_id].first_name} ${patients[a.patient_id].last_name}` : '-'}</td>
                    <td>{fmt(a.appointment_time)}</td>
                    <td style={{ color: 'var(--text-secondary)' }}>{a.reason || '-'}</td>
                    <td><span className={`badge badge-${a.status}`}>{a.status}</span></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}

export default DoctorDashboard;
