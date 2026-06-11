import { useState, useEffect } from 'react';
import { Link, useNavigate, Outlet, useLocation } from 'react-router-dom';
import { useAuth } from '../../contexts/AuthContext';
import { productAPI, orderAPI, categoryAPI, adminAPI } from '../../api';
import toast from 'react-hot-toast';
import { FiPackage, FiShoppingBag, FiGrid, FiUsers, FiPlus, FiEdit, FiTrash2, FiEye, FiTag, FiBarChart2, FiSettings, FiDollarSign, FiTrendingUp, FiCalendar, FiFileText, FiBriefcase } from 'react-icons/fi';
import {
  AreaChart, Area, BarChart, Bar, XAxis, YAxis, CartesianGrid,
  Tooltip, ResponsiveContainer, Cell,
} from 'recharts';

/* ── Shared Empty State ──────────────────────────── */
function EmptyState({ icon, title, subtitle }) {
  return (
    <div style={{
      display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center',
      padding: '48px 24px', textAlign: 'center', minHeight: '200px',
    }}>
      <div style={{
        width: '64px', height: '64px', borderRadius: '50%',
        background: 'rgba(255,255,255,0.04)', display: 'flex', alignItems: 'center', justifyContent: 'center',
        marginBottom: '16px', border: '1px solid rgba(255,255,255,0.06)',
      }}>
        <span style={{ fontSize: '1.6rem', opacity: 0.5 }}>{icon || '📊'}</span>
      </div>
      <div style={{ fontWeight: 600, fontSize: '0.95rem', color: 'var(--text-primary)', marginBottom: '6px' }}>
        {title || 'Không có dữ liệu'}
      </div>
      <div style={{ fontSize: '0.82rem', color: 'var(--text-muted)', maxWidth: '300px', lineHeight: 1.5 }}>
        {subtitle || 'Chưa có dữ liệu trong khoảng thời gian này'}
      </div>
    </div>
  );
}

export default function AdminDashboard() {
  const { isStaff, isAdmin, role } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();

  useEffect(() => {
    if (!isStaff && !isAdmin) navigate('/login');
  }, [isStaff, isAdmin]);

  const isActive = (path) => location.pathname === path;

  const navItems = [
    { section: 'Tổng quan' },
    { path: '/admin', label: 'Dashboard', icon: <FiBarChart2 size={18} /> },
    { section: 'Quản lý' },
    { path: '/admin/products', label: 'Sản phẩm', icon: <FiShoppingBag size={18} /> },
    { path: '/admin/orders', label: 'Đơn hàng', icon: <FiPackage size={18} /> },
    { path: '/admin/invoices', label: 'Hóa đơn', icon: <FiFileText size={18} /> },
    { path: '/admin/customers', label: 'Khách hàng', icon: <FiUsers size={18} /> },
    { path: '/admin/staff', label: 'Nhân viên', icon: <FiBriefcase size={18} /> },
    ...(isAdmin ? [
      { path: '/admin/categories', label: 'Danh mục', icon: <FiTag size={18} /> },
    ] : []),
  ];

  return (
    <div className="admin-layout">
      {/* Sidebar */}
      <aside className="admin-sidebar">
        <div className="admin-sidebar-brand">
          <h2>Admin Panel</h2>
          <span>{role === 'ADMIN' ? 'Quản trị viên' : role === 'SENIOR_STAFF' ? 'NV Cấp cao' : 'Nhân viên'}</span>
        </div>
        <nav>
          {navItems.map((item, i) =>
            item.section ? (
              <div key={i} className="admin-sidebar-section">{item.section}</div>
            ) : (
              <ul key={item.path} className="admin-nav">
                <li className="admin-nav-item">
                  <Link to={item.path} className={isActive(item.path) ? 'active' : ''}>
                    {item.icon} {item.label}
                  </Link>
                </li>
              </ul>
            )
          )}
        </nav>
      </aside>

      {/* Main content */}
      <div className="admin-content">
        <Outlet />
      </div>
    </div>
  );
}


