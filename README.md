# 📚 BookStore Microservices

Ứng dụng nhà sách trực tuyến xây dựng theo kiến trúc **microservices** với Django REST Framework. Gồm 11 services độc lập, giao tiếp qua HTTP REST API, frontend Bootstrap 5 bằng tiếng Việt.

---

## 🏗️ Kiến trúc hệ thống

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│                           BOOKSTORE MICROSERVICES                               │
│                                                                                 │
│   Browser / Client                                                              │
│        │  HTTP Request                                                          │
│        ▼                                                                        │
│  ┌─────────────────────────────────────────────────────────────────────────┐   │
│  │                    API GATEWAY   :8000                                  │   │
│  │         Django + Bootstrap 5  │  Session Auth  │  Template Rendering   │   │
│  │    Routing · Frontend UI · Inter-service HTTP calls · Session store     │   │
│  └──┬──────────┬──────────┬──────────┬──────────┬──────────┬──────────┬───┘   │
│     │          │          │          │          │          │          │        │
│     ▼          ▼          ▼          ▼          ▼          ▼          ▼        │
│  ┌──────┐  ┌──────┐  ┌──────┐  ┌──────┐  ┌──────┐  ┌──────┐  ┌──────────┐   │
│  │CUST  │  │STAFF │  │BOOK  │  │CART  │  │ORDER │  │PAY   │  │CATALOG   │   │
│  │:8001 │  │:8002 │  │:8004 │  │:8006 │  │:8007 │  │:8008 │  │:8005     │   │
│  └──────┘  └──────┘  └──┬───┘  └──┬───┘  └──┬───┘  └──────┘  └──────────┘   │
│                          │         │          │                                │
│                          │  ┌──────┘          │                               │
│                          ▼  ▼                 ▼                               │
│                       ┌──────┐           ┌──────────┐  ┌───────────────────┐  │
│                       │SHIP  │           │COMMENT & │  │RECOMMENDER        │  │
│                       │:8009 │           │RATE :8010│  │:8011              │  │
│                       └──────┘           └──────────┘  └───────────────────┘  │
│                                                                                │
│  ─────────────────────────── Data Layer ──────────────────────────────────    │
│   SQLite (gateway)      MySQL per-service (bookstore_*)                        │
└────────────────────────────────────────────────────────────────────────────────┘
```

### 🔄 Luồng giao tiếp giữa các services

```
Đặt hàng (Checkout POST):
  api-gateway
      ├─► cart-service        GET  /api/carts/{id}/summary/       (lấy giỏ hàng)
      ├─► ship-service        GET  /api/shipping-methods/         (lấy phí ship)
      ├─► order-service       POST /api/orders/                   (tạo đơn hàng)
      │       ├─► cart-service     GET  /api/carts/{id}/summary/  (tính tổng)
      │       ├─► ship-service     POST /api/shipments/           (tạo vận đơn)
      │       ├─► book-service     POST /api/books/{id}/decrease-stock/ (giảm tồn)
      │       └─► cart-service     DELETE /api/carts/{id}/        (xóa giỏ hàng)
      └─► recommender-service POST /api/recommendations/record-purchase/

Đăng ký (Register POST):
  api-gateway
      └─► customer-service   POST /api/customers/
              └─► cart-service POST /api/carts/                   (tạo giỏ trống)

Huỷ đơn (Cancel DELETE):
  api-gateway
      └─► order-service      DELETE /api/orders/{id}/
              └─► book-service POST /api/books/{id}/increase-stock/ (hoàn tồn kho)
```

```

---

## 🔢 Danh sách Services & Cổng

