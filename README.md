# 📚 E-commerce Microservices (BookStore Platform)

Ứng dụng thương mại điện tử đa ngành (khởi điểm là nhà sách trực tuyến) xây dựng theo kiến trúc **Microservices** với Django REST Framework và React/Vite. Gồm 10 backend services độc lập, 1 API Gateway, và 1 Frontend SPA (React), giao tiếp qua HTTP REST API.

---

## 🏗️ Kiến trúc hệ thống

```text
┌─────────────────────────────────────────────────────────────────────────────────┐
│                           E-COMMERCE MICROSERVICES                              │
│                                                                                 │
│   Browser / Client (React SPA)                                                  │
│   http://localhost:3000                                                         │
│        │  HTTP Request (CORS, JWT Token)                                        │
│        ▼                                                                        │
│  ┌─────────────────────────────────────────────────────────────────────────┐   │
│  │                    API GATEWAY   :8000                                  │   │
│  │         Django REST Framework │ Pure REST │ Stateless JWT Auth          │   │
│  │    Routing · Authentication · Inter-service HTTP calls                  │   │
│  └──┬──────────┬──────────┬──────────┬──────────┬──────────┬──────────┬───┘   │
│     │          │          │          │          │          │          │        │
│     ▼          ▼          ▼          ▼          ▼          ▼          ▼        │
│  ┌──────┐  ┌──────┐  ┌───────┐ ┌──────┐  ┌──────┐  ┌──────┐  ┌──────────┐   │
│  │CUST  │  │STAFF │  │PRODUCT│ │CART  │  │ORDER │  │PAY   │  │CATALOG   │   │
│  │:8001 │  │:8002 │  │:8004  │ │:8006 │  │:8007 │  │:8008 │  │:8005     │   │
│  └──────┘  └──────┘  └───┬───┘ └──┬───┘  └──┬───┘  └──────┘  └──────────┘   │
│                          │        │         │                                │
│                          │  ┌─────┘         │                                │
│                          ▼  ▼               ▼                                │
│                       ┌──────┐         ┌──────────┐  ┌───────────────────┐  │
│                       │SHIP  │         │COMMENT & │  │RECOMMENDER        │  │
│                       │:8009 │         │RATE :8010│  │:8011              │  │
│                       └──────┘         └──────────┘  └───────────────────┘  │
│                                                                                │
│  ─────────────────────────── Data Layer ──────────────────────────────────    │
│   SQLite (gateway)      MySQL per-service (bookstore_*) + Connection Pool      │
└────────────────────────────────────────────────────────────────────────────────┘
```

### ⚡ Các cơ chế tối ưu hiệu năng (Giúp tăng tốc thời gian Response)

Để hệ thống đáp ứng nhanh, giảm độ trễ khi xử lý các request phức tạp qua nhiều microservices, dự án áp dụng các kỹ thuật tối ưu sau:

1. **Database Connection Pooling (`CONN_MAX_AGE`)**: 
   - Thay vì tạo mới và đóng kết nối Database trên mỗi HTTP request (gây overhead lớn về mạng và tài nguyên), hệ thống thiết lập `CONN_MAX_AGE = 60` trong cấu hình `DATABASES` của Django cho toàn bộ Microservices.
   - Các kết nối tới cơ sở dữ liệu MySQL được giữ lại trong pool tối đa 60 giây để tái sử dụng cho các request tiếp theo, giúp giảm đáng kể thời gian khởi tạo TCP handshake trong luồng xử lý đồng thời.
2. **Stateless Authentication (Loại bỏ Django Session)**:
   - Hệ thống hoàn toàn **không sử dụng `SessionMiddleware`** của Django.
   - Cơ chế xác thực dùng **JWT (JSON Web Token)**. Gateway chỉ cần dùng `JWT_SECRET_KEY` cấu hình trên RAM để giải mã, kiểm tra signature, verify và xác thực quyền (RBAC) cho request mà **không cần truy vấn Database** để tìm session state. Nhờ đó authentication diễn ra cực kì nhanh chóng, giải quyết bottleneck về I/O ở phía Gateway.
