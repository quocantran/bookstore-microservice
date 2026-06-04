import { useState, useEffect } from 'react';
import { FiUsers, FiUserCheck, FiCalendar, FiClock } from 'react-icons/fi';
import { patientApi, doctorApi, appointmentApi } from '../services/api';

function Dashboard() {
  const [stats, setStats] = useState({ patients: 0, doctors: 0, appointments: 0, scheduled: 0 });
  const [recentAppointments, setRecentAppointments] = useState([]);
  const [patients, setPatients] = useState({});
  const [doctors, setDoctors] = useState({});
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    loadDashboard();
  }, []);

  async function loadDashboard() {
    try {
      const [patientList, doctorList, appointmentList] = await Promise.all([
        patientApi.getAll(),
        doctorApi.getAll(),
        appointmentApi.getAll(),
      ]);

      const patientMap = {};
      patientList.forEach(p => { patientMap[p.id] = p; });
      const doctorMap = {};
      doctorList.forEach(d => { doctorMap[d.id] = d; });

      setPatients(patientMap);
      setDoctors(doctorMap);

      const scheduledCount = appointmentList.filter(a => a.status === 'scheduled' || a.status === 'confirmed').length;

      setStats({
        patients: patientList.length,
        doctors: doctorList.length,
        appointments: appointmentList.length,
        scheduled: scheduledCount,
      });

      const sorted = [...appointmentList].sort((a, b) => new Date(b.created_at) - new Date(a.created_at));
      setRecentAppointments(sorted.slice(0, 8));
    } catch (err) {
      console.error('Dashboard load error:', err);
    } finally {
      setLoading(false);
    }
  }

  function formatDateTime(dt) {
    if (!dt) return '—';
    return new Date(dt).toLocaleString('vi-VN', {
      day: '2-digit', month: '2-digit', year: 'numeric',
      hour: '2-digit', minute: '2-digit',
    });
  }

  if (loading) {
    return (
      <div className="loading-container">
        <div className="spinner"></div>
        <div className="loading-text">Loading dashboard...</div>
      </div>
    );
  }

  return (
    <div className="fade-in">
      <div className="page-header">
        <h1>Dashboard</h1>
        <p>Welcome to Healthcare Management System</p>
      </div>

      <div className="stats-grid">
        <div className="stat-card">
          <div className="stat-icon patients"><FiUsers /></div>
          <div className="stat-info">
            <div className="stat-value">{stats.patients}</div>
            <div className="stat-label">Total Patients</div>
          </div>
        </div>
        <div className="stat-card">
          <div className="stat-icon doctors"><FiUserCheck /></div>
          <div className="stat-info">
            <div className="stat-value">{stats.doctors}</div>
            <div className="stat-label">Active Doctors</div>
          </div>
        </div>
        <div className="stat-card">
          <div className="stat-icon appointments"><FiCalendar /></div>
          <div className="stat-info">
            <div className="stat-value">{stats.appointments}</div>
            <div className="stat-label">Total Appointments</div>
          </div>
        </div>
        <div className="stat-card">
          <div className="stat-icon pending"><FiClock /></div>
          <div className="stat-info">
            <div className="stat-value">{stats.scheduled}</div>
            <div className="stat-label">Upcoming</div>
          </div>
        </div>
      </div>

      <div className="card">
        <div className="card-header">
          <h2 className="card-title">Recent Appointments</h2>
        </div>
        {recentAppointments.length === 0 ? (
          <div className="empty-state">
            <div className="empty-icon">📋</div>
            <h3>No appointments yet</h3>
            <p>Appointments will appear here once created.</p>
          </div>
        ) : (
          <div className="table-container" style={{ border: 'none' }}>
            <table>
              <thead>
                <tr>
                  <th>Patient</th>
                  <th>Doctor</th>
                  <th>Appointment Time</th>
                  <th>Reason</th>
                  <th>Status</th>
                </tr>
              </thead>
              <tbody>
                {recentAppointments.map(appt => (
                  <tr key={appt.id}>
                    <td>
                      {patients[appt.patient_id]
                        ? `${patients[appt.patient_id].first_name} ${patients[appt.patient_id].last_name}`
                        : `Patient #${appt.patient_id}`}
                    </td>
                    <td>
                      {doctors[appt.doctor_id]?.full_name || `Doctor #${appt.doctor_id}`}
                    </td>
                    <td>{formatDateTime(appt.appointment_time)}</td>
                    <td>{appt.reason || '—'}</td>
                    <td><span className={`badge badge-${appt.status}`}>{appt.status}</span></td>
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

export default Dashboard;