| Service | Cổng | Công nghệ | Database | Mô tả |
|---------|------|-----------|----------|-------|
| `api-gateway` | **8000** | Django + Bootstrap 5 | SQLite | Frontend UI, điều phối request, quản lý session |
| `customer-service` | 8001 | Django REST | MySQL `bookstore_customers` | Đăng ký, đăng nhập, hồ sơ, địa chỉ khách hàng |
| `staff-service` | 8002 | Django REST | MySQL `bookstore_staff` | Quản lý nhân viên, xác thực nhân viên |
| `book-service` | 8004 | Django REST | MySQL `bookstore_books` | CRUD sách, quản lý tồn kho |
| `catalog-service` | 8005 | Django REST | MySQL `bookstore_catalog` | Danh mục sách, gán/tìm kiếm theo danh mục |
| `cart-service` | 8006 | Django REST | MySQL `bookstore_cart` | Giỏ hàng, tóm tắt đơn hàng kèm tên sách |
| `order-service` | 8007 | Django REST | MySQL `bookstore_orders` | Tạo đơn từ giỏ, quản lý vòng đời đơn hàng |
| `pay-service` | 8008 | Django REST | MySQL `bookstore_payments` | Phương thức thanh toán, lịch sử giao dịch |
| `ship-service` | 8009 | Django REST | MySQL `bookstore_shipments` | Tạo vận đơn, theo dõi trạng thái giao hàng |
| `comment-rate-service` | 8010 | Django REST | MySQL `bookstore_comments` | Đánh giá sao, bình luận sách |
| `recommender-service` | 8011 | Django REST | MySQL `bookstore_recommender` | Gợi ý cá nhân hóa, sách tương tự, sách phổ biến |

---

## 🚀 Khởi chạy

### Yêu cầu
- Python 3.11+
- MySQL 8.0 (đang chạy trên cổng 3306, mật khẩu: `Ta0936896668`)
- Các package trong từng service `requirements.txt`

### Bước 1 — Tạo databases

```bash
mysql -u root -p < create_databases.sql
```

Tạo 10 databases MySQL: `bookstore_books`, `bookstore_catalog`, `bookstore_customers`, `bookstore_orders`, `bookstore_payments`, `bookstore_shipments`, `bookstore_staff`, `bookstore_cart`, `bookstore_comments`, `bookstore_recommender`

### Bước 2 — Cài packages

```bash
# PowerShell — cài cho tất cả services cùng lúc
Get-ChildItem -Directory | ForEach-Object { cd $_; pip install -r requirements.txt -q; cd .. }
```

### Bước 3 — Khởi chạy tất cả services

```bash
python run_all.py
```

Tất cả 11 services khởi động song song, tự động chạy migration khi cần. Output màu sắc phân biệt theo từng service. Nhấn `Ctrl+C` để dừng tất cả.

### Bước 4 — Seed dữ liệu mẫu (chạy 1 lần)

```bash
python seed_data.py
```

Tạo:
- 10 danh mục sách (Programming, Python, Web Development, AI, ...)
- Gán danh mục cho 10 sách mẫu
- 2 phương thức thanh toán: **COD**, **Bank Transfer**
- 3 phương thức vận chuyển: Standard 50.000₫ · Express 100.000₫ · Overnight 300.000₫

---

## 👤 Chức năng Khách hàng

Truy cập: **http://localhost:8000**

### 🔐 Đăng ký / Đăng nhập

| URL | Phương thức | Mô tả |
|-----|-------------|-------|
| `/register/` | GET / POST | Tạo tài khoản mới — tên, email, mật khẩu, SĐT, địa chỉ |
| `/login/` | GET / POST | Đăng nhập bằng email + mật khẩu |
| `/logout/` | GET | Đăng xuất, xóa session |

**Flow đăng ký:**
```
Điền form register
    │
    ▼
api-gateway validate form
    │
    ▼
customer-service  POST /api/customers/
    │  (validate, hash password, lưu DB)
    │
    ├─► cart-service  POST /api/carts/   ← tạo giỏ hàng trống
    │
    └─► Redirect → trang đăng nhập
```

### 👤 Hồ sơ & Địa chỉ

| URL | Phương thức | Mô tả |
|-----|-------------|-------|
| `/profile/` | GET / POST | Xem và cập nhật tên, SĐT |
| `/addresses/create/` | POST | Thêm địa chỉ giao hàng mới |
| `/addresses/{id}/delete/` | POST | Xóa địa chỉ |
| `/addresses/{id}/set-default/` | POST | Đặt làm địa chỉ mặc định |

Mỗi khách hàng có thể lưu nhiều địa chỉ giao hàng với nhãn tuỳ chọn (Nhà, Công ty, ...). Địa chỉ mặc định tự điền vào form checkout.

### 📚 Duyệt Sách

| URL | Mô tả |
|-----|-------|
| `GET /` | Trang chủ — sách nổi bật, gợi ý AI cá nhân hóa, danh mục |
| `GET /books/` | Danh sách tất cả sách |
| `GET /books/?search=python` | Tìm kiếm theo tên / tác giả |
| `GET /books/?category=1` | Lọc theo danh mục |
| `GET /books/{id}/` | Chi tiết sách — mô tả, tồn kho, đánh giá, sách tương tự |

