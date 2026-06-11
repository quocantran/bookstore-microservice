import { useState, useEffect, useMemo } from 'react';
import { useNavigate } from 'react-router-dom';
import { orderAPI } from '../../api';
import { FiEye, FiDollarSign, FiTrendingUp, FiCalendar, FiXCircle } from 'react-icons/fi';
import {
  BarChart, Bar, XAxis, YAxis, CartesianGrid,
  Tooltip, ResponsiveContainer,
} from 'recharts';

const FILTER_OPTIONS = [
  { value: 'day', label: 'Hôm nay' },
  { value: 'week', label: '7 ngày qua' },
  { value: 'month', label: '30 ngày qua' },
];

const STATUS_LABEL = { PAID: 'Đã thanh toán', CANCELLED: 'Đã hủy' };
const STATUS_BADGE = { PAID: 'badge-success', CANCELLED: 'badge-danger' };

const fmt = (v) => Number(v || 0).toLocaleString('vi-VN') + '₫';

/* ── date range helper ────────────────────────────── */
function getDateRange(f) {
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
}

function groupByPeriod(orders, filter) {
  const map = {};
  orders.forEach(o => {
    const d = new Date(o.created_at || o.updated_at);
    let key;
    if (filter === 'day') key = `${d.getHours()}:00`;
    else key = d.toLocaleDateString('vi-VN', { day: '2-digit', month: '2-digit' });
    if (!map[key]) map[key] = { period: key, revenue: 0, cancelled: 0, count: 0 };
    if (o.status === 'PAID') map[key].revenue += Number(o.total_amount || 0);
    else map[key].cancelled += Number(o.total_amount || 0);
    map[key].count++;
  });
  const entries = Object.values(map);
  if (filter === 'day') entries.sort((a, b) => parseInt(a.period) - parseInt(b.period));
  return entries;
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

/* ── Empty State ─────────────────────────────────── */
function InvEmptyState({ icon, title, subtitle }) {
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

/* ════════════════════════════════════════════════════
   AdminInvoices
   ════════════════════════════════════════════════════ */
export default function AdminInvoices() {
  const navigate = useNavigate();
  const [allOrders, setAllOrders] = useState([]);
  const [loading, setLoading] = useState(true);
  const [filter, setFilter] = useState('week');

  useEffect(() => {
    orderAPI.list()
      .then(res => {
        const all = res.data.orders || [];
        setAllOrders(all.filter(o => o.status === 'PAID' || o.status === 'CANCELLED'));
      })
      .catch(() => {})
      .finally(() => setLoading(false));
  }, []);

  /* ── filter by date range ────────── */
  const rangeStart = useMemo(() => getDateRange(filter), [filter]);
  const orders = useMemo(() => allOrders.filter(o => {
    const d = new Date(o.created_at || o.updated_at);
    return d >= rangeStart;
  }), [allOrders, rangeStart]);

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
            <div className="stat-card-label">Doanh thu ({FILTER_OPTIONS.find(f => f.value === filter)?.label})</div>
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
        {chartData.length > 0 ? (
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
        ) : (
          <InvEmptyState icon="📊" title="Chưa có dữ liệu biểu đồ" subtitle={`Không có hóa đơn nào trong ${FILTER_OPTIONS.find(f => f.value === filter)?.label.toLowerCase()}`} />
        )}
      </div>

      {/* Table */}
      {orders.length > 0 ? (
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
            </tbody>
          </table>
        </div>
      ) : (
        <div className="card card-body">
          <InvEmptyState icon="🧾" title="Không có hóa đơn" subtitle={`Chưa có hóa đơn nào trong ${FILTER_OPTIONS.find(f => f.value === filter)?.label.toLowerCase()}`} />
        </div>
      )}
    </div>
  );
}
