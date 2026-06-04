import { useState, useEffect } from 'react';
import { useSearchParams } from 'react-router-dom';
import { productAPI, categoryAPI } from '../api';
import ProductCard from '../components/ProductCard';
import { FiSearch } from 'react-icons/fi';

export default function Products() {
  const [products, setProducts] = useState([]);
  const [categories, setCategories] = useState([]);
  const [loading, setLoading] = useState(true);
  const [searchParams, setSearchParams] = useSearchParams();
  const [search, setSearch] = useState(searchParams.get('search') || '');
  const activeDomain = searchParams.get('domain') || '';
  const activeCategory = searchParams.get('category') || '';

  useEffect(() => {
    setLoading(true);
    const params = {};
    if (activeDomain) params.domain = activeDomain;
    if (activeCategory) params.category = activeCategory;
    if (search) params.search = search;

    productAPI.list(params)
      .then(res => setProducts(res.data.products || res.data || []))
      .catch(() => setProducts([]))
      .finally(() => setLoading(false));
  }, [activeDomain, activeCategory, searchParams]);

  useEffect(() => {
    categoryAPI.list().then(res => setCategories(res.data.categories || [])).catch(() => {});
  }, []);

  const handleSearch = (e) => {
    e.preventDefault();
    const params = new URLSearchParams(searchParams);
    if (search) params.set('search', search);
    else params.delete('search');
    setSearchParams(params);
  };

  const setDomain = (domain) => {
    const params = new URLSearchParams(searchParams);
    if (domain) params.set('domain', domain);
    else params.delete('domain');
    params.delete('category');
    setSearchParams(params);
  };

  return (
    <div className="container">
      <div className="page-header">
        <h1 className="page-title">Sản phẩm</h1>
        <p className="page-subtitle">Khám phá hàng ngàn sản phẩm đa ngành hàng</p>
      </div>

      {/* Search */}
      <form onSubmit={handleSearch} style={{ display: 'flex', gap: '12px', marginBottom: '24px' }}>
        <div style={{ flex: 1, position: 'relative' }}>
          <FiSearch style={{ position: 'absolute', left: '14px', top: '50%', transform: 'translateY(-50%)', color: 'var(--text-muted)' }} />
          <input
            type="text"
            className="form-input"
            placeholder="Tìm kiếm sản phẩm..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            style={{ paddingLeft: '40px' }}
          />
        </div>
        <button type="submit" className="btn btn-primary">Tìm</button>
      </form>

      {/* Domain Tabs */}
      <div className="domain-tabs">
        <button className={`domain-tab ${!activeDomain ? 'active' : ''}`} onClick={() => setDomain('')}>
          Tất cả
        </button>
        <button className={`domain-tab ${activeDomain === 'BOOK' ? 'active' : ''}`} onClick={() => setDomain('BOOK')}>
          📚 Sách
        </button>
        <button className={`domain-tab ${activeDomain === 'ELECTRONICS' ? 'active' : ''}`} onClick={() => setDomain('ELECTRONICS')}>
          💻 Điện tử
        </button>
        <button className={`domain-tab ${activeDomain === 'FASHION' ? 'active' : ''}`} onClick={() => setDomain('FASHION')}>
          👗 Thời trang
        </button>
      </div>

      {/* Products Grid */}
      {loading ? (
        <div className="loading-spinner"><div className="spinner"></div></div>
      ) : (
        <>
          <p style={{ color: 'var(--text-muted)', marginBottom: '20px' }}>
            Hiển thị {products.length} sản phẩm
          </p>
          <div className="grid grid-4">
            {products.map((p, i) => (
              <div key={p.id} className="animate-in" style={{ animationDelay: `${i * 0.03}s` }}>
                <ProductCard product={p} />
              </div>
            ))}
          </div>
          {products.length === 0 && (
            <div className="empty-state">
              <p>Không tìm thấy sản phẩm nào</p>
            </div>
          )}
        </>
      )}
    </div>
  );
}
