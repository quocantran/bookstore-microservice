import { useState, useEffect } from 'react';
import { Link, useNavigate, Outlet, useLocation } from 'react-router-dom';
import { useAuth } from '../../contexts/AuthContext';
import { productAPI, orderAPI, categoryAPI, adminAPI } from '../../api';
import toast from 'react-hot-toast';
import { FiPackage, FiShoppingBag, FiGrid, FiUsers, FiPlus, FiEdit, FiTrash2, FiEye, FiTag, FiBarChart2, FiSettings } from 'react-icons/fi';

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
    ...(isAdmin ? [
      { path: '/admin/categories', label: 'Danh mục', icon: <FiTag size={18} /> },
      { path: '/admin/customers', label: 'Khách hàng', icon: <FiUsers size={18} /> },
    ] : []),
  ];

  return (
    <div className="admin-layout">
      {/* Sidebar */}
      <aside className="admin-sidebar">
        <div className="admin-sidebar-brand">
          <h2>Admin Panel</h2>
          <span>{role === 'ADMIN' ? 'Quản trị viên' : 'Nhân viên'}</span>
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

  useEffect(() => {
    Promise.all([
      productAPI.list().catch(() => ({ data: { products: [] } })),
      orderAPI.list().catch(() => ({ data: { orders: [] } })),
      categoryAPI.list().catch(() => ({ data: { categories: [] } })),
      adminAPI.customers().catch(() => ({ data: { customers: [] } })),
    ]).then(([p, o, c, u]) => {
      setStats({
        products: (p.data.products || []).length,
        orders: (o.data.orders || []).length,
        categories: (c.data.categories || []).length,
        customers: (u.data.customers || []).length,
      });
    });
  }, []);

  return (
    <div>
      <div className="admin-content-header">
        <div>
          <h1>Dashboard</h1>
          <p>Tổng quan hệ thống quản lý</p>
        </div>
      </div>
      <div className="dashboard-stats">
        <div className="stat-card">
          <div className="stat-card-icon purple"><FiShoppingBag /></div>
          <div>
            <div className="stat-card-value">{stats.products}</div>
            <div className="stat-card-label">Sản phẩm</div>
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
          <div className="stat-card-icon green"><FiTag /></div>
          <div>
            <div className="stat-card-value">{stats.categories}</div>
            <div className="stat-card-label">Danh mục</div>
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
      const data = { ...form, price: parseFloat(form.price), stock: parseInt(form.stock), category_id: parseInt(form.category_id) };
      if (editId) {
        await productAPI.update(editId, data);
        toast.success('Cập nhật sản phẩm thành công!');
      } else {
        await productAPI.create(data);
        toast.success('Thêm sản phẩm thành công!');
      }
      setShowForm(false);
      setEditId(null);
      resetForm();
      fetchProducts();
    } catch (err) {
      toast.error('Thất bại: ' + JSON.stringify(err.response?.data || ''));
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
                    <Link to={`/products/${p.id}`} className="btn btn-secondary btn-sm"><FiEye size={14} /></Link>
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
  const [orders, setOrders] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    orderAPI.list()
      .then(res => setOrders(res.data.orders || []))
      .finally(() => setLoading(false));
  }, []);

  const handleStatus = async (orderId, newStatus) => {
    try {
      await orderAPI.updateStatus(orderId, newStatus);
      toast.success(`Đã cập nhật trạng thái → ${STATUS_LABEL_TEXT[newStatus] || newStatus}`);
      const res = await orderAPI.list();
      setOrders(res.data.orders || []);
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
                  <div style={{ display: 'flex', gap: '4px', flexWrap: 'wrap' }}>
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
    </div>
  );
}


export function AdminCustomers() {
  const [customers, setCustomers] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    adminAPI.customers()
      .then(res => setCustomers(res.data.customers || []))
      .catch(() => {})
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <div className="loading-spinner"><div className="spinner"></div></div>;

  return (
    <div>
      <h2 style={{ marginBottom: '20px' }}>Khách hàng ({customers.length})</h2>
      <div className="card" style={{ overflow: 'auto' }}>
        <table className="table">
          <thead>
            <tr><th>ID</th><th>Tên</th><th>Email</th><th>SĐT</th><th>Ngày tạo</th></tr>
          </thead>
          <tbody>
            {customers.map(c => (
              <tr key={c.id}>
                <td>{c.id}</td>
                <td style={{ fontWeight: '600' }}>{c.name}</td>
                <td>{c.email}</td>
                <td>{c.phone || '-'}</td>
                <td>{new Date(c.created_at).toLocaleDateString('vi-VN')}</td>
              </tr>
            ))}
          </tbody>
        </table>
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
