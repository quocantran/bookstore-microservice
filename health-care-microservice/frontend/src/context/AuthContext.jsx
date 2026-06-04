import { createContext, useContext, useState, useEffect } from 'react';

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);      // patient or doctor object
  const [role, setRole] = useState(null);       // 'patient' | 'doctor'
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const saved = localStorage.getItem('hc_auth');
    if (saved) {
      try {
        const { user: u, role: r } = JSON.parse(saved);
        setUser(u);
        setRole(r);
      } catch { /* ignore */ }
    }
    setLoading(false);
  }, []);

  function login(userData, userRole) {
    setUser(userData);
    setRole(userRole);
    localStorage.setItem('hc_auth', JSON.stringify({ user: userData, role: userRole }));
  }

  function logout() {
    setUser(null);
    setRole(null);
    localStorage.removeItem('hc_auth');
  }

  function updateUser(userData) {
    setUser(userData);
    localStorage.setItem('hc_auth', JSON.stringify({ user: userData, role }));
  }

  return (
    <AuthContext.Provider value={{ user, role, loading, login, logout, updateUser }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  return useContext(AuthContext);
}
