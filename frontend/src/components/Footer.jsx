import { Link } from 'react-router-dom';

export default function Footer() {
  return (
    <footer className="footer">
      <div className="footer-inner">
        <div>
          <div className="footer-brand">🛒 ShopVN</div>
          <p className="footer-text" style={{ marginTop: '8px' }}>
            Sàn thương mại điện tử đa ngành hàng
          </p>
        </div>
        <div style={{ display: 'flex', gap: '24px' }}>
          <Link to="/products?domain=BOOK" className="footer-text" style={{ textDecoration: 'none' }}>📚 Sách</Link>
          <Link to="/products?domain=ELECTRONICS" className="footer-text" style={{ textDecoration: 'none' }}>💻 Điện tử</Link>
          <Link to="/products?domain=FASHION" className="footer-text" style={{ textDecoration: 'none' }}>👗 Thời trang</Link>
        </div>
        <p className="footer-text">© 2026 ShopVN. All rights reserved.</p>
      </div>
    </footer>
  );
}