export function AdminOverview() {
  const [stats, setStats] = useState({ products: 0, orders: 0, categories: 0, customers: 0 });
  const [orders, setOrders] = useState([]);
  const [filter, setFilter] = useState('week');
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    Promise.all([
      productAPI.list().catch(() => ({ data: { products: [] } })),
      orderAPI.list().catch(() => ({ data: { orders: [] } })),
      categoryAPI.list().catch(() => ({ data: { categories: [] } })),
      adminAPI.customers().catch(() => ({ data: { customers: [] } })),
    ]).then(([p, o, c, u]) => {
      const allOrders = o.data.orders || [];
      setOrders(allOrders);
      setStats({
        products: (p.data.products || []).length,
        orders: allOrders.length,
        categories: (c.data.categories || []).length,
        customers: (u.data.customers || []).length,
      });
    }).finally(() => setLoading(false));
  }, []);

  /* ── date range helper ─────────────── */
  const getDateRange = (f) => {
    const now = new Date();
    const start = new Date(now);
    if (f === 'day') {
      start.setHours(0, 0, 0, 0);
    } else if (f === 'week') {
      start.setDate(now.getDate() - 6);
      start.setHours(0, 0, 0, 0);
    } else {
      start.setDate(now.getDate() - 29);
      start.setHours(0, 0, 0, 0);
    }
    return start;
  };

  const rangeStart = getDateRange(filter);
  const filteredOrders = orders.filter(o => {
    const d = new Date(o.created_at || o.updated_at);
    return d >= rangeStart;
  });

  /* ── derived data ──────────────────── */
  const paidOrders = filteredOrders.filter(o => o.status === 'PAID');
  const totalRevenue = paidOrders.reduce((s, o) => s + Number(o.total_amount || 0), 0);
  const pendingOrders = filteredOrders.filter(o => !['PAID','CANCELLED'].includes(o.status));
  const pendingRevenue = pendingOrders.reduce((s, o) => s + Number(o.total_amount || 0), 0);

  /* ── chart data ────────────────────── */
  const chartData = (() => {
    const map = {};
    const paid = filteredOrders.filter(o => o.status === 'PAID');
    paid.forEach(o => {
      const d = new Date(o.created_at || o.updated_at);
      let key;
      if (filter === 'day') key = `${d.getHours()}:00`;
      else if (filter === 'week') key = d.toLocaleDateString('vi-VN', { day: '2-digit', month: '2-digit' });
      else key = d.toLocaleDateString('vi-VN', { day: '2-digit', month: '2-digit' });
      if (!map[key]) map[key] = { period: key, revenue: 0, orders: 0 };
      map[key].revenue += Number(o.total_amount || 0);
      map[key].orders++;
    });
    // Sort chronologically
    const entries = Object.values(map);
    if (filter === 'day') {
      entries.sort((a, b) => parseInt(a.period) - parseInt(b.period));
    }
    return entries;
  })();

  /* ── status distribution ───────────── */
  const statusDist = (() => {
    const labels = { PENDING: 'Chờ xử lý', APPROVED: 'Đã duyệt', SHIPPING: 'Đang giao', DELIVERED: 'Đã giao', PAID: 'Đã TT', CANCELLED: 'Đã hủy' };
    const colors = { PENDING: '#f59e0b', APPROVED: '#3b82f6', SHIPPING: '#8b5cf6', DELIVERED: '#06b6d4', PAID: '#00e58f', CANCELLED: '#ff5252' };
    const map = {};
    filteredOrders.forEach(o => { map[o.status] = (map[o.status] || 0) + 1; });
    return Object.entries(map).map(([k, v]) => ({ name: labels[k] || k, value: v, color: colors[k] || '#888' }));
  })();

  const fmt = v => Number(v || 0).toLocaleString('vi-VN') + '₫';

  const ChartTooltip = ({ active, payload, label }) => {
    if (!active || !payload?.length) return null;
    return (
      <div style={{ background: 'rgba(18,18,35,0.95)', border: '1px solid rgba(255,255,255,0.1)', borderRadius: 10, padding: '12px 16px', fontSize: '0.82rem' }}>
        <div style={{ fontWeight: 700, marginBottom: 6 }}>{label}</div>
        {payload.map((p, i) => <div key={i} style={{ color: p.color }}>{p.name}: {p.dataKey === 'revenue' ? fmt(p.value) : p.value}</div>)}
      </div>
    );
  };

  const FILTER_OPTIONS = [{ value: 'day', label: 'Hôm nay' }, { value: 'week', label: '7 ngày' }, { value: 'month', label: '30 ngày' }];

  if (loading) return <div className="loading-spinner"><div className="spinner"></div></div>;

  return (
    <div>
      <div className="admin-content-header">
        <div>
          <h1>Dashboard</h1>
          <p>Tổng quan hệ thống quản lý</p>
        </div>
        <div style={{ display: 'flex', gap: '6px', alignItems: 'center' }}>
          <FiCalendar size={16} color="var(--text-muted)" />
          {FILTER_OPTIONS.map(f => (
            <button key={f.value} className={`btn btn-sm ${filter === f.value ? 'btn-primary' : 'btn-secondary'}`}
              onClick={() => setFilter(f.value)}>{f.label}</button>
          ))}
        </div>
      </div>

      {/* Stats */}
      <div className="dashboard-stats">
        <div className="stat-card">
          <div className="stat-card-icon green"><FiDollarSign /></div>
          <div>
            <div className="stat-card-value" style={{ fontSize: '1.2rem' }}>{fmt(totalRevenue)}</div>
            <div className="stat-card-label">Doanh thu</div>
          </div>
        </div>
        <div className="stat-card">
          <div className="stat-card-icon orange"><FiPackage /></div>
          <div>
            <div className="stat-card-value">{stats.orders}</div>
            <div className="stat-card-label">Đơn hàng</div>
          </div>
        </div>
        <div className="stat-card">
          <div className="stat-card-icon purple"><FiShoppingBag /></div>
          <div>
            <div className="stat-card-value">{stats.products}</div>
            <div className="stat-card-label">Sản phẩm</div>
          </div>
        </div>
        <div className="stat-card">
          <div className="stat-card-icon pink"><FiUsers /></div>
          <div>
            <div className="stat-card-value">{stats.customers}</div>
            <div className="stat-card-label">Khách hàng</div>
          </div>
        </div>
      </div>

      {/* Charts Row */}
      <div style={{ display: 'grid', gridTemplateColumns: '2fr 1fr', gap: '20px', marginTop: '24px' }}>
        {/* Revenue Area Chart */}
        <div className="card card-body" style={{ padding: '24px' }}>
          <h3 style={{ marginBottom: '16px', fontSize: '1rem', display: 'flex', alignItems: 'center', gap: 8 }}>
            <FiTrendingUp size={18} color="#00e58f" /> Doanh thu ({FILTER_OPTIONS.find(f => f.value === filter)?.label})
          </h3>
          {chartData.length > 0 ? (
            <div style={{ width: '100%', height: 260 }}>
              <ResponsiveContainer>
                <AreaChart data={chartData} margin={{ top: 5, right: 20, left: 10, bottom: 5 }}>
                  <defs>
                    <linearGradient id="revGrad" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#00e58f" stopOpacity={0.3} />
                      <stop offset="95%" stopColor="#00e58f" stopOpacity={0} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.06)" />
                  <XAxis dataKey="period" tick={{ fill: '#888', fontSize: 12 }} />
                  <YAxis tick={{ fill: '#888', fontSize: 12 }} tickFormatter={v => v >= 1e6 ? `${(v/1e6).toFixed(1)}M` : v >= 1e3 ? `${(v/1e3).toFixed(0)}K` : v} />
                  <Tooltip content={<ChartTooltip />} />
                  <Area type="monotone" dataKey="revenue" name="Doanh thu" stroke="#00e58f" strokeWidth={2.5} fill="url(#revGrad)" />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <EmptyState icon="💰" title="Chưa có doanh thu" subtitle={`Không có đơn thanh toán trong ${FILTER_OPTIONS.find(f => f.value === filter)?.label.toLowerCase()}`} />
          )}
        </div>

        {/* Status Distribution */}
        <div className="card card-body" style={{ padding: '24px' }}>
          <h3 style={{ marginBottom: '16px', fontSize: '1rem' }}>Phân bố đơn hàng</h3>
          {statusDist.length > 0 ? (
            <div style={{ width: '100%', height: 260 }}>
              <ResponsiveContainer>
                <BarChart data={statusDist} layout="vertical" margin={{ top: 5, right: 20, left: 10, bottom: 5 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.06)" />
                  <XAxis type="number" tick={{ fill: '#888', fontSize: 12 }} />
                  <YAxis type="category" dataKey="name" tick={{ fill: '#aaa', fontSize: 12 }} width={70} />
                  <Tooltip content={<ChartTooltip />} />
                  <Bar dataKey="value" name="Số đơn" radius={[0,6,6,0]}>
                    {statusDist.map((entry, idx) => <Cell key={idx} fill={entry.color} />)}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <EmptyState icon="📦" title="Chưa có đơn hàng" subtitle={`Không có đơn hàng nào trong ${FILTER_OPTIONS.find(f => f.value === filter)?.label.toLowerCase()}`} />
          )}
        </div>
      </div>

      {/* Revenue summary card */}
      <div className="card card-body" style={{ marginTop: '20px', display: 'flex', justifyContent: 'space-around', padding: '20px 32px' }}>
        <div style={{ textAlign: 'center' }}>
          <div style={{ fontSize: '0.82rem', color: 'var(--text-muted)', marginBottom: 4 }}>Đã thanh toán</div>
          <div style={{ fontSize: '1.4rem', fontWeight: 800, color: '#00e58f' }}>{fmt(totalRevenue)}</div>
          <div style={{ fontSize: '0.78rem', color: 'var(--text-muted)' }}>{paidOrders.length} đơn</div>
        </div>
        <div style={{ width: 1, background: 'rgba(255,255,255,0.08)' }} />
        <div style={{ textAlign: 'center' }}>
          <div style={{ fontSize: '0.82rem', color: 'var(--text-muted)', marginBottom: 4 }}>Đang xử lý</div>
          <div style={{ fontSize: '1.4rem', fontWeight: 800, color: '#f59e0b' }}>{fmt(pendingRevenue)}</div>
          <div style={{ fontSize: '0.78rem', color: 'var(--text-muted)' }}>{pendingOrders.length} đơn</div>
        </div>
        <div style={{ width: 1, background: 'rgba(255,255,255,0.08)' }} />
        <div style={{ textAlign: 'center' }}>
          <div style={{ fontSize: '0.82rem', color: 'var(--text-muted)', marginBottom: 4 }}>Danh mục</div>
          <div style={{ fontSize: '1.4rem', fontWeight: 800, color: '#8b5cf6' }}>{stats.categories}</div>
        </div>
        <div style={{ width: 1, background: 'rgba(255,255,255,0.08)' }} />
        <div style={{ textAlign: 'center' }}>
          <div style={{ fontSize: '0.82rem', color: 'var(--text-muted)', marginBottom: 4 }}>Khách hàng</div>
          <div style={{ fontSize: '1.4rem', fontWeight: 800, color: '#ec4899' }}>{stats.customers}</div>
        </div>
      </div>
    </div>
  );
}


