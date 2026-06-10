import { useState, useEffect } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { productAPI } from '../../api';
import toast from 'react-hot-toast';
import {
  FiArrowLeft, FiPackage, FiShoppingBag, FiTag, FiStar,
  FiEdit, FiBox, FiHash, FiImage, FiBookOpen, FiCpu, FiShield
} from 'react-icons/fi';


const DOMAIN_EMOJI = { BOOK: '📚', ELECTRONICS: '💻', FASHION: '👗' };
const DOMAIN_LABELS = { BOOK: 'Sách', ELECTRONICS: 'Điện tử', FASHION: 'Thời trang' };


export default function AdminProductDetail() {
  const { id } = useParams();
  const navigate = useNavigate();
  const [product, setProduct] = useState(null);
  const [reviews, setReviews] = useState({ reviews: [], rating: {} });
  const [loading, setLoading] = useState(true);
  const [imgError, setImgError] = useState(false);

  useEffect(() => {
    setLoading(true);
    Promise.all([
      productAPI.detail(id),
      productAPI.reviews(id).catch(() => ({ data: { reviews: [], rating: {} } })),
    ])
      .then(([prodRes, revRes]) => {
        setProduct(prodRes.data.product || prodRes.data);
        setReviews({ reviews: revRes.data.reviews || [], rating: revRes.data.rating || {} });
      })
      .catch(() => toast.error('Không thể tải sản phẩm'))
      .finally(() => setLoading(false));
  }, [id]);

  if (loading) return <div className="loading-spinner"><div className="spinner"></div></div>;
  if (!product) return (
    <div style={{ padding: '40px', textAlign: 'center', color: 'var(--text-muted)' }}>
      Không tìm thấy sản phẩm
    </div>
  );

  const domain = product.domain || 'BOOK';
  const detail = product.book_detail || product.electronics_detail || product.fashion_detail || {};
  const price = Number(product.price || 0);
  const avgRating = reviews.rating.average_rating ?? 0;
  const totalReviews = reviews.rating.total_reviews ?? 0;

  const StockBadge = () => {
    if (product.stock <= 0) return <span className="badge badge-danger">Hết hàng</span>;
    if (product.stock <= 10) return <span className="badge badge-warning">Sắp hết ({product.stock})</span>;
    return <span className="badge badge-success">Còn hàng ({product.stock})</span>;
  };

  return (
    <div>
      {/* Header */}
      <div style={{ display: 'flex', alignItems: 'center', gap: '16px', marginBottom: '28px' }}>
        <button className="btn btn-secondary" onClick={() => navigate('/admin/products')}
          style={{ width: '40px', height: '40px', padding: 0, display: 'flex', alignItems: 'center', justifyContent: 'center', borderRadius: '12px' }}>
          <FiArrowLeft size={18} />
        </button>
        <div style={{ flex: 1 }}>
          <h1 style={{ margin: 0, fontSize: '1.6rem' }}>Chi tiết sản phẩm</h1>
          <p style={{ margin: 0, color: 'var(--text-muted)', fontSize: '0.9rem' }}>
            ID: #{product.id} · Ngày tạo: {new Date(product.created_at).toLocaleString('vi-VN')}
          </p>
        </div>
        <button className="btn btn-primary" onClick={() => navigate('/admin/products')}
          style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
          <FiEdit size={16} /> Quay về & Chỉnh sửa
        </button>
      </div>

      {/* Product Hero Card */}
      <div className="card card-body" style={{ marginBottom: '24px', padding: '0', overflow: 'hidden' }}>
        <div style={{ display: 'grid', gridTemplateColumns: '320px 1fr', minHeight: '340px' }}>
          {/* Image */}
          <div style={{
            display: 'flex', alignItems: 'center', justifyContent: 'center',
            background: 'rgba(255,255,255,0.02)', borderRight: '1px solid rgba(255,255,255,0.06)',
            padding: '24px', fontSize: '5rem',
          }}>
            {product.image_url && !imgError ? (
              <img src={product.image_url} alt={product.name}
                onError={() => setImgError(true)}
                style={{ width: '100%', maxHeight: '300px', objectFit: 'contain', borderRadius: '12px' }} />
            ) : (
              <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: '8px' }}>
                <span>{DOMAIN_EMOJI[domain] || '📦'}</span>
                {product.image_url && imgError && (
                  <span style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>Ảnh không tải được</span>
                )}
              </div>
            )}
          </div>

          {/* Info */}
          <div style={{ padding: '28px 32px', display: 'flex', flexDirection: 'column', justifyContent: 'center' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '10px', marginBottom: '12px' }}>
              <span className={`badge badge-${domain.toLowerCase()}`} style={{ fontSize: '0.8rem' }}>
                {DOMAIN_LABELS[domain] || domain}
              </span>
              <span style={{ color: 'var(--text-muted)', fontSize: '0.85rem' }}>
                {product.category_name}
              </span>
            </div>

            <h2 style={{ margin: '0 0 16px 0', fontSize: '1.8rem', fontWeight: '800', lineHeight: '1.3' }}>
              {product.name}
            </h2>

            {/* Rating */}
            <div style={{ display: 'flex', alignItems: 'center', gap: '10px', marginBottom: '16px' }}>
              <span style={{ color: '#f59e0b', fontSize: '1.2rem', letterSpacing: '2px' }}>
                {'★'.repeat(Math.round(avgRating))}{'☆'.repeat(5 - Math.round(avgRating))}
              </span>
              <span style={{ color: 'var(--text-secondary)', fontSize: '0.9rem' }}>
                {avgRating > 0 ? `${avgRating.toFixed(1)} / 5` : 'Chưa có đánh giá'} ({totalReviews} đánh giá)
              </span>
            </div>

            {/* Price & Stock */}
            <div style={{ display: 'flex', alignItems: 'center', gap: '20px', marginBottom: '20px' }}>
              <div style={{
                fontSize: '2rem', fontWeight: '800',
                background: 'linear-gradient(135deg, #00e58f 0%, #00cfff 100%)',
                WebkitBackgroundClip: 'text', WebkitTextFillColor: 'transparent',
              }}>
                {price.toLocaleString('vi-VN')}₫
              </div>
              <StockBadge />
            </div>

            {/* Description */}
            {product.description && (
              <p style={{ color: 'var(--text-secondary)', margin: 0, lineHeight: '1.7', fontSize: '0.92rem' }}>
                {product.description}
              </p>
            )}
          </div>
        </div>
      </div>

      {/* Info Grid */}
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '20px', marginBottom: '24px' }}>
        {/* General Info */}
        <div className="card card-body">
          <h3 style={{ display: 'flex', alignItems: 'center', gap: '8px', marginBottom: '16px', fontSize: '1rem' }}>
            <FiShoppingBag size={18} color="#00e58f" /> Thông tin chung
          </h3>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
            <InfoRow label="Mã sản phẩm" value={`#${product.id}`} />
            <InfoRow label="Tên sản phẩm" value={product.name} />
            <InfoRow label="Danh mục" value={product.category_name || '—'} />
            <InfoRow label="Ngành hàng" value={DOMAIN_LABELS[domain] || domain} />
            <InfoRow label="Giá bán" value={`${price.toLocaleString('vi-VN')}₫`} highlight />
            <InfoRow label="Tồn kho" value={`${product.stock} sản phẩm`}
              valueColor={product.stock <= 0 ? '#ff5252' : product.stock <= 10 ? '#ffc107' : '#00e58f'} />
          </div>
        </div>

        {/* Domain-Specific Info */}
        <div className="card card-body">
          <h3 style={{ display: 'flex', alignItems: 'center', gap: '8px', marginBottom: '16px', fontSize: '1rem' }}>
            {domain === 'BOOK' ? <FiBookOpen size={18} color="#ba68c8" /> :
             domain === 'ELECTRONICS' ? <FiCpu size={18} color="#00cfff" /> :
             <FiTag size={18} color="#ff9800" />}
            {domain === 'BOOK' ? 'Thông tin sách' :
             domain === 'ELECTRONICS' ? 'Thông tin điện tử' : 'Thông tin thời trang'}
          </h3>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
            {domain === 'BOOK' && (<>
              <InfoRow label="Tác giả" value={detail.author || '—'} />
              <InfoRow label="Nhà xuất bản" value={detail.publisher || '—'} />
              <InfoRow label="ISBN" value={detail.isbn || '—'} />
              {detail.pages && <InfoRow label="Số trang" value={detail.pages} />}
              {detail.language && <InfoRow label="Ngôn ngữ" value={detail.language} />}
            </>)}
            {domain === 'ELECTRONICS' && (<>
              <InfoRow label="Thương hiệu" value={detail.brand || '—'} />
              <InfoRow label="Model" value={detail.model_number || '—'} />
              <InfoRow label="Bảo hành" value={detail.warranty ? `${detail.warranty} tháng` : '—'} />
              {detail.specs && typeof detail.specs === 'object' ? (
                Object.entries(detail.specs).map(([k, v]) => (
                  <InfoRow key={k} label={k.charAt(0).toUpperCase() + k.slice(1)} value={typeof v === 'object' ? JSON.stringify(v) : String(v)} />
                ))
              ) : detail.specs ? (
                <InfoRow label="Thông số" value={String(detail.specs)} />
              ) : null}
            </>)}
            {domain === 'FASHION' && (<>
              <InfoRow label="Size" value={detail.size || '—'} />
              <InfoRow label="Màu sắc" value={detail.color || '—'} />
              <InfoRow label="Chất liệu" value={detail.material || '—'} />
              {detail.gender && <InfoRow label="Giới tính" value={detail.gender} />}
            </>)}
            {!detail || Object.keys(detail).length === 0 && (
              <p style={{ color: 'var(--text-muted)', fontSize: '0.88rem', margin: 0 }}>
                Chưa có thông tin chi tiết
              </p>
            )}
          </div>
        </div>
      </div>

      {/* Image URL */}
      {product.image_url && (
        <div className="card card-body" style={{ marginBottom: '24px' }}>
          <h3 style={{ display: 'flex', alignItems: 'center', gap: '8px', marginBottom: '12px', fontSize: '1rem' }}>
            <FiImage size={18} color="#ff9800" /> URL Hình ảnh
          </h3>
          <div style={{
            padding: '10px 14px', borderRadius: '8px',
            background: 'rgba(255,255,255,0.04)', border: '1px solid rgba(255,255,255,0.06)',
            fontSize: '0.85rem', color: 'var(--text-secondary)', wordBreak: 'break-all',
          }}>
            {product.image_url}
          </div>
        </div>
      )}

      {/* Reviews */}
      <div className="card" style={{ overflow: 'auto' }}>
        <div style={{ padding: '20px 24px 12px', borderBottom: '1px solid rgba(255,255,255,0.06)' }}>
          <h3 style={{ margin: 0, display: 'flex', alignItems: 'center', gap: '8px', fontSize: '1rem' }}>
            <FiStar size={18} color="#f59e0b" /> Đánh giá từ khách hàng ({totalReviews})
          </h3>
        </div>

        {/* Rating Summary */}
        {totalReviews > 0 && (
          <div style={{
            padding: '20px 24px', borderBottom: '1px solid rgba(255,255,255,0.06)',
            display: 'flex', alignItems: 'center', gap: '24px',
          }}>
            <div style={{ textAlign: 'center' }}>
              <div style={{ fontSize: '2.4rem', fontWeight: '800', color: '#f59e0b' }}>
                {avgRating.toFixed(1)}
              </div>
              <div style={{ color: '#f59e0b', fontSize: '1.1rem', letterSpacing: '2px' }}>
                {'★'.repeat(Math.round(avgRating))}{'☆'.repeat(5 - Math.round(avgRating))}
              </div>
              <div style={{ color: 'var(--text-muted)', fontSize: '0.8rem', marginTop: '4px' }}>
                {totalReviews} đánh giá
              </div>
            </div>
            <div style={{ flex: 1, display: 'flex', flexDirection: 'column', gap: '4px' }}>
              {[5, 4, 3, 2, 1].map(star => {
                const count = (reviews.rating.distribution || {})[star] || 0;
                const pct = totalReviews > 0 ? (count / totalReviews) * 100 : 0;
                return (
                  <div key={star} style={{ display: 'flex', alignItems: 'center', gap: '8px', fontSize: '0.82rem' }}>
                    <span style={{ width: '30px', textAlign: 'right', color: 'var(--text-muted)' }}>{star}★</span>
                    <div style={{
                      flex: 1, height: '8px', borderRadius: '4px',
                      background: 'rgba(255,255,255,0.06)',
                    }}>
                      <div style={{
                        width: `${pct}%`, height: '100%', borderRadius: '4px',
                        background: 'linear-gradient(90deg, #f59e0b, #f97316)',
                        transition: 'width 0.4s ease',
                      }} />
                    </div>
                    <span style={{ width: '28px', color: 'var(--text-muted)' }}>{count}</span>
                  </div>
                );
              })}
            </div>
          </div>
        )}

        {/* Review List */}
        <div style={{ padding: '0 24px' }}>
          {(reviews.reviews || []).length > 0 ? (
            (reviews.reviews || []).map((rev, idx) => (
              <div key={rev.id ?? idx} style={{
                padding: '16px 0',
                borderBottom: idx < reviews.reviews.length - 1 ? '1px solid rgba(255,255,255,0.06)' : 'none',
              }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: '6px' }}>
                  <div>
                    <strong style={{ fontSize: '0.92rem' }}>{rev.customer_name || 'Ẩn danh'}</strong>
                    <span style={{ color: 'var(--text-muted)', fontSize: '0.78rem', marginLeft: '10px' }}>
                      KH #{rev.customer_id}
                    </span>
                  </div>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                    <span style={{ color: '#f59e0b', fontSize: '0.95rem' }}>
                      {'★'.repeat(rev.rating || 0)}{'☆'.repeat(5 - (rev.rating || 0))}
                    </span>
                    <span style={{ color: 'var(--text-muted)', fontSize: '0.78rem' }}>
                      {rev.updated_at ? new Date(rev.updated_at).toLocaleDateString('vi-VN') : ''}
                    </span>
                  </div>
                </div>
                {rev.title && <div style={{ fontWeight: '600', marginBottom: '4px', fontSize: '0.9rem' }}>{rev.title}</div>}
                {rev.content && <p style={{ color: 'var(--text-secondary)', margin: 0, fontSize: '0.88rem', lineHeight: '1.6' }}>{rev.content}</p>}
              </div>
            ))
          ) : (
            <div style={{ padding: '32px 0', textAlign: 'center', color: 'var(--text-muted)', fontSize: '0.9rem' }}>
              Chưa có đánh giá nào cho sản phẩm này
            </div>
          )}
        </div>
      </div>

      {/* Timestamps */}
      <div style={{
        marginTop: '20px', padding: '12px 16px', borderRadius: '10px',
        background: 'rgba(255,255,255,0.02)', border: '1px solid rgba(255,255,255,0.04)',
        display: 'flex', gap: '24px', fontSize: '0.82rem', color: 'var(--text-muted)',
      }}>
        <span>Ngày tạo: {new Date(product.created_at).toLocaleString('vi-VN')}</span>
        {product.updated_at && <span>Cập nhật: {new Date(product.updated_at).toLocaleString('vi-VN')}</span>}
      </div>
    </div>
  );
}


/* ── Helper component ────────────────────────────────── */
function InfoRow({ label, value, highlight, valueColor }) {
  // Safety: if value is an object/array, convert to string to avoid React render crash
  const displayValue = (value !== null && typeof value === 'object')
    ? JSON.stringify(value)
    : value;
  return (
    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
      <span style={{ color: 'var(--text-muted)', fontSize: '0.88rem' }}>{label}</span>
      <span style={{
        fontWeight: highlight ? '700' : '600',
        fontSize: highlight ? '1.05rem' : '0.92rem',
        color: valueColor || (highlight ? '#00e58f' : 'var(--text-primary)'),
        maxWidth: '60%', textAlign: 'right',
      }}>{displayValue}</span>
    </div>
  );
}