3. **Pure REST API Gateway & Giao diện độc lập (React SPA)**:
   - Tách biệt hoàn toàn phần giao diện sang Frontend React SPA độc lập (trên port 3000).
   - API Gateway không phải gánh tác vụ render HTML (Server-Side Rendering qua Django Templates) rườm rà. Server Gateway nhẹ, tập trung 100% CPU time cho việc routing, parsing JSON và dispatch request xuống các Microservices con.

### 🔄 Luồng giao tiếp giữa các services

```text
Đặt hàng (Checkout POST):
  api-gateway
      ├─► cart-service        GET  /api/carts/{id}/summary/       (lấy giỏ hàng)
      ├─► ship-service        GET  /api/shipping-methods/         (lấy phí ship)
      ├─► order-service       POST /api/orders/                   (tạo đơn hàng)
      │       ├─► cart-service     GET  /api/carts/{id}/summary/  (tính tổng)
      │       ├─► ship-service     POST /api/shipments/           (tạo vận đơn)
      │       ├─► product-service  POST /api/products/{id}/decrease-stock/ (giảm tồn)
      │       └─► cart-service     DELETE /api/carts/{id}/        (xóa giỏ hàng)
      └─► recommender-service POST /api/recommendations/record-purchase/

Đăng ký (Register POST):
  api-gateway
      └─► customer-service   POST /api/customers/
              └─► cart-service POST /api/carts/                   (tạo giỏ trống)

Huỷ đơn (Cancel DELETE):
  api-gateway
      └─► order-service      DELETE /api/orders/{id}/
              └─► product-service POST /api/products/{id}/increase-stock/ (hoàn tồn kho)
```

---

## 🔢 Danh sách Services & Cổng

| Service | Cổng | Công nghệ | Database | Mô tả |
|---------|------|-----------|----------|-------|
| `frontend` | **3000** | React, Vite | Không có | SPA Frontend, giao diện người dùng |
| `api-gateway` | **8000** | Django REST | SQLite | REST Gateway, Stateless JWT Auth, Routing |
| `customer-service` | 8001 | Django REST | MySQL `bookstore_customer` | Đăng ký, đăng nhập, hồ sơ, địa chỉ |
| `staff-service` | 8002 | Django REST | MySQL `bookstore_staff` | Quản lý nhân viên, phân quyền |
| `product-service` | 8004 | Django REST | MySQL `bookstore_book` | Quản lý sản phẩm, tồn kho |
| `catalog-service` | 8005 | Django REST | MySQL `bookstore_catalog` | Danh mục sản phẩm, tìm kiếm |
| `cart-service` | 8006 | Django REST | MySQL `bookstore_cart` | Quản lý giỏ hàng |
| `order-service` | 8007 | Django REST | MySQL `bookstore_order` | Tạo đơn hàng, vòng đời đơn hàng |
| `pay-service` | 8008 | Django REST | MySQL `bookstore_pay` | Thanh toán, lịch sử giao dịch |
| `ship-service` | 8009 | Django REST | MySQL `bookstore_ship` | Tạo vận đơn, trạng thái giao hàng |
| `comment-rate-service`| 8010 | Django REST | MySQL `bookstore_comment_rate` | Đánh giá, bình luận sản phẩm |
| `recommender-service` | 8011 | Django REST | MySQL `bookstore_recommender` | Gợi ý cá nhân hóa AI/ML |

---

## 🚀 Hướng dẫn khởi chạy hệ thống

### Yêu cầu
- Python 3.11+
- Node.js 18+ (cho Frontend)
- MySQL 8.0 (cổng 3306, user `root`, mật khẩu mặc định `123456` hoặc set trong `.env.docker`)
- (Tùy chọn) Docker & Docker Compose

### Cách 1: Chạy toàn bộ qua Docker Compose
Đây là cách nhanh chóng nhất để dựng toàn bộ dự án gồm DB, API Gateway, 10 Microservices và Frontend:
```bash
docker-compose up --build
```

### Cách 2: Chạy trực tiếp qua Local Source Code

