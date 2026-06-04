import { useState } from 'react';
import { toast } from 'react-toastify';
import { useAuth } from '../context/AuthContext';
import { authApi } from '../services/api';

function Login() {
  const { login } = useAuth();
  const [email, setEmail] = useState('');
  const [loading, setLoading] = useState(false);

  async function handleSubmit(e) {
    e.preventDefault();
    if (!email.trim()) return;
    setLoading(true);

    try {
      // Try patient login first
      const patient = await authApi.loginPatient(email.trim());
      login(patient, 'patient');
      toast.success(`Welcome, ${patient.first_name}!`);
      return;
    } catch { /* not a patient */ }

    try {
      // Try doctor login
      const doctor = await authApi.loginDoctor(email.trim());
      login(doctor, 'doctor');
      toast.success(`Welcome, Dr. ${doctor.full_name}!`);
      return;
    } catch { /* not a doctor */ }

    setLoading(false);
    toast.error('Email not found. Please check and try again.');
  }

  return (
    <div className="login-page">
      <div className="login-container">
        <div className="login-card">
          <div className="login-header">
            <div className="login-logo">
              <div className="logo-icon-lg">+</div>
            </div>
            <h1>Healthcare Portal</h1>
            <p>Login with your registered email</p>
          </div>

          <form onSubmit={handleSubmit} className="login-form">
            <div className="form-group">
              <label className="form-label">Email Address</label>
              <input
                className="form-input"
                type="email"
                required
                placeholder="Enter your email"
                value={email}
                onChange={e => setEmail(e.target.value)}
                autoFocus
              />
            </div>
            <button type="submit" className="btn btn-primary login-btn" disabled={loading}>
              {loading ? 'Logging in...' : 'Login'}
            </button>
          </form>

          <div className="login-hints">
            <div className="hints-title">Demo Accounts</div>
            <div className="hints-section">
              <strong>Patients:</strong>
              <div className="hint-items">
                <button className="hint-chip" onClick={() => setEmail('nguyenvanan@email.com')}>nguyenvanan@email.com</button>
                <button className="hint-chip" onClick={() => setEmail('tranthibich@email.com')}>tranthibich@email.com</button>
                <button className="hint-chip" onClick={() => setEmail('lehoangminh@email.com')}>lehoangminh@email.com</button>
              </div>
            </div>
            <div className="hints-section">
              <strong>Doctors:</strong>
              <div className="hint-items">
                <button className="hint-chip" onClick={() => setEmail('nguyenthanhson@hospital.vn')}>nguyenthanhson@hospital.vn</button>
                <button className="hint-chip" onClick={() => setEmail('tranthimai@hospital.vn')}>tranthimai@hospital.vn</button>
                <button className="hint-chip" onClick={() => setEmail('phamminhhoa@hospital.vn')}>phamminhhoa@hospital.vn</button>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

export default Login;