**Trang chi tiết sách bao gồm:**
- Thông tin sách (tên, tác giả, ISBN, giá, tồn kho)
- Điểm đánh giá trung bình + phân bổ sao
- Danh sách bình luận độc giả
- 4 sách tương tự (content-based filtering)
- Nút "Thêm vào giỏ hàng"

### 🛒 Giỏ Hàng

| URL | Mô tả |
|-----|-------|
| `GET /cart/` | Xem giỏ hàng — sản phẩm, số lượng, tổng tiền |
| `POST /cart/add/{book_id}/` | Thêm sách (truyền `quantity`) — trả JSON |
| `POST /cart/update/{item_id}/` | Cập nhật số lượng — trả JSON |
| `POST /cart/remove/{item_id}/` | Xóa sản phẩm — trả JSON |

### 💳 Đặt Hàng & Thanh Toán

| URL | Mô tả |
|-----|-------|
| `GET /checkout/` | Trang thanh toán — địa chỉ, phương thức ship, thanh toán, tóm tắt |
| `POST /checkout/` | Xác nhận đặt hàng |

**Phương thức vận chuyển:**

| Mã | Tên | Thời gian | Phí |
|----|-----|-----------|-----|
| `STANDARD` | Tiêu chuẩn | 5–7 ngày | 50.000₫ |
| `EXPRESS` | Nhanh | 2–3 ngày | 100.000₫ |
| `OVERNIGHT` | Hỏa tốc | 1 ngày | 300.000₫ |

**Phương thức thanh toán:**

| Mã | Tên | Trạng thái đơn khi đặt |
|----|-----|-----------------------|
| `COD` | Thanh toán khi nhận hàng | `PENDING` — nhân viên xử lý thủ công |
| `BANK_TRANSFER` | Chuyển khoản ngân hàng | `PAID` — tự động xác nhận thanh toán |

**Flow đặt hàng:**
```
Khách bấm "Đặt Hàng"
    │
    ▼
api-gateway POST /checkout/
    │
    ▼
order-service POST /api/orders/
    ├─► cart-service   GET  summary       → lấy danh sách sản phẩm + tổng tiền
    ├─► ship-service   GET  methods       → lấy phí vận chuyển
    ├─► Tạo Order (status = PENDING | PAID)
    ├─► ship-service   POST /api/shipments/  → tạo vận đơn, lấy mã SHIP-...
    ├─► book-service   POST decrease-stock   → giảm tồn kho (parallel)
    └─► cart-service   DELETE              → xóa giỏ hàng
    │
    ▼
api-gateway → recommender-service  POST record-purchase
    │
    └─► Redirect đến trang chi tiết đơn hàng
```

### 📦 Quản Lý Đơn Hàng

| URL | Mô tả |
|-----|-------|
| `GET /orders/` | Danh sách tất cả đơn hàng của tôi |
| `GET /orders/{id}/` | Chi tiết đơn hàng — trạng thái, sản phẩm, phí ship, mã tracking |

**Vòng đời đơn hàng:**
```
COD:           PENDING → CONFIRMED → SHIPPED → DELIVERED → PAID
Bank Transfer: PAID    → SHIPPED   → DELIVERED
Huỷ bất kỳ:   (mọi trạng thái trước SHIPPED) → CANCELLED
```

### 🚚 Theo Dõi Vận Chuyển

| URL | Mô tả |
|-----|-------|
| `GET /track/` | Trang nhập mã theo dõi |
| `GET /track/?tracking=ORD-XXXXXXXXXX` | Tra theo mã đơn hàng |
| `GET /track/?tracking=SHIP-XXXXXXXXXXXX` | Tra theo mã vận đơn |

**Trạng thái vận chuyển:**
```
PENDING → PROCESSING → PICKED_UP → IN_TRANSIT → OUT_FOR_DELIVERY → DELIVERED
```

### ⭐ Đánh Giá Sách

| URL | Mô tả |
|-----|-------|
| `POST /books/{id}/review/` | Gửi đánh giá — rating 1–5 sao, tiêu đề, nội dung |

Yêu cầu đăng nhập. Đánh giá hiển thị ngay trên trang chi tiết sách.

---

## 👷 Chức năng Nhân viên (Staff)

Truy cập: **http://localhost:8000/staff/**

### 🔐 Xác thực Nhân viên

| URL | Mô tả |
|-----|-------|
| `GET/POST /staff/` | Trang đăng nhập nhân viên (email + mật khẩu) |
| `GET /staff/logout/` | Đăng xuất |

