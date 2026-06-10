import { useState, useEffect, useMemo } from 'react';
import { useNavigate } from 'react-router-dom';
import { orderAPI } from '../../api';
import { FiEye, FiDollarSign, FiTrendingUp, FiCalendar, FiXCircle } from 'react-icons/fi';
import {
  AreaChart, Area, BarChart, Bar, XAxis, YAxis, CartesianGrid,
  Tooltip, ResponsiveContainer, Cell,
} from 'recharts';

const FILTER_OPTIONS = [
  { value: 'day', label: 'Theo ngày' },
  { value: 'week', label: 'Theo tuần' },
  { value: 'month', label: 'Theo tháng' },
];

const STATUS_LABEL = { PAID: 'Đã thanh toán', CANCELLED: 'Đã hủy' };
const STATUS_BADGE = { PAID: 'badge-success', CANCELLED: 'badge-danger' };

const fmt = (v) => Number(v || 0).toLocaleString('vi-VN') + '₫';

/* ── helpers ─────────────────────────────────────── */
function getWeekLabel(d) {
  const date = new Date(d);
  const start = new Date(date);
  start.setDate(date.getDate() - date.getDay() + 1);
  return `${start.getDate()}/${start.getMonth() + 1}`;
}

function groupByPeriod(orders, filter) {
  const map = {};
  orders.forEach(o => {
    const d = new Date(o.created_at || o.updated_at);
    let key;
    if (filter === 'day') key = d.toLocaleDateString('vi-VN');
    else if (filter === 'week') key = `T${getWeekLabel(d)}`;
    else key = `${d.getMonth() + 1}/${d.getFullYear()}`;
    if (!map[key]) map[key] = { period: key, revenue: 0, cancelled: 0, count: 0 };
    if (o.status === 'PAID') map[key].revenue += Number(o.total_amount || 0);
    else map[key].cancelled += Number(o.total_amount || 0);
    map[key].count++;
  });
  return Object.values(map);
}

/* ── Custom Tooltip ──────────────────────────────── */
function ChartTooltip({ active, payload, label }) {
  if (!active || !payload?.length) return null;
  return (
    <div style={{
      background: 'rgba(18,18,35,0.95)', border: '1px solid rgba(255,255,255,0.1)',
      borderRadius: '10px', padding: '12px 16px', fontSize: '0.82rem',
    }}>
      <div style={{ fontWeight: 700, marginBottom: 6 }}>{label}</div>
      {payload.map((p, i) => (
        <div key={i} style={{ color: p.color, marginBottom: 2 }}>
          {p.name}: {fmt(p.value)}
        </div>
      ))}
    </div>
  );
}

/* ════════════════════════════════════════════════════
   AdminInvoices
   ════════════════════════════════════════════════════ */
