import { useState, useEffect } from 'react';
import { useParams, Link } from 'react-router-dom';
import { productAPI, cartAPI, recommendationAPI } from '../api';
import { useAuth } from '../contexts/AuthContext';
import { useCart } from '../contexts/CartContext';
import toast from 'react-hot-toast';
import { FiShoppingCart, FiStar, FiArrowLeft, FiEdit3 } from 'react-icons/fi';
import ProductCard from '../components/ProductCard';

const EMPTY_FORM = { rating: 5, title: '', content: '' };

export default function ProductDetail() {
  const { id } = useParams();
  const { isAuthenticated, role, user } = useAuth();
  const customerId = user?.user_id ?? user?.id;
  const { cartCount, setCartCount } = useCart();

  const [product,    setProduct]    = useState(null);
  const [reviews,    setReviews]    = useState({ reviews: [], rating: {} });
  const [myReview,   setMyReview]   = useState(null);   // existing review for current user
  const [reviewForm, setReviewForm] = useState(EMPTY_FORM);
  const [quantity,   setQuantity]   = useState(1);
  const [similarProducts, setSimilarProducts] = useState([]);
  const [loading,    setLoading]    = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [imgError,   setImgError]   = useState(false);

  // Derived: is this an update (edit) or a new review?
  const isEditing = myReview != null;

  useEffect(() => {
    setLoading(true);
    Promise.all([
      productAPI.detail(id),
      productAPI.reviews(id).catch(() => ({ data: { reviews: [], rating: {}, my_review: null } })),
    ]).then(([prodRes, revRes]) => {
      setProduct(prodRes.data.product || prodRes.data);

      const data = revRes.data;
      setReviews({ reviews: data.reviews || [], rating: data.rating || {} });

      // Pre-fill form if user already has a review
      if (data.my_review) {
        setMyReview(data.my_review);
        setReviewForm({
          rating:  data.my_review.rating  ?? 5,
          title:   data.my_review.title   ?? '',
          content: data.my_review.content ?? '',
        });
      }
    }).finally(() => setLoading(false));
  }, [id]);

  useEffect(() => {
    recommendationAPI.similar(id, { limit: 4 })
      .then(res => setSimilarProducts(res.data.similar_books || []))
      .catch(() => setSimilarProducts([]));

    if (isAuthenticated && role === 'CUSTOMER') {
      recommendationAPI.recordView(id).catch(() => {});
    }
  }, [id, isAuthenticated, role]);

  const handleAddToCart = async () => {
    if (!isAuthenticated || role !== 'CUSTOMER') {
      toast.error('Vui lòng đăng nhập để mua hàng');
      return;
    }
    try {
      await cartAPI.addItem(product.id, quantity);
      setCartCount(cartCount + quantity);
      toast.success(`Đã thêm ${quantity} sản phẩm vào giỏ hàng!`);
    } catch { toast.error('Thất bại'); }
  };

  const handleReview = async (e) => {
    e.preventDefault();
    if (reviewForm.rating < 1 || reviewForm.rating > 5) {
      toast.error('Vui lòng chọn số sao (1–5)');
      return;
    }
    setSubmitting(true);
    try {
      const res = await productAPI.writeReview(id, reviewForm);
      toast.success(isEditing ? 'Đã cập nhật đánh giá!' : 'Cảm ơn bạn đã đánh giá!');

      // Refresh reviews + update myReview state
      const revRes = await productAPI.reviews(id);
      const data   = revRes.data;
      setReviews({ reviews: data.reviews || [], rating: data.rating || {} });
      if (data.my_review) {
        setMyReview(data.my_review);
        setReviewForm({
          rating:  data.my_review.rating  ?? 5,
          title:   data.my_review.title   ?? '',
          content: data.my_review.content ?? '',
        });
      }
    } catch {
      toast.error('Gửi đánh giá thất bại');
    } finally {
      setSubmitting(false);
    }
  };

  if (loading) return <div className="loading-spinner"><div className="spinner"></div></div>;
  if (!product) return <div className="container"><div className="empty-state"><p>Sản phẩm không tồn tại</p></div></div>;

  const domain = product.domain || 'BOOK';
  const detail = product.book_detail || product.electronics_detail || product.fashion_detail || {};
  const price  = Number(product.price || 0);
  const avgRating   = reviews.rating.average_rating ?? 0;
  const totalReviews = reviews.rating.total_reviews ?? 0;

  const StarPicker = () => (
    <div style={{ display: 'flex', gap: '6px', alignItems: 'center' }}>
      {[1, 2, 3, 4, 5].map(star => (
        <button
          key={star}
          type="button"
          onClick={() => setReviewForm(f => ({ ...f, rating: star }))}
          title={`${star} sao`}
          style={{
            background: 'none', border: 'none', cursor: 'pointer',
            fontSize: '1.8rem', lineHeight: 1, padding: '2px',
            color: star <= reviewForm.rating ? '#f59e0b' : '#d1d5db',
            transition: 'color 0.15s',
          }}
        >
          ★
        </button>
      ))}
      <span style={{ marginLeft: '8px', fontSize: '0.9rem', color: 'var(--text-muted)' }}>
        {reviewForm.rating} sao
      </span>
    </div>
  );

  const StarDisplay = ({ value }) => {
    if (value == null) return <span style={{ color: 'var(--text-muted)', fontSize: '0.85rem' }}>–</span>;
    return (
      <span style={{ color: '#f59e0b', fontSize: '1.1rem', letterSpacing: '2px' }}>
        {'★'.repeat(value)}{'☆'.repeat(5 - value)}
      </span>
    );
  };

  return (
    <div className="container" style={{ paddingTop: '32px', paddingBottom: '60px' }}>
      <Link to="/products" style={{ display: 'inline-flex', alignItems: 'center', gap: '6px', marginBottom: '24px', color: 'var(--text-secondary)' }}>
        <FiArrowLeft /> Quay lại
      </Link>

      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '48px' }}>
        {/* Image */}
        <div className="card" style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', minHeight: '400px', fontSize: '6rem' }}>
          {product.image_url && !imgError ? (
            <img src={product.image_url} alt={product.name}
              onError={() => setImgError(true)}
              style={{ width: '100%', height: '100%', objectFit: 'cover', borderRadius: 'var(--radius-md)' }} />
          ) : (
            <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: '8px' }}>
              <span>{domain === 'BOOK' ? '📚' : domain === 'ELECTRONICS' ? '💻' : '👗'}</span>
              {product.image_url && imgError && (
                <span style={{ fontSize: '0.85rem', color: 'var(--text-muted)' }}>Ảnh không tải được</span>
              )}
            </div>
          )}
        </div>

        {/* Info */}
        <div>
          <span className={`badge badge-${domain.toLowerCase()}`} style={{ marginBottom: '12px' }}>{domain}</span>
          <h1 style={{ fontSize: '2rem', fontWeight: '800', marginBottom: '8px' }}>{product.name}</h1>
          <p style={{ color: 'var(--text-muted)', marginBottom: '8px' }}>{product.category_name}</p>

          {/* Rating quick summary */}
          {totalReviews > 0 && (
            <div style={{ display: 'flex', alignItems: 'center', gap: '8px', marginBottom: '16px' }}>
              <span style={{ color: '#f59e0b', fontSize: '1.1rem' }}>{'★'.repeat(Math.round(avgRating))}{'☆'.repeat(5 - Math.round(avgRating))}</span>
              <span style={{ color: 'var(--text-secondary)', fontSize: '0.9rem' }}>{avgRating.toFixed(1)} ({totalReviews} đánh giá)</span>
            </div>
          )}

          <div style={{ fontSize: '2.2rem', fontWeight: '800', color: 'var(--accent-secondary)', marginBottom: '24px' }}>
            {price.toLocaleString('vi-VN')}₫
          </div>

          <p style={{ color: 'var(--text-secondary)', marginBottom: '24px', lineHeight: '1.7' }}>
            {product.description || 'Chưa có mô tả sản phẩm.'}
          </p>

          {/* Domain-specific info */}
          <div style={{ background: 'var(--bg-secondary)', borderRadius: 'var(--radius-md)', padding: '20px', marginBottom: '24px' }}>
            <h3 style={{ fontSize: '0.9rem', marginBottom: '12px', color: 'var(--text-muted)' }}>Thông tin chi tiết</h3>
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '10px', fontSize: '0.88rem' }}>
              <div>Tồn kho: <strong>{product.stock}</strong></div>
              {domain === 'BOOK' && (<>
                <div>Tác giả: <strong>{detail.author}</strong></div>
                <div>NXB: <strong>{detail.publisher}</strong></div>
                <div>ISBN: <strong>{detail.isbn}</strong></div>
              </>)}
              {domain === 'ELECTRONICS' && (<>
                <div>Thương hiệu: <strong>{detail.brand}</strong></div>
                <div>Bảo hành: <strong>{detail.warranty} tháng</strong></div>
                <div>Model: <strong>{detail.model_number}</strong></div>
              </>)}
              {domain === 'FASHION' && (<>
                <div>Size: <strong>{detail.size}</strong></div>
                <div>Màu: <strong>{detail.color}</strong></div>
                <div>Chất liệu: <strong>{detail.material}</strong></div>
              </>)}
            </div>
          </div>

          {/* Add to cart */}
          <div style={{ display: 'flex', gap: '12px', alignItems: 'center', marginBottom: '16px' }}>
            <div className="cart-quantity">
              <button onClick={() => setQuantity(Math.max(1, quantity - 1))}>−</button>
              <span style={{ fontWeight: '600', minWidth: '24px', textAlign: 'center' }}>{quantity}</span>
              <button onClick={() => setQuantity(quantity + 1)}>+</button>
            </div>
            <button className="btn btn-primary btn-lg" style={{ flex: 1 }} onClick={handleAddToCart} disabled={product.stock === 0}>
              <FiShoppingCart /> {product.stock === 0 ? 'Hết hàng' : 'Thêm vào giỏ hàng'}
            </button>
          </div>
        </div>
      </div>

      {/* Reviews Section */}
      <div style={{ marginTop: '60px' }}>
        <h2 className="section-title">Đánh giá sản phẩm</h2>

        {isAuthenticated && role === 'CUSTOMER' && (
          <form onSubmit={handleReview} className="card" style={{ padding: '24px', marginBottom: '24px' }}>
            <h3 style={{ marginBottom: '4px', display: 'flex', alignItems: 'center', gap: '8px' }}>
              {isEditing ? <><FiEdit3 /> Cập nhật đánh giá của bạn</> : 'Viết đánh giá'}
            </h3>
            {isEditing && (
              <p style={{ color: 'var(--text-muted)', fontSize: '0.85rem', marginBottom: '16px' }}>
                Bạn đã đánh giá sản phẩm này. Gửi lại để cập nhật.
              </p>
            )}

            <div className="form-group">
              <label className="form-label">Số sao *</label>
              <StarPicker />
            </div>

            <div className="form-group">
              <input
                type="text"
                className="form-input"
                placeholder="Tiêu đề đánh giá"
                value={reviewForm.title}
                onChange={e => setReviewForm(f => ({ ...f, title: e.target.value }))}
              />
            </div>

            <div className="form-group">
              <textarea
                className="form-input"
                placeholder="Nhận xét của bạn..."
                rows={4}
                value={reviewForm.content}
                onChange={e => setReviewForm(f => ({ ...f, content: e.target.value }))}
                style={{ resize: 'vertical' }}
              />
            </div>

            <button type="submit" className="btn btn-primary" disabled={submitting}>
              {submitting ? 'Đang gửi...' : isEditing ? 'Cập nhật đánh giá' : 'Gửi đánh giá'}
            </button>
          </form>
        )}

        {/* Review list */}
        {(reviews.reviews || []).length > 0 ? (
          <div style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
            {(reviews.reviews || []).map((rev, i) => (
              <div key={rev.id ?? i} className="card card-body">
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: '8px' }}>
                  <div>
                    {/* For current user's review: always show live name from auth context */}
                    <strong>
                      {rev.customer_id === customerId
                        ? (user?.name || rev.customer_name || 'Ẩn danh')
                        : (rev.customer_name || 'Ẩn danh')}
                    </strong>
                    <div style={{ fontSize: '0.8rem', color: 'var(--text-muted)', marginTop: '2px' }}>
                      {rev.updated_at ? new Date(rev.updated_at).toLocaleDateString('vi-VN') : ''}
                    </div>
                  </div>
                  <StarDisplay value={rev.rating} />
                </div>
                {rev.title && <div style={{ fontWeight: '600', marginBottom: '4px' }}>{rev.title}</div>}
                {rev.content && <p style={{ color: 'var(--text-secondary)', margin: 0 }}>{rev.content}</p>}
              </div>
            ))}
          </div>
        ) : (
          <div className="empty-state"><p>Chưa có đánh giá nào cho sản phẩm này</p></div>
        )}
      </div>

      {/* Similar products */}
      <div style={{ marginTop: '60px' }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '24px' }}>
          <h2 className="section-title" style={{ marginBottom: 0 }}>Sản phẩm tương tự</h2>
          <Link to="/products" className="btn btn-secondary btn-sm">Xem thêm</Link>
        </div>

        {similarProducts.length > 0 ? (
          <div className="grid grid-4">
            {similarProducts.map((p) => (
              <ProductCard key={p.id} product={p} />
            ))}
          </div>
        ) : (
          <div className="empty-state" style={{ paddingTop: '12px', paddingBottom: '12px' }}>
            <p>Chưa có sản phẩm tương tự cho mục này.</p>
          </div>
        )}
      </div>
    </div>
  );
}