Tài khoản nhân viên do quản lý tạo qua API:
```bash
curl -X POST http://localhost:8002/api/staff/ \
  -H "Content-Type: application/json" \
  -d '{"name":"Nguyễn Văn A","email":"nva@bookstore.com","password":"mat_khau_123","role":"staff"}'
```

### 📚 Quản Lý Sách

| URL | Mô tả |
|-----|-------|
| `GET /staff/dashboard/` | Dashboard — danh sách toàn bộ sách, tìm kiếm nhanh |
| `GET/POST /staff/books/create/` | Thêm sách mới (tên, tác giả, ISBN, giá, tồn kho, mô tả, danh mục) |
| `GET/POST /staff/books/{id}/edit/` | Chỉnh sửa thông tin sách |
| `POST /staff/books/{id}/delete/` | Xóa sách |

**Flow tạo sách mới:**
```
Nhân viên điền form
    │
    ▼
staff-service POST /api/books/ (tạo record sách)
    │
    ▼
catalog-service POST (gán danh mục nếu có)
    │
    └─► Redirect dashboard
```

### 📋 Quản Lý Đơn Hàng

| URL | Mô tả |
|-----|-------|
| `GET /staff/orders/` | Danh sách tất cả đơn hàng, lọc theo trạng thái |
| `GET /staff/orders/{id}/` | Chi tiết đơn hàng + nút chuyển trạng thái |
| `POST /staff/orders/{id}/` | Cập nhật trạng thái đơn hàng |

**Chuyển trạng thái theo luồng thanh toán:**
```
COD:
  PENDING ──► CONFIRMED ──► SHIPPED ──► DELIVERED ──► PAID
     └──────────────────────────────► CANCELLED (trước khi ship)

Bank Transfer:
  PAID ──► SHIPPED ──► DELIVERED
```

---

## 🔧 API Backends (REST)

Mỗi service có Swagger UI tại `/swagger/`.

### Customer Service — :8001

```
GET    /api/customers/                            # Danh sách khách hàng
POST   /api/customers/                            # Đăng ký (tên, email, password, phone, address)
GET    /api/customers/{id}/                       # Chi tiết khách hàng
PUT    /api/customers/{id}/                       # Cập nhật hồ sơ
POST   /api/login/                                # Đăng nhập → trả thông tin customer
GET    /api/customers/{id}/addresses/             # Danh sách địa chỉ
POST   /api/customers/{id}/addresses/             # Thêm địa chỉ mới
DELETE /api/customers/{id}/addresses/{addr_id}/   # Xóa địa chỉ
POST   /api/customers/{id}/addresses/{addr_id}/set-default/  # Đặt mặc định
```

### Staff Service — :8002

```
GET    /api/staff/             # Danh sách nhân viên
POST   /api/staff/             # Tạo nhân viên mới
GET    /api/staff/{id}/        # Chi tiết nhân viên
PUT    /api/staff/{id}/        # Cập nhật nhân viên
DELETE /api/staff/{id}/        # Xóa nhân viên
POST   /api/staff/login/       # Đăng nhập nhân viên
```

### Book Service — :8004

```
GET    /api/books/                      # Danh sách sách (hỗ trợ ?search= &category=)
POST   /api/books/                      # Tạo sách mới
GET    /api/books/{id}/                 # Chi tiết sách
PUT    /api/books/{id}/                 # Cập nhật sách
DELETE /api/books/{id}/                 # Xóa sách
POST   /api/books/{id}/decrease-stock/  # Giảm tồn kho (số lượng đặt mua)
POST   /api/books/{id}/increase-stock/  # Tăng tồn kho (khi hủy đơn)
```

### Catalog Service — :8005

```
GET    /api/categories/           # Danh sách danh mục
POST   /api/categories/           # Tạo danh mục mới
GET    /api/books/{id}/catalog/   # Danh mục của sách
POST   /api/books/{id}/catalog/   # Gán danh mục cho sách
```

### Cart Service — :8006

```
GET    /api/carts/{customer_id}/                          # Giỏ hàng (chỉ ID)
GET    /api/carts/{customer_id}/summary/                  # Tóm tắt (kèm tên sách, giá)
POST   /api/carts/{customer_id}/items/                    # Thêm sản phẩm
PUT    /api/carts/{customer_id}/items/{item_id}/          # Cập nhật số lượng
DELETE /api/carts/{customer_id}/items/{item_id}/          # Xóa sản phẩm
DELETE /api/carts/{customer_id}/                          # Xóa toàn bộ giỏ
```