**Bước 1 — Tạo cơ sở dữ liệu**
Trong MySQL, tạo các schemas sau: `bookstore_customer`, `bookstore_staff`, `bookstore_book`, `bookstore_catalog`, `bookstore_cart`, `bookstore_order`, `bookstore_pay`, `bookstore_ship`, `bookstore_comment_rate`, `bookstore_recommender`.

**Bước 2 — Cài dependencies và khởi động Backend**
Mở Terminal 1 (PowerShell):
```bash
# Cài đặt thư viện cho tất cả services
Get-ChildItem -Directory | ForEach-Object { if(Test-Path "$_\requirements.txt") { cd $_; pip install -r requirements.txt -q; cd .. } }

# Chạy tất cả 11 backend services song song
python run_all_local.py
```

**Bước 3 — Seed dữ liệu mẫu**
Mở Terminal 2 (khi backend đang chạy):
```bash
python seed_data.py
```

**Bước 4 — Khởi động Frontend React SPA**
Mở Terminal 3:
```bash
cd frontend
npm install
npm run dev
```

---

## 🔗 Các liên kết truy cập chính

| Môi trường | Đường dẫn truy cập |
|------------|--------------------|
| 🏠 **Website Khách hàng** | http://localhost:3000/ |
| 👷 **Cổng nội bộ Staff** | http://localhost:3000/staff/ |
| 🔀 **API Gateway Root** | http://localhost:8000/ |

*(Lưu ý: Mọi thao tác sử dụng của người dùng đều thông qua cổng `3000` của React Frontend, API Gateway cổng `8000` chỉ nhận các truy vấn REST JSON)*

---

## 🔧 API Backends (REST)

*Mỗi service đều tích hợp tự động tạo mô tả API với Swagger UI tại `/swagger/` (vd: `http://localhost:8001/swagger/`)*

### Product Service — :8004
```
GET    /api/products/                      # Lấy danh sách sản phẩm
POST   /api/products/                      # Tạo mới sản phẩm
GET    /api/products/{id}/                 # Xem chi tiết sản phẩm
PUT    /api/products/{id}/                 # Cập nhật thông tin
DELETE /api/products/{id}/                 # Xoá sản phẩm
POST   /api/products/{id}/decrease-stock/  # Trừ tồn kho
POST   /api/products/{id}/increase-stock/  # Cộng lại tồn kho
```

### Order Service — :8007
```
GET    /api/orders/                        # Liệt kê tất cả đơn
POST   /api/orders/                        # Khởi tạo Order (kích hoạt Saga)
GET    /api/orders/{id}/                   # Trạng thái đơn hàng chi tiết
PUT    /api/orders/{id}/                   # Cập nhật Status
DELETE /api/orders/{id}/                   # Huỷ đơn (Trigger trả tồn kho)
GET    /api/customers/{id}/orders/         # Lấy đơn theo user
```

### Recommender Service — :8011
```
GET    /api/recommendations/customer/{id}/?limit=10    # Hybrid Recommendation cho user
GET    /api/recommendations/product/{id}/similar/      # Sản phẩm liên quan (Content-based)
GET    /api/recommendations/popular/                   # Sản phẩm bán chạy (Top Trending)
POST   /api/recommendations/record-purchase/           # Feedback loop (Ghi nhận điểm tương tác mua)
POST   /api/recommendations/record-view/               # Feedback loop (Ghi nhận điểm tương tác xem)
```

## 📱 Luồng hệ thống AI Gợi ý (Recommender)

```text
Khách xem sản phẩm  →  Gửi event record-view (product_id, customer_id)
Khách mua hàng      →  Gửi event record-purchase (customer_id, product_id, order_id)
                               │
                               ▼ (Model học liên tục hành vi)
Trang chủ           ←  GET /recommendations/customer/{id}/       (Gợi ý Collaborative Filtering)
Chi tiết sản phẩm   ←  GET /recommendations/product/{id}/similar/  (Gợi ý Content-based)
Trang chủ           ←  GET /recommendations/popular/             (Sản phẩm nhiều người tương tác nhất)
```