export default function AdminInvoices() {
  const navigate = useNavigate();
  const [orders, setOrders] = useState([]);
  const [loading, setLoading] = useState(true);
  const [filter, setFilter] = useState('week');

  useEffect(() => {
    orderAPI.list()
      .then(res => {
        const all = res.data.orders || [];
        setOrders(all.filter(o => o.status === 'PAID' || o.status === 'CANCELLED'));
      })
      .catch(() => {})
      .finally(() => setLoading(false));
  }, []);

  const paidOrders = useMemo(() => orders.filter(o => o.status === 'PAID'), [orders]);
  const cancelledOrders = useMemo(() => orders.filter(o => o.status === 'CANCELLED'), [orders]);
  const totalRevenue = useMemo(() => paidOrders.reduce((s, o) => s + Number(o.total_amount || 0), 0), [paidOrders]);
  const totalCancelled = useMemo(() => cancelledOrders.reduce((s, o) => s + Number(o.total_amount || 0), 0), [cancelledOrders]);
  const chartData = useMemo(() => groupByPeriod(orders, filter), [orders, filter]);

  if (loading) return <div className="loading-spinner"><div className="spinner"></div></div>;

  return (
    <div>
      {/* Header */}
      <div className="admin-content-header">
        <div>
          <h1>Hóa đơn</h1>
          <p>{orders.length} hóa đơn · {paidOrders.length} đã thanh toán · {cancelledOrders.length} đã hủy</p>
        </div>
        <div style={{ display: 'flex', gap: '8px', alignItems: 'center' }}>
          <FiCalendar size={16} color="var(--text-muted)" />
          {FILTER_OPTIONS.map(f => (
            <button key={f.value}
              className={`btn btn-sm ${filter === f.value ? 'btn-primary' : 'btn-secondary'}`}
              onClick={() => setFilter(f.value)}>{f.label}</button>
          ))}
        </div>
      </div>

      {/* Stats Row */}
      <div className="dashboard-stats" style={{ marginBottom: '24px' }}>
        <div className="stat-card">
          <div className="stat-card-icon green"><FiDollarSign /></div>
          <div>
            <div className="stat-card-value" style={{ fontSize: '1.3rem' }}>{fmt(totalRevenue)}</div>
            <div className="stat-card-label">Tổng doanh thu</div>
          </div>
        </div>
        <div className="stat-card">
          <div className="stat-card-icon orange"><FiTrendingUp /></div>
          <div>
            <div className="stat-card-value">{paidOrders.length}</div>
            <div className="stat-card-label">Đơn thành công</div>
          </div>
        </div>
        <div className="stat-card">
          <div className="stat-card-icon pink"><FiXCircle /></div>
          <div>
            <div className="stat-card-value">{fmt(totalCancelled)}</div>
            <div className="stat-card-label">Giá trị đã hủy</div>
          </div>
        </div>
      </div>

      {/* Chart */}
      <div className="card card-body" style={{ marginBottom: '24px', padding: '24px' }}>
        <h3 style={{ marginBottom: '20px', fontSize: '1rem' }}>
          Doanh thu & Hủy đơn ({FILTER_OPTIONS.find(f => f.value === filter)?.label})
        </h3>
        <div style={{ width: '100%', height: 280 }}>
          <ResponsiveContainer>
            <BarChart data={chartData} margin={{ top: 5, right: 20, left: 10, bottom: 5 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.06)" />
              <XAxis dataKey="period" tick={{ fill: '#888', fontSize: 12 }} />
              <YAxis tick={{ fill: '#888', fontSize: 12 }} tickFormatter={v => v >= 1e6 ? `${(v/1e6).toFixed(1)}M` : v >= 1e3 ? `${(v/1e3).toFixed(0)}K` : v} />
              <Tooltip content={<ChartTooltip />} />
              <Bar dataKey="revenue" name="Doanh thu" fill="#00e58f" radius={[6,6,0,0]} />
              <Bar dataKey="cancelled" name="Đã hủy" fill="#ff5252" radius={[6,6,0,0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* Table */}
      <div className="card" style={{ overflow: 'auto' }}>
        <table className="table">
          <thead>
            <tr>
              <th>Mã đơn</th><th>KH</th><th>Trạng thái</th>
              <th>Tổng tiền</th><th>Ngày</th><th>Thao tác</th>
            </tr>
          </thead>
          <tbody>
            {orders.map(o => (
              <tr key={o.id}>
                <td style={{ fontWeight: 600 }}>{o.order_number}</td>
                <td>#{o.customer_id}</td>
                <td><span className={`badge ${STATUS_BADGE[o.status]}`}>{STATUS_LABEL[o.status]}</span></td>
                <td style={{ fontWeight: 600 }}>{fmt(o.total_amount)}</td>
                <td>{new Date(o.created_at).toLocaleDateString('vi-VN')}</td>
                <td>
                  <button className="btn btn-secondary btn-sm" onClick={() => navigate(`/admin/orders/${o.id}`)}>
                    <FiEye size={14} />
                  </button>
                </td>
              </tr>
            ))}
            {orders.length === 0 && (
              <tr><td colSpan={6} style={{ textAlign: 'center', color: 'var(--text-muted)', padding: '32px' }}>Chưa có hóa đơn</td></tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
