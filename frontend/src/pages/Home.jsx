import { useState, useEffect } from 'react';
import { Link } from 'react-router-dom';
import { productAPI, categoryAPI, recommendationAPI } from '../api';
import ProductCard from '../components/ProductCard';
import { FiArrowRight, FiBook, FiMonitor, FiShoppingBag } from 'react-icons/fi';
import { useAuth } from '../contexts/AuthContext';

export default function Home() {
  const [products, setProducts] = useState([]);
  const [categories, setCategories] = useState([]);
  const [recommendations, setRecommendations] = useState([]);
  const { isAuthenticated, role, user, loading: authLoading } = useAuth();
  const customerId = user?.user_id ?? user?.id;

  useEffect(() => {
    productAPI.list().then(res => setProducts(res.data.products || [])).catch(() => {});
    categoryAPI.list().then(res => setCategories(res.data.categories || [])).catch(() => {});
  }, []);

  useEffect(() => {
    // Wait until auth state is fully restored before loading recommendations
    if (authLoading) return;

    let canceled = false;

    const loadRecommendations = async () => {
      try {
        let recRes;
        if (isAuthenticated && role === 'CUSTOMER' && customerId) {
          recRes = await recommendationAPI.customer(customerId, { limit: 8 });
          if (!canceled) setRecommendations(recRes.data.recommendations || []);
        } else {
          recRes = await recommendationAPI.popular({ limit: 8 });
          if (!canceled) setRecommendations(recRes.data.popular_books || []);
        }
      } catch {
        if (!canceled) setRecommendations([]);
      }
    };

    loadRecommendations();
    return () => { canceled = true; };
  }, [authLoading, isAuthenticated, role, customerId]);

  const domains = [
    { key: 'BOOK', label: 'Sách', icon: <FiBook size={32} />, desc: 'Giáo trình, tiểu thuyết, truyện' },
    { key: 'ELECTRONICS', label: 'Điện tử', icon: <FiMonitor size={32} />, desc: 'Mobile, laptop, tủ lạnh' },
    { key: 'FASHION', label: 'Thời trang', icon: <FiShoppingBag size={32} />, desc: 'Áo, quần, giày dép' },
  ];

  return (
    <>
      {/* Hero */}
      <section className="hero">
        <div className="hero-content container">
          <h1>ShopVN E-Commerce</h1>
          <p>Mua sắm đa ngành hàng: Sách, Điện tử, Thời trang với giá tốt nhất</p>
          <Link to="/products" className="btn btn-primary btn-lg">
            Khám phá ngay <FiArrowRight />
          </Link>

          <div className="hero-stats">
            <div className="hero-stat">
              <div className="hero-stat-value">{products.length}+</div>
              <div className="hero-stat-label">Sản phẩm</div>
            </div>
            <div className="hero-stat">
              <div className="hero-stat-value">3</div>
              <div className="hero-stat-label">Ngành hàng</div>
            </div>
            <div className="hero-stat">
              <div className="hero-stat-value">{categories.length}+</div>
              <div className="hero-stat-label">Danh mục</div>
            </div>
          </div>
        </div>
      </section>

      {/* Domain Cards */}
      <section className="section">
        <div className="container">
          <h2 className="section-title">Ngành hàng nổi bật</h2>
          <div className="grid grid-3">
            {domains.map(d => (
              <Link to={`/products?domain=${d.key}`} className="card" key={d.key} style={{ textDecoration: 'none' }}>
                <div className="card-body" style={{ textAlign: 'center', padding: '40px 24px' }}>
                  <div style={{ marginBottom: '16px', color: 'var(--accent-primary)' }}>{d.icon}</div>
                  <h3 style={{ marginBottom: '8px', fontSize: '1.2rem' }}>{d.label}</h3>
                  <p style={{ color: 'var(--text-muted)', fontSize: '0.9rem' }}>{d.desc}</p>
                </div>
              </Link>
            ))}
          </div>
        </div>
      </section>

      {/* Latest Products */}
      <section className="section">
        <div className="container">
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '32px' }}>
            <h2 className="section-title" style={{ marginBottom: 0 }}>Sản phẩm mới</h2>
            <Link to="/products" className="btn btn-secondary btn-sm">Xem tất cả <FiArrowRight /></Link>
          </div>
          <div className="grid grid-4">
            {products.slice(0, 8).map((p, i) => (
              <div key={p.id} className="animate-in" style={{ animationDelay: `${i * 0.05}s` }}>
                <ProductCard product={p} />
              </div>
            ))}
          </div>
          {products.length === 0 && (
            <div className="empty-state">
              <p>Chưa có sản phẩm nào. Hãy thêm sản phẩm từ trang quản lý!</p>
            </div>
          )}
        </div>
      </section>

      {/* Recommendations */}
      <section className="section" style={{ paddingTop: '0' }}>
        <div className="container">
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '32px' }}>
            <h2 className="section-title" style={{ marginBottom: 0 }}>
              {isAuthenticated && role === 'CUSTOMER' ? 'Dành cho bạn' : 'Sản phẩm phổ biến'}
            </h2>
            <Link to="/products" className="btn btn-secondary btn-sm">Xem tất cả <FiArrowRight /></Link>
          </div>

          {recommendations.length > 0 ? (
            <div className="grid grid-4">
              {recommendations.map((p, i) => (
                <div key={p.id} className="animate-in" style={{ animationDelay: `${i * 0.05}s` }}>
                  <ProductCard product={p} />
                </div>
              ))}
            </div>
          ) : (
            <div className="empty-state" style={{ paddingTop: '16px', paddingBottom: '16px' }}>
              <p>Chưa có dữ liệu gợi ý, bạn có thể khám phá thêm sản phẩm để nhận đề xuất tốt hơn.</p>
            </div>
          )}
        </div>
      </section>
    </>
  );
}
