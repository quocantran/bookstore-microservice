import { createContext, useContext, useState, useEffect, useCallback } from 'react';
import { authAPI } from '../api';

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [role, setRole] = useState(null);
  const [loading, setLoading] = useState(true);

  // CartContext callbacks — injected by App so we avoid circular imports
  const [_onLogin, setOnLogin] = useState(null);
  const [_onLogout, setOnLogout] = useState(null);

  /** App.jsx registers these once so AuthContext can trigger cart refresh */
  const registerCartCallbacks = useCallback((onLogin, onLogout) => {
    setOnLogin(() => onLogin);
    setOnLogout(() => onLogout);
  }, []);

  useEffect(() => {
    const token = localStorage.getItem('access_token');
    if (token) {
      authAPI.me()
        .then(res => {
          setUser(res.data.user);
          setRole(res.data.role);
        })
        .catch(() => localStorage.clear())
        .finally(() => setLoading(false));
    } else {
      setLoading(false);
    }
  }, []);

  const login = async (email, password) => {
    const res = await authAPI.login({ email, password });
    if (res.data.access_token) {
      localStorage.setItem('access_token', res.data.access_token);
      localStorage.setItem('refresh_token', res.data.refresh_token);
      setUser(res.data.user);
      setRole(res.data.role);
      _onLogin?.();
      return res.data;
    }
    throw new Error('Login failed');
  };

  const staffLogin = async (email, password) => {
    const res = await authAPI.staffLogin({ email, password });
    if (res.data.access_token) {
      localStorage.setItem('access_token', res.data.access_token);
      localStorage.setItem('refresh_token', res.data.refresh_token);
      setUser(res.data.user);
      setRole(res.data.role);
      return res.data;
    }
    throw new Error('Login failed');
  };

  const logout = () => {
    localStorage.removeItem('access_token');
    localStorage.removeItem('refresh_token');
    localStorage.removeItem('chatbot_session_id');
    setUser(null);
    setRole(null);
    _onLogout?.();
  };

  /**
   * Call after a successful profile update.
   * Accepts { user, access_token } from PUT /profile/ response.
   * Updates in-memory user state + stored access token so the new name
   * appears everywhere immediately — no re-login needed.
   */
  const updateUser = ({ user: newUser, access_token } = {}) => {
    if (newUser)      setUser(newUser);
    if (access_token) localStorage.setItem('access_token', access_token);
  };

  const isAdmin        = role === 'ADMIN';
  const isSeniorStaff  = role === 'SENIOR_STAFF';
  const isStaff        = role === 'STAFF' || role === 'SENIOR_STAFF' || role === 'ADMIN';
  const isCustomer     = role === 'CUSTOMER';
  const isAuthenticated = !!user;

  return (
    <AuthContext.Provider value={{
      user, role, loading,
      login, staffLogin, logout, updateUser,
      isAdmin, isSeniorStaff, isStaff, isCustomer, isAuthenticated,
      registerCartCallbacks,
    }}>
      {children}
    </AuthContext.Provider>
  );
}

export const useAuth = () => useContext(AuthContext);