export function AdminProducts() {
  const [products, setProducts] = useState([]);
  const [categories, setCategories] = useState([]);
  const [showForm, setShowForm] = useState(false);
  const [editId, setEditId] = useState(null);
  const [form, setForm] = useState({
    name: '', description: '', price: '', stock: '', category_id: '', image_url: '',
    author: '', publisher: '', isbn: '', brand: '', warranty: '12', size: 'M', color: '', material: '',
  });

  useEffect(() => {
    fetchProducts();
    categoryAPI.list().then(res => setCategories(res.data.categories || [])).catch(() => {});
  }, []);

  const fetchProducts = () => {
    productAPI.list().then(res => setProducts(res.data.products || res.data || [])).catch(() => {});
  };

  const getDomain = (catId) => {
    const cat = categories.find(c => c.id === Number(catId));
    return cat?.domain || 'BOOK';
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    try {
      const domain = getDomain(form.category_id);
      // Base fields only
      const data = {
        name: form.name,
        description: form.description,
        price: parseFloat(form.price),
        stock: parseInt(form.stock),
        category_id: parseInt(form.category_id),
      };
      // Only include image_url if non-empty
      if (form.image_url) data.image_url = form.image_url;
      // Only include domain-specific fields
      if (domain === 'BOOK') {
        if (form.author) data.author = form.author;
        if (form.publisher) data.publisher = form.publisher;
        if (form.isbn) data.isbn = form.isbn;
      } else if (domain === 'ELECTRONICS') {
        if (form.brand) data.brand = form.brand;
        if (form.warranty) data.warranty = parseInt(form.warranty);
      } else if (domain === 'FASHION') {
        data.size = form.size || 'M';
        if (form.color) data.color = form.color;
        if (form.material) data.material = form.material;
      }

      if (editId) {
        await productAPI.update(editId, data);
        toast.success('Cập nhật sản phẩm thành công!');
      } else {
        const res = await productAPI.create(data);
        if (res.data?.success) {
          toast.success('Thêm sản phẩm thành công!');
        } else {
          toast.error('Tạo sản phẩm thất bại: ' + (res.data?.error || 'Lỗi không xác định'));
          return;
        }
      }
      setShowForm(false);
      setEditId(null);
      resetForm();
      fetchProducts();
    } catch (err) {
      const details = err.response?.data?.details || err.response?.data;
      toast.error('Thất bại: ' + (typeof details === 'object' ? JSON.stringify(details) : details || 'Lỗi không xác định'));
    }
  };

  const handleEdit = (p) => {
    const detail = p.book_detail || p.electronics_detail || p.fashion_detail || {};
    setForm({
      name: p.name, description: p.description || '', price: p.price, stock: p.stock,
      category_id: p.category, image_url: p.image_url || '',
      author: detail.author || '', publisher: detail.publisher || '', isbn: detail.isbn || '',
      brand: detail.brand || '', warranty: detail.warranty || '12',
      size: detail.size || 'M', color: detail.color || '', material: detail.material || '',
    });
    setEditId(p.id);
    setShowForm(true);
  };

  const handleDelete = async (id) => {
    if (!confirm('Bạn có chắc muốn xóa sản phẩm này?')) return;
    try {
      await productAPI.delete(id);
      toast.success('Đã xóa sản phẩm');
      fetchProducts();
    } catch { toast.error('Xóa thất bại'); }
  };

  const resetForm = () => setForm({
    name: '', description: '', price: '', stock: '', category_id: '', image_url: '',
    author: '', publisher: '', isbn: '', brand: '', warranty: '12', size: 'M', color: '', material: '',
  });

  const selectedDomain = getDomain(form.category_id);

  return (
    <div>
      <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '20px' }}>
        <h2>Quản lý sản phẩm ({products.length})</h2>
        <button className="btn btn-primary" onClick={() => { resetForm(); setEditId(null); setShowForm(!showForm); }}>
          <FiPlus /> {showForm ? 'Đóng' : 'Thêm sản phẩm'}
        </button>
      </div>

      {/* Product Form */}
      {showForm && (
        <form onSubmit={handleSubmit} className="card card-body" style={{ marginBottom: '24px' }}>
          <h3 style={{ marginBottom: '16px' }}>{editId ? 'Sửa sản phẩm' : 'Thêm sản phẩm mới'}</h3>
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '16px' }}>
            <div className="form-group">
              <label className="form-label">Tên sản phẩm *</label>
              <input type="text" className="form-input" value={form.name}
                onChange={e => setForm({ ...form, name: e.target.value })} required />
            </div>
            <div className="form-group">
              <label className="form-label">Danh mục *</label>
              <select className="form-input" value={form.category_id}
                onChange={e => setForm({ ...form, category_id: e.target.value })} required>
                <option value="">-- Chọn danh mục --</option>
                {categories.map(c => (
                  <option key={c.id} value={c.id}>{c.name} ({c.domain})</option>
                ))}
              </select>
            </div>
            <div className="form-group">
              <label className="form-label">Giá (VNĐ) *</label>
              <input type="number" className="form-input" value={form.price}
                onChange={e => setForm({ ...form, price: e.target.value })} required min="0" />
            </div>
            <div className="form-group">
              <label className="form-label">Tồn kho *</label>
              <input type="number" className="form-input" value={form.stock}
                onChange={e => setForm({ ...form, stock: e.target.value })} required min="0" />
            </div>
          </div>
          <div className="form-group">
            <label className="form-label">Mô tả</label>
            <textarea className="form-input" value={form.description}
              onChange={e => setForm({ ...form, description: e.target.value })} />
          </div>
          <div className="form-group">
            <label className="form-label">URL Hình ảnh</label>
            <input type="text" className="form-input" value={form.image_url}
              onChange={e => setForm({ ...form, image_url: e.target.value })} placeholder="https://..." />
          </div>

          {/* Domain-specific fields */}
          {selectedDomain === 'BOOK' && (
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr', gap: '16px' }}>
              <div className="form-group">
                <label className="form-label">Tác giả</label>
                <input type="text" className="form-input" value={form.author}
                  onChange={e => setForm({ ...form, author: e.target.value })} />
              </div>
              <div className="form-group">
                <label className="form-label">NXB</label>
                <input type="text" className="form-input" value={form.publisher}
                  onChange={e => setForm({ ...form, publisher: e.target.value })} />
              </div>
              <div className="form-group">
                <label className="form-label">ISBN</label>
                <input type="text" className="form-input" value={form.isbn}
                  onChange={e => setForm({ ...form, isbn: e.target.value })} />
              </div>
            </div>
          )}
          {selectedDomain === 'ELECTRONICS' && (
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '16px' }}>
              <div className="form-group">
                <label className="form-label">Thương hiệu</label>
                <input type="text" className="form-input" value={form.brand}
                  onChange={e => setForm({ ...form, brand: e.target.value })} />
              </div>
              <div className="form-group">
                <label className="form-label">Bảo hành (tháng)</label>
                <input type="number" className="form-input" value={form.warranty}
                  onChange={e => setForm({ ...form, warranty: e.target.value })} />
              </div>
            </div>
          )}
          {selectedDomain === 'FASHION' && (
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr', gap: '16px' }}>
              <div className="form-group">
                <label className="form-label">Size</label>
                <select className="form-input" value={form.size} onChange={e => setForm({ ...form, size: e.target.value })}>
                  {['XS', 'S', 'M', 'L', 'XL', 'XXL', 'FREE'].map(s => <option key={s} value={s}>{s}</option>)}
                </select>
              </div>
              <div className="form-group">
                <label className="form-label">Màu sắc</label>
                <input type="text" className="form-input" value={form.color}
                  onChange={e => setForm({ ...form, color: e.target.value })} />
              </div>
              <div className="form-group">
                <label className="form-label">Chất liệu</label>
                <input type="text" className="form-input" value={form.material}
                  onChange={e => setForm({ ...form, material: e.target.value })} />
              </div>
            </div>
          )}

          <div style={{ display: 'flex', gap: '12px' }}>
            <button type="submit" className="btn btn-primary">{editId ? 'Cập nhật' : 'Tạo sản phẩm'}</button>
            <button type="button" className="btn btn-secondary" onClick={() => { setShowForm(false); setEditId(null); }}>Hủy</button>
          </div>
        </form>
      )}

      {/* Product Table */}
      <div className="card" style={{ overflow: 'auto' }}>
        <table className="table">
          <thead>
            <tr>
              <th>ID</th>
              <th>Tên</th>
              <th>Danh mục</th>
              <th>Giá</th>
              <th>Kho</th>
              <th>Thao tác</th>
            </tr>
          </thead>
          <tbody>
            {products.map(p => (
              <tr key={p.id}>
                <td>{p.id}</td>
                <td>
                  <span className={`badge badge-${(p.domain || 'book').toLowerCase()}`} style={{ marginRight: '8px' }}>{p.domain}</span>
                  {p.name}
                </td>
                <td>{p.category_name}</td>
                <td style={{ fontWeight: '600' }}>{Number(p.price).toLocaleString('vi-VN')}₫</td>
                <td><span className={p.stock > 0 ? '' : 'badge badge-danger'}>{p.stock}</span></td>
                <td>
                  <div style={{ display: 'flex', gap: '6px' }}>
                    <Link to={`/admin/products/${p.id}`} className="btn btn-secondary btn-sm" title="Xem chi tiết"><FiEye size={14} /></Link>
                    <button className="btn btn-secondary btn-sm" onClick={() => handleEdit(p)}><FiEdit size={14} /></button>
                    <button className="btn btn-danger btn-sm" onClick={() => handleDelete(p.id)}><FiTrash2 size={14} /></button>
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        {products.length === 0 && <div className="empty-state"><p>Chưa có sản phẩm nào</p></div>}
      </div>
    </div>
  );
}


export function AdminOrders() {
  const navigate = useNavigate();
  const [orders, setOrders] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    orderAPI.list()
      .then(res => {
        const all = res.data.orders || [];
        setOrders(all.filter(o => o.status !== 'PAID' && o.status !== 'CANCELLED'));
      })
      .finally(() => setLoading(false));
  }, []);

  const handleStatus = async (orderId, newStatus) => {
    try {
      await orderAPI.updateStatus(orderId, newStatus);
      toast.success(`Đã cập nhật trạng thái → ${STATUS_LABEL_TEXT[newStatus] || newStatus}`);
      const res = await orderAPI.list();
      const all = res.data.orders || [];
      setOrders(all.filter(o => o.status !== 'PAID' && o.status !== 'CANCELLED'));
    } catch (err) {
      toast.error(err.response?.data?.message || 'Cập nhật thất bại');
    }
  };

  const STATUS_BADGES = {
    PENDING: 'badge-warning', APPROVED: 'badge-info', SHIPPING: 'badge-info',
    DELIVERED: 'badge-success', PAID: 'badge-success', CANCELLED: 'badge-danger',
  };

  const STATUS_LABEL_TEXT = {
    PENDING: 'Chờ xử lý', APPROVED: 'Đã duyệt', SHIPPING: 'Đang giao',
    DELIVERED: 'Đã giao', PAID: 'Đã thanh toán', CANCELLED: 'Đã hủy',
  };

  const TRANSITIONS = {
    PENDING: ['APPROVED', 'CANCELLED'],
    APPROVED: ['SHIPPING', 'CANCELLED'],
    SHIPPING: ['DELIVERED'],
    DELIVERED: [],   // payment handled by user via OrderDetail
    PAID: [],
    CANCELLED: [],
  };

  const TRANSITION_LABELS = {
    APPROVED: 'Duyệt đơn', SHIPPING: 'Giao hàng', DELIVERED: 'Đã giao',
    CANCELLED: 'Hủy đơn',
  };

  if (loading) return <div className="loading-spinner"><div className="spinner"></div></div>;

  return (
    <div>
      <div className="admin-content-header">
        <div>
          <h1>Quản lý đơn hàng</h1>
          <p>{orders.length} đơn hàng</p>
        </div>
      </div>
      {orders.length > 0 ? (
        <div className="card" style={{ overflow: 'auto' }}>
          <table className="table">
            <thead>
              <tr>
                <th>Mã đơn</th>
                <th>Khách hàng</th>
                <th>Trạng thái</th>
                <th>Tổng tiền</th>
                <th>Ngày tạo</th>
                <th>Thao tác</th>
              </tr>
            </thead>
            <tbody>
              {orders.map(o => (
                <tr key={o.id}>
                  <td style={{ fontWeight: '600' }}>{o.order_number}</td>
                  <td>#{o.customer_id}</td>
                  <td><span className={`badge ${STATUS_BADGES[o.status] || 'badge-info'}`}>{STATUS_LABEL_TEXT[o.status] || o.status}</span></td>
                  <td style={{ fontWeight: '600' }}>{Number(o.total_amount).toLocaleString('vi-VN')}₫</td>
                  <td>{new Date(o.created_at).toLocaleDateString('vi-VN')}</td>
                  <td>
                    <div style={{ display: 'flex', gap: '4px', flexWrap: 'wrap', alignItems: 'center' }}>
                      <button className="btn btn-secondary btn-sm" onClick={() => navigate(`/admin/orders/${o.id}`)} title="Xem chi tiết">
                        <FiEye size={14} />
                      </button>
                      {(TRANSITIONS[o.status] || []).map(s => (
                        <button key={s} className={`btn btn-sm ${s === 'CANCELLED' ? 'btn-danger' : 'btn-primary'}`}
                          onClick={() => handleStatus(o.id, s)}>
                          {TRANSITION_LABELS[s] || s}
                        </button>
                      ))}
                      {!TRANSITIONS[o.status]?.length && <span style={{ color: 'var(--text-muted)', fontSize: '0.8rem' }}>—</span>}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <div className="card card-body">
          <EmptyState icon="📋" title="Chưa có đơn hàng đang xử lý" subtitle="Tất cả đơn hàng đã được xử lý hoặc chưa có đơn hàng mới" />
        </div>
      )}
    </div>
  );
}


export function AdminCustomers() {
  const navigate = useNavigate();
  const [customers, setCustomers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState('');

  useEffect(() => {
    adminAPI.customers()
      .then(res => setCustomers(res.data.customers || []))
      .catch(() => {})
      .finally(() => setLoading(false));
  }, []);

  const filtered = customers.filter(c =>
    !search || c.name?.toLowerCase().includes(search.toLowerCase()) || c.email?.toLowerCase().includes(search.toLowerCase())
  );

  if (loading) return <div className="loading-spinner"><div className="spinner"></div></div>;

  return (
    <div>
      <div className="admin-content-header">
        <div>
          <h1>Khách hàng</h1>
          <p>{customers.length} khách hàng trên hệ thống</p>
        </div>
        <div>
          <input type="text" className="form-input" placeholder="Tìm theo tên hoặc email..." value={search} onChange={e => setSearch(e.target.value)}
            style={{ width: '260px', fontSize: '0.85rem' }} />
        </div>
      </div>
      <div className="card" style={{ overflow: 'auto' }}>
        <table className="table">
          <thead>
            <tr><th>ID</th><th>Tên</th><th>Email</th><th>SĐT</th><th>Ngày tạo</th><th>Thao tác</th></tr>
          </thead>
          <tbody>
            {filtered.map(c => (
              <tr key={c.id} style={{ cursor: 'pointer' }} onClick={() => navigate(`/admin/customers/${c.id}`)}>
                <td>{c.id}</td>
                <td style={{ fontWeight: '600' }}>{c.name}</td>
                <td>{c.email}</td>
                <td>{c.phone || '-'}</td>
                <td>{new Date(c.created_at).toLocaleDateString('vi-VN')}</td>
                <td><button className="btn btn-secondary btn-sm" onClick={e => { e.stopPropagation(); navigate(`/admin/customers/${c.id}`); }}><FiEye size={14} /></button></td>
              </tr>
            ))}
          </tbody>
        </table>
        {filtered.length === 0 && <div className="empty-state"><p>Không tìm thấy khách hàng</p></div>}
      </div>
    </div>
  );
}


export function AdminCategories() {
  const [categories, setCategories] = useState([]);
  const [showForm, setShowForm] = useState(false);
  const [editId, setEditId] = useState(null);
  const [form, setForm] = useState({ name: '', domain: 'BOOK', description: '' });
  const [loading, setLoading] = useState(true);

  const DOMAIN_OPTIONS = [
    { value: 'BOOK', label: '📚 Sách' },
    { value: 'ELECTRONICS', label: '💻 Điện tử' },
    { value: 'FASHION', label: '👗 Thời trang' },
  ];

  useEffect(() => {
    fetchCategories();
  }, []);

  const fetchCategories = () => {
    setLoading(true);
    categoryAPI.list()
      .then(res => setCategories(res.data.categories || []))
      .catch(() => {})
      .finally(() => setLoading(false));
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    try {
      if (editId) {
        await categoryAPI.update(editId, form);
        toast.success('Cập nhật danh mục thành công!');
      } else {
        await categoryAPI.create(form);
        toast.success('Thêm danh mục thành công!');
      }
      setShowForm(false);
      setEditId(null);
      setForm({ name: '', domain: 'BOOK', description: '' });
      fetchCategories();
    } catch (err) {
      toast.error('Thất bại: ' + JSON.stringify(err.response?.data || ''));
    }
  };

  const handleEdit = (cat) => {
    setForm({ name: cat.name, domain: cat.domain || 'BOOK', description: cat.description || '' });
    setEditId(cat.id);
    setShowForm(true);
  };

  const handleDelete = async (id) => {
    if (!confirm('Bạn có chắc muốn xóa danh mục này?')) return;
    try {
      await categoryAPI.delete(id);
      toast.success('Đã xóa danh mục');
      fetchCategories();
    } catch { toast.error('Xóa thất bại'); }
  };

  if (loading) return <div className="loading-spinner"><div className="spinner"></div></div>;

  return (
    <div>
      <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '20px' }}>
        <h2>Quản lý danh mục ({categories.length})</h2>
        <button className="btn btn-primary" onClick={() => { setForm({ name: '', domain: 'BOOK', description: '' }); setEditId(null); setShowForm(!showForm); }}>
          <FiPlus /> {showForm ? 'Đóng' : 'Thêm danh mục'}
        </button>
      </div>

      {showForm && (
        <form onSubmit={handleSubmit} className="card card-body" style={{ marginBottom: '24px' }}>
          <h3 style={{ marginBottom: '16px' }}>{editId ? 'Sửa danh mục' : 'Thêm danh mục mới'}</h3>
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '16px' }}>
            <div className="form-group">
              <label className="form-label">Tên danh mục *</label>
              <input type="text" className="form-input" value={form.name}
                onChange={e => setForm({ ...form, name: e.target.value })} required />
            </div>
            <div className="form-group">
              <label className="form-label">Ngành hàng *</label>
              <select className="form-input" value={form.domain}
                onChange={e => setForm({ ...form, domain: e.target.value })} required>
                {DOMAIN_OPTIONS.map(d => (
                  <option key={d.value} value={d.value}>{d.label}</option>
                ))}
              </select>
            </div>
          </div>
          <div className="form-group">
            <label className="form-label">Mô tả</label>
            <textarea className="form-input" value={form.description}
              onChange={e => setForm({ ...form, description: e.target.value })} />
          </div>
          <div style={{ display: 'flex', gap: '12px' }}>
            <button type="submit" className="btn btn-primary">{editId ? 'Cập nhật' : 'Tạo danh mục'}</button>
            <button type="button" className="btn btn-secondary" onClick={() => { setShowForm(false); setEditId(null); }}>Hủy</button>
          </div>
        </form>
      )}

      <div className="card" style={{ overflow: 'auto' }}>
        <table className="table">
          <thead>
            <tr><th>ID</th><th>Tên</th><th>Ngành hàng</th><th>Mô tả</th><th>Thao tác</th></tr>
          </thead>
          <tbody>
            {categories.map(c => (
              <tr key={c.id}>
                <td>{c.id}</td>
                <td style={{ fontWeight: '600' }}>{c.name}</td>
                <td><span className={`badge badge-${(c.domain || 'book').toLowerCase()}`}>{c.domain}</span></td>
                <td style={{ color: 'var(--text-muted)', maxWidth: '300px', overflow: 'hidden', textOverflow: 'ellipsis' }}>{c.description || '-'}</td>
                <td>
                  <div style={{ display: 'flex', gap: '6px' }}>
                    <button className="btn btn-secondary btn-sm" onClick={() => handleEdit(c)}><FiEdit size={14} /></button>
                    <button className="btn btn-danger btn-sm" onClick={() => handleDelete(c.id)}><FiTrash2 size={14} /></button>
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        {categories.length === 0 && <div className="empty-state"><p>Chưa có danh mục nào</p></div>}
      </div>
    </div>
  );
}