### Order Service — :8007

```
GET    /api/orders/                        # Tất cả đơn hàng
POST   /api/orders/                        # Tạo đơn từ giỏ hàng
GET    /api/orders/{id}/                   # Chi tiết đơn hàng
PUT    /api/orders/{id}/                   # Cập nhật trạng thái
DELETE /api/orders/{id}/                   # Hủy đơn (hoàn lại tồn kho)
GET    /api/orders/number/{ORD-XXXX}/      # Tìm theo mã đơn
GET    /api/customers/{id}/orders/         # Đơn hàng của khách hàng
```

Tạo đơn hàng ví dụ:
```bash
curl -X POST http://localhost:8007/api/orders/ \
  -H "Content-Type: application/json" \
  -d '{
    "customer_id": 1,
    "shipping_address": "123 Nguyễn Huệ, Q1, TP.HCM",
    "shipping_method": "STANDARD",
    "payment_method": "COD",
    "recipient_name": "Nguyễn Văn A",
    "recipient_phone": "0901234567",
    "notes": ""
  }'
```

### Pay Service — :8008

```
GET    /api/payment-methods/    # Danh sách phương thức thanh toán
POST   /api/process-payment/    # Xử lý giao dịch
GET    /api/transactions/       # Lịch sử giao dịch
```

### Ship Service — :8009

```
GET    /api/shipping-methods/               # Danh sách phương thức vận chuyển
POST   /api/shipments/                      # Tạo vận đơn
GET    /api/shipments/{id}/                 # Chi tiết vận đơn
POST   /api/shipments/{id}/status/          # Cập nhật trạng thái (kèm location, description)
GET    /api/shipments/tracking/{SHIP-XX}/   # Tra cứu theo mã vận đơn
GET    /api/shipments/order/{order_id}/     # Tra cứu theo order ID
```

Cập nhật trạng thái vận chuyển:
```bash
curl -X POST http://localhost:8009/api/shipments/1/status/ \
  -H "Content-Type: application/json" \
  -d '{"status": "IN_TRANSIT", "location": "Bưu cục Q1", "description": "Đang vận chuyển"}'
```

### Comment & Rate Service — :8010

```
GET    /api/books/{id}/comments/       # Danh sách đánh giá
POST   /api/books/{id}/comments/       # Thêm đánh giá (rating, title, content)
GET    /api/books/{id}/rating-summary/ # Điểm TB + phân bổ 1–5 sao
GET    /api/customers/{id}/comments/   # Đánh giá của khách hàng
```

### Recommender Service — :8011

```
GET    /api/recommendations/customer/{id}/?limit=10   # Gợi ý cá nhân hóa
GET    /api/recommendations/book/{id}/similar/?limit=4 # Sách tương tự (content-based)
GET    /api/recommendations/popular/?limit=6           # Sách phổ biến
POST   /api/recommendations/record-purchase/           # Ghi nhận mua hàng
POST   /api/recommendations/record-view/               # Ghi nhận xem sách
```

---

## 📱 Luồng sử dụng hoàn chỉnh

### Luồng mua hàng — Khách hàng

```
1.  Đăng ký tài khoản       POST /register/
       └─► customer-service tạo account + cart-service tạo giỏ trống

2.  Đăng nhập               POST /login/
       └─► Session lưu customer_id, customer object

3.  Duyệt sách              GET  /books/  hoặc  GET  /?search=&category=

4.  Xem chi tiết sách       GET  /books/{id}/
       └─► recommender-service ghi nhận lượt xem (record-view)

5.  Thêm vào giỏ            POST /cart/add/{id}/  { quantity: 1 }

6.  Xem & chỉnh giỏ         GET  /cart/

7.  Thanh toán              POST /checkout/
       └─► order-service tạo đơn → ship-service tạo vận đơn → book-service giảm tồn

8.  Xem đơn hàng            GET  /orders/{id}/

9.  Theo dõi vận chuyển     GET  /track/?tracking=ORD-XXXXXXXXXXXX

10. Viết đánh giá           POST /books/{id}/review/
```

### Luồng quản lý đơn hàng — Nhân viên

