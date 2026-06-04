import { useState } from 'react';
import { useNavigate, Link } from 'react-router-dom';
import { useAuth } from '../contexts/AuthContext';
import toast from 'react-hot-toast';

export default function Login() {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [isStaffLogin, setIsStaffLogin] = useState(false);
  const [loading, setLoading] = useState(false);
  const { login, staffLogin } = useAuth();
  const navigate = useNavigate();

  const handleSubmit = async (e) => {
    e.preventDefault();
    setLoading(true);
    try {
      if (isStaffLogin) {
        await staffLogin(email, password);
        toast.success('Đăng nhập thành công!');
        navigate('/admin');
      } else {
        await login(email, password);
        toast.success('Đăng nhập thành công!');
        navigate('/');
      }
    } catch {
      toast.error('Email hoặc mật khẩu không đúng');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="auth-page">
      <div className="auth-card animate-in">
        <h1 className="auth-title">Đăng nhập</h1>
        <p className="auth-subtitle">
          {isStaffLogin ? 'Đăng nhập quản lý (Staff/Admin)' : 'Đăng nhập tài khoản khách hàng'}
        </p>

        <div style={{ display: 'flex', gap: '8px', marginBottom: '24px' }}>
          <button
            className={`btn ${!isStaffLogin ? 'btn-primary' : 'btn-secondary'}`}
            style={{ flex: 1 }}
            onClick={() => setIsStaffLogin(false)}
          >Khách hàng</button>
          <button
            className={`btn ${isStaffLogin ? 'btn-primary' : 'btn-secondary'}`}
            style={{ flex: 1 }}
            onClick={() => setIsStaffLogin(true)}
          >Staff / Admin</button>
        </div>

        <form onSubmit={handleSubmit}>
          <div className="form-group">
            <label className="form-label">Email</label>
            <input type="email" className="form-input" placeholder="email@example.com"
              value={email} onChange={e => setEmail(e.target.value)} required />
          </div>
          <div className="form-group">
            <label className="form-label">Mật khẩu</label>
            <input type="password" className="form-input" placeholder="••••••••"
              value={password} onChange={e => setPassword(e.target.value)} required />
          </div>
          <button type="submit" className="btn btn-primary btn-lg" style={{ width: '100%' }} disabled={loading}>
            {loading ? 'Đang đăng nhập...' : 'Đăng nhập'}
          </button>
        </form>

        {!isStaffLogin && (
          <p style={{ textAlign: 'center', marginTop: '20px', color: 'var(--text-muted)' }}>
            Chưa có tài khoản? <Link to="/register">Đăng ký ngay</Link>
          </p>
        )}
      </div>
    </div>
  );
}
