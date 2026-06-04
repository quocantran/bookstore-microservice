import { useState, useEffect } from 'react';
import { FiCalendar, FiClock, FiCheckCircle, FiXCircle } from 'react-icons/fi';
import { useAuth } from '../../context/AuthContext';
import { appointmentApi, doctorApi } from '../../services/api';

function PatientDashboard() {
  const { user } = useAuth();
  const [appointments, setAppointments] = useState([]);
  const [doctors, setDoctors] = useState({});
  const [loading, setLoading] = useState(true);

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
    } catch { } finally { setLoading(false); }
  }

  const upcoming = appointments.filter(a => a.status === 'scheduled' || a.status === 'confirmed');
  const completed = appointments.filter(a => a.status === 'completed').length;
  const cancelled = appointments.filter(a => a.status === 'cancelled').length;

  function fmt(dt) {
    if (!dt) return '-';
    return new Date(dt).toLocaleString('vi-VN', { day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit' });
  }

  if (loading) return <div className="loading-container"><div className="spinner"></div><div className="loading-text">Loading...</div></div>;

  return (
    <div className="fade-in">
      <div className="page-header">
        <h1>Welcome, {user.first_name} {user.last_name}</h1>
        <p>Your health dashboard overview</p>
      </div>

      <div className="stats-grid">
        <div className="stat-card">
          <div className="stat-icon appointments"><FiCalendar /></div>
          <div className="stat-info">
            <div className="stat-value">{upcoming.length}</div>
            <div className="stat-label">Upcoming Appointments</div>
          </div>
        </div>
        <div className="stat-card">
          <div className="stat-icon pending"><FiClock /></div>
          <div className="stat-info">
            <div className="stat-value">{appointments.filter(a => a.status === 'scheduled').length}</div>
            <div className="stat-label">Pending Confirmation</div>
          </div>
        </div>
        <div className="stat-card">
          <div className="stat-icon doctors"><FiCheckCircle /></div>
          <div className="stat-info">
            <div className="stat-value">{completed}</div>
            <div className="stat-label">Completed</div>
          </div>
        </div>
        <div className="stat-card">
          <div className="stat-icon" style={{ background: 'var(--danger-bg)', color: 'var(--danger)' }}><FiXCircle /></div>
          <div className="stat-info">
            <div className="stat-value">{cancelled}</div>
            <div className="stat-label">Cancelled</div>
          </div>
        </div>
      </div>

      <div className="card">
        <div className="card-header"><h2 className="card-title">Upcoming Appointments</h2></div>
        {upcoming.length === 0 ? (
          <div className="empty-state"><div className="empty-icon">📋</div><h3>No upcoming appointments</h3><p>Go to "Browse Doctors" to book an appointment.</p></div>
        ) : (
          <div className="table-container" style={{ border: 'none' }}>
            <table>
              <thead><tr><th>Doctor</th><th>Specialization</th><th>Time</th><th>Reason</th><th>Status</th></tr></thead>
              <tbody>
                {upcoming.map(a => (
                  <tr key={a.id}>
                    <td style={{ fontWeight: 600 }}>{doctors[a.doctor_id]?.full_name || '-'}</td>
                    <td style={{ color: 'var(--text-secondary)' }}>{doctors[a.doctor_id]?.specialization || '-'}</td>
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

export default PatientDashboard;