```
1.  Đăng nhập nhân viên     POST /staff/
2.  Xem danh sách đơn       GET  /staff/orders/?status=PENDING
3.  Xem chi tiết đơn        GET  /staff/orders/{id}/
4.  Cập nhật trạng thái     POST /staff/orders/{id}/  { status: CONFIRMED }
       └─► order-service PUT /api/orders/{id}/  { status: "CONFIRMED" }
```

### Luồng cập nhật giao hàng — API / Nhân viên

```
Đơn đặt hàng thành công
    │
    ├─► ship-service tự tạo shipment (status: PENDING)
    │
    ▼
Nhân viên cập nhật từng bước qua API:
    POST :8009/api/shipments/{id}/status/
      {"status":"PROCESSING",       "description":"Đang đóng gói"}
      {"status":"PICKED_UP",        "location":"Kho Q1"}
      {"status":"IN_TRANSIT",       "location":"Bưu cục Q1", "description":"Đang vận chuyển"}
      {"status":"OUT_FOR_DELIVERY", "location":"TP.HCM"}
      {"status":"DELIVERED",        "description":"Giao thành công"}
    │
    ▼
Khách hàng tra cứu:
    GET :8000/track/?tracking=ORD-XXXX   hoặc   ?tracking=SHIP-XXXX
```

### Luồng hệ thống gợi ý — Recommender

```
Khách xem sách      →  record-view (book_id, customer_id)
Khách mua sách      →  record-purchase (customer_id, book_id, order_id)
                               │
                               ▼ (hệ thống học theo thời gian)
Trang chủ           ←  GET /recommendations/customer/{id}/   (collaborative filtering)
Chi tiết sách       ←  GET /recommendations/book/{id}/similar/  (content-based)
Trang chủ           ←  GET /recommendations/popular/            (sách nhiều lượt mua)
```

---

## 🛠️ Công cụ hỗ trợ

| Script | Mô tả |
|--------|-------|
| `python run_all.py` | Khởi động tất cả 11 services song song, tự migrate |
| `python seed_data.py` | Tạo danh mục, phương thức thanh toán & vận chuyển |
| `python sync_schema.py` | Đồng bộ schema DB (ALTER TABLE IF NOT EXISTS) |

### Swagger UI — Tài liệu API

| Service | URL |
|---------|-----|
| Customer | http://localhost:8001/swagger/ |
| Staff | http://localhost:8002/swagger/ |
| Book | http://localhost:8004/swagger/ |
| Catalog | http://localhost:8005/swagger/ |
| Cart | http://localhost:8006/swagger/ |
| Order | http://localhost:8007/swagger/ |
| Pay | http://localhost:8008/swagger/ |
| Ship | http://localhost:8009/swagger/ |
| Comment & Rate | http://localhost:8010/swagger/ |
| Recommender | http://localhost:8011/swagger/ |

---

## 🗄️ Cơ sở dữ liệu

| Service | Database | Engine |
|---------|----------|--------|
| `api-gateway` | `db.sqlite3` | SQLite |
| `customer-service` | `bookstore_customers` | MySQL |
| `staff-service` | `bookstore_staff` | MySQL |
| `book-service` | `bookstore_books` | MySQL |
| `catalog-service` | `bookstore_catalog` | MySQL |
| `cart-service` | `bookstore_cart` | MySQL |
| `order-service` | `bookstore_orders` | MySQL |
| `pay-service` | `bookstore_payments` | MySQL |
| `ship-service` | `bookstore_shipments` | MySQL |
| `comment-rate-service` | `bookstore_comments` | MySQL |
| `recommender-service` | `bookstore_recommender` | MySQL |

**Kết nối MySQL mặc định:** `localhost:3306` · user `root` · password `Ta0936896668`

---

## 🔗 Liên kết nhanh

| | Trang | URL |
|-|-------|-----|
| 🏠 | Trang chủ | http://localhost:8000/ |
| 📚 | Danh sách sách | http://localhost:8000/books/ |
| 🛒 | Giỏ hàng | http://localhost:8000/cart/ |
| 💳 | Thanh toán | http://localhost:8000/checkout/ |
| 📦 | Đơn hàng của tôi | http://localhost:8000/orders/ |
| 🚚 | Theo dõi đơn | http://localhost:8000/track/ |
| 👤 | Hồ sơ cá nhân | http://localhost:8000/profile/ |
| 📝 | Đăng ký | http://localhost:8000/register/ |
| 🔐 | Đăng nhập | http://localhost:8000/login/ |
| 👷 | Cổng nhân viên | http://localhost:8000/staff/ |
