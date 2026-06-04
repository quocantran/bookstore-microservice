import { Routes, Route, Navigate, NavLink, useNavigate } from 'react-router-dom';
import { ToastContainer } from 'react-toastify';
import 'react-toastify/dist/ReactToastify.css';
import { FiUsers, FiCalendar, FiHome, FiLogOut, FiUser, FiClock } from 'react-icons/fi';
import { useAuth } from './context/AuthContext';

import Login from './pages/Login';
// Patient pages
import PatientDashboard from './pages/patient/PatientDashboard';
import BrowseDoctors from './pages/patient/BrowseDoctors';
import MyAppointments from './pages/patient/MyAppointments';
import PatientProfile from './pages/patient/PatientProfile';
// Doctor pages
import DoctorDashboard from './pages/doctor/DoctorDashboard';
import DoctorAppointments from './pages/doctor/DoctorAppointments';
import DoctorSchedule from './pages/doctor/DoctorSchedule';
import DoctorProfile from './pages/doctor/DoctorProfile';

function App() {
  const { user, role, loading, logout } = useAuth();
  const navigate = useNavigate();

  if (loading) {
    return <div className="loading-container"><div className="spinner"></div></div>;
  }

  // Not logged in → show login page
  if (!user || !role) {
    return (
      <>
        <Routes>
          <Route path="*" element={<Login />} />
        </Routes>
        <ToastContainer position="top-right" autoClose={3000} theme="dark" />
      </>
    );
  }

  function handleLogout() {
    logout();
    navigate('/');
  }

  const isPatient = role === 'patient';

  return (
    <div className="app-container">
      <aside className="sidebar">
        <div className="sidebar-header">
          <div className="sidebar-logo">
            <div className="logo-icon">{isPatient ? '🧑‍⚕' : '⚕'}</div>
            <div>
              <div className="logo-text">HealthCare</div>
              <div className="logo-subtitle">{isPatient ? 'Patient Portal' : 'Doctor Portal'}</div>
            </div>
          </div>
        </div>
        <nav className="sidebar-nav">
          {isPatient ? (
            <>
              <NavLink to="/patient/dashboard" className={({ isActive }) => `nav-link ${isActive ? 'active' : ''}`}>
                <span className="nav-icon"><FiHome /></span> Dashboard
              </NavLink>
              <NavLink to="/patient/doctors" className={({ isActive }) => `nav-link ${isActive ? 'active' : ''}`}>
                <span className="nav-icon"><FiUsers /></span> Browse Doctors
              </NavLink>
              <NavLink to="/patient/appointments" className={({ isActive }) => `nav-link ${isActive ? 'active' : ''}`}>
                <span className="nav-icon"><FiCalendar /></span> My Appointments
              </NavLink>
              <NavLink to="/patient/profile" className={({ isActive }) => `nav-link ${isActive ? 'active' : ''}`}>
                <span className="nav-icon"><FiUser /></span> My Profile
              </NavLink>
            </>
          ) : (
            <>
              <NavLink to="/doctor/dashboard" className={({ isActive }) => `nav-link ${isActive ? 'active' : ''}`}>
                <span className="nav-icon"><FiHome /></span> Dashboard
              </NavLink>
              <NavLink to="/doctor/appointments" className={({ isActive }) => `nav-link ${isActive ? 'active' : ''}`}>
                <span className="nav-icon"><FiCalendar /></span> Appointments
              </NavLink>
              <NavLink to="/doctor/schedule" className={({ isActive }) => `nav-link ${isActive ? 'active' : ''}`}>
                <span className="nav-icon"><FiClock /></span> My Schedule
              </NavLink>
              <NavLink to="/doctor/profile" className={({ isActive }) => `nav-link ${isActive ? 'active' : ''}`}>
                <span className="nav-icon"><FiUser /></span> My Profile
              </NavLink>
            </>
          )}
        </nav>
        <div className="sidebar-footer">
          <div className="sidebar-user">
            <div className="user-avatar">{isPatient ? user.first_name?.[0] : user.full_name?.[0]}</div>
            <div className="user-info">
              <div className="user-name">{isPatient ? `${user.first_name} ${user.last_name}` : user.full_name}</div>
              <div className="user-role">{isPatient ? 'Patient' : user.specialization}</div>
            </div>
          </div>
          <button className="nav-link" onClick={handleLogout} style={{ color: 'var(--danger)', marginTop: 4 }}>
            <span className="nav-icon"><FiLogOut /></span> Logout
          </button>
        </div>
      </aside>

      <main className="main-content">
        <Routes>
          {isPatient ? (
            <>
              <Route path="/patient/dashboard" element={<PatientDashboard />} />
              <Route path="/patient/doctors" element={<BrowseDoctors />} />
              <Route path="/patient/appointments" element={<MyAppointments />} />
              <Route path="/patient/profile" element={<PatientProfile />} />
              <Route path="*" element={<Navigate to="/patient/dashboard" replace />} />
            </>
          ) : (
            <>
              <Route path="/doctor/dashboard" element={<DoctorDashboard />} />
              <Route path="/doctor/appointments" element={<DoctorAppointments />} />
              <Route path="/doctor/schedule" element={<DoctorSchedule />} />
              <Route path="/doctor/profile" element={<DoctorProfile />} />
              <Route path="*" element={<Navigate to="/doctor/dashboard" replace />} />
            </>
          )}
        </Routes>
      </main>

      <ToastContainer position="top-right" autoClose={3000} hideProgressBar={false} newestOnTop closeOnClick pauseOnFocusLoss={false} draggable theme="dark" />
    </div>
  );
}

export default App;
