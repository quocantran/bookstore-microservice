# BÁO CÁO THIẾT KẾ HỆ THỐNG
## E-Commerce Microservices Platform
---
## 2.1 Xác định yêu cầu
### 2.1.1 Functional Requirements
- Quản lý sản phẩm đa ngành hàng: **Book** (sách), **Electronics** (điện tử), **Fashion** (thời trang)
- Quản lý danh mục sản phẩm theo domain
- Quản lý tài khoản: Admin (hardcoded), Staff (nhân viên), Customer (khách hàng)
- Giỏ hàng: thêm, cập nhật số lượng, xóa sản phẩm
- Đặt hàng: tạo đơn từ giỏ hàng, theo dõi trạng thái
- Thanh toán COD: xác nhận khi nhận hàng hoặc từ chối
- Giao hàng: tạo vận đơn, theo dõi theo mã tracking
- Đánh giá sản phẩm: **1 review / khách / sản phẩm** — gồm sao (1–5) + tiêu đề + nội dung; tự động pre-fill form nếu đã review trước; cập nhật review cũ khi submit lại
- Gợi ý sản phẩm: popular, similar theo sản phẩm đang xem, và cá nhân hóa theo lịch sử hành vi/mua hàng
- Xác thực JWT: đăng ký, đăng nhập, tự động refresh token
### 2.1.2 Non-functional Requirements
- **Scalability**: mỗi service scale độc lập (Docker Compose)
- **High Availability**: restart tự động, healthcheck MySQL & PostgreSQL
- **Security**: JWT stateless, RBAC (ADMIN / STAFF / CUSTOMER), không dùng Django Session
- **Performance**: Connection Pool (`CONN_MAX_AGE = 60`), HTTP Connection Pool inter-service (`requests.Session + HTTPAdapter`), multi-threaded WSGI (Waitress 8 threads)
- **Maintainability**: mỗi service có Swagger UI (`/swagger/`), source tách biệt
---
## 2.2 Phân rã hệ thống theo DDD
### 2.2.1 Bounded Context
| Bounded Context | Service | Cổng |
|----------------|---------|------|
| Identity / Auth | `customer-service`, `staff-service` | 8001, 8002 |
| Product Context | `product-service` | 8004 |
| Cart Context | `cart-service` | 8006 |
| Order Context | `order-service` | 8007 |
| Payment Context | `pay-service` | 8008 |
| Shipping Context | `ship-service` | 8009 |
| Review Context | `comment-rate-service` | 8010 |
| Recommendation Context | `recommender-service` | 8011 |
| API Gateway | `api-gateway` | 8000 |
| Frontend SPA | `frontend` (React/Vite) | 3000 |
### 2.2.2 Kiến trúc Hybrid Database (Polyglot Persistence)
Hệ thống sử dụng **hai loại database** tùy đặc điểm của từng service:

| Database | Loại | Services sử dụng | Lý do |
|----------|------|-----------------|-------|
| **MySQL** (Docker :3307→:3306) | Relational | `customer-service`, `staff-service`, `product-service`, `recommender-service` | Dữ liệu master + sự kiện recommendation, schema tương đối ổn định |
| **PostgreSQL** (Docker :5433→:5432) | Relational + ACID | `cart-service`, `order-service`, `pay-service`, `ship-service`, `comment-rate-service` | Dữ liệu giao dịch, cần tính nhất quán cao, concurrency tốt |

### 2.2.3 Nguyên tắc thiết kế
- Mỗi Bounded Context = 1 database riêng biệt (không chia sẻ DB)
- Giao tiếp qua **REST API** thuần túy (không dùng message broker)
- API Gateway là điểm vào duy nhất từ Frontend
---
## 2.3 Thiết kế Product Service (`:8004`)
### 2.3.1 Phân loại sản phẩm (Multi-domain)
| Domain | Ngành hàng | Ví dụ |
|--------|-----------|-------|
| `BOOK` | Sách | Giáo trình, tiểu thuyết, khoa học |
| `ELECTRONICS` | Điện tử | Mobile, laptop, tủ lạnh, điều hòa |
| `FASHION` | Thời trang | Áo, quần, phụ kiện |
### 2.3.2 Models
```python
class Category(models.Model):
    name = models.CharField(max_length=100)
    domain = models.CharField(choices=[('BOOK','Book'),('ELECTRONICS','Electronics'),('FASHION','Fashion')])
    description = models.TextField(blank=True)
    parent = models.ForeignKey('self', null=True, blank=True)  # nested categories
    is_active = models.BooleanField(default=True)
class Product(models.Model):
    name = models.CharField(max_length=255)
    description = models.TextField()
    price = models.FloatField()
    stock = models.IntegerField(default=0)
    image_url = models.URLField()
    category = models.ForeignKey(Category, on_delete=models.CASCADE)
    is_active = models.BooleanField(default=True)
# Domain-specific detail tables (OneToOne with Product)
class Book(models.Model):
    product = models.OneToOneField(Product, related_name='book_detail')
    author = models.CharField(max_length=255)
    publisher = models.CharField(max_length=255)
    isbn = models.CharField(max_length=20, unique=True)
    pages = models.IntegerField()
    language = models.CharField(max_length=50)
class Electronics(models.Model):
    product = models.OneToOneField(Product, related_name='electronics_detail')
    brand = models.CharField(max_length=100)
    warranty = models.IntegerField()   # months
    model_number = models.CharField(max_length=100)
    specs = models.JSONField()         # flexible technical specs
class Fashion(models.Model):
    product = models.OneToOneField(Product, related_name='fashion_detail')
    size = models.CharField(choices=['XS','S','M','L','XL','XXL','FREE'])
    color = models.CharField(max_length=50)
    material = models.CharField(max_length=100)
    gender = models.CharField(choices=['M','F','U'])
```
### 2.3.3 Database Tables
| Table | Mô tả |
|-------|-------|
| `categories` | Danh mục đa ngành hàng |
| `products` | Bảng sản phẩm chung |
| `books` | Chi tiết sách (OneToOne → products) |
| `electronics` | Chi tiết điện tử (OneToOne → products) |
| `fashion` | Chi tiết thời trang (OneToOne → products) |
### 2.3.4 API Endpoints
```
GET    /api/products/                       # Danh sách, hỗ trợ ?search=&category=&domain=
POST   /api/products/                       # Tạo sản phẩm (ADMIN/STAFF)
GET    /api/products/{id}/                  # Chi tiết
PUT    /api/products/{id}/                  # Cập nhật (ADMIN/STAFF)
DELETE /api/products/{id}/                  # Xóa (ADMIN/STAFF)
GET    /api/products/{id}/stock/            # Xem tồn kho
PUT    /api/products/{id}/stock/            # Cập nhật tồn kho
GET    /api/products/{id}/validate/         # Validate sản phẩm + tồn kho theo quantity
POST   /api/products/{id}/decrease-stock/   # Giảm tồn kho (gọi bởi order-service)
POST   /api/products/{id}/increase-stock/   # Hoàn tồn kho (khi hủy đơn)
GET    /api/categories/                     # Danh sách danh mục
POST   /api/categories/                     # Tạo danh mục (ADMIN)
GET    /api/categories/{id}/                # Chi tiết danh mục
PUT    /api/categories/{id}/                # Cập nhật (ADMIN)
DELETE /api/categories/{id}/               # Xóa (ADMIN)

# Backward compatibility (BOOK domain)
GET    /api/books/
GET    /api/books/{id}/
GET    /api/books/{id}/stock/
GET    /api/books/{id}/validate/
POST   /api/books/{id}/decrease-stock/
POST   /api/books/{id}/increase-stock/
```
---
## 2.4 Thiết kế User Services
### 2.4.1 Customer Service (`:8001`)
```python
class Customer(models.Model):
    name = models.CharField(max_length=255)
    email = models.EmailField(unique=True)
    password = models.CharField(max_length=255)   # bcrypt hash
    phone = models.CharField(max_length=20)
    address = models.TextField()
class Address(models.Model):
    customer = models.ForeignKey(Customer, related_name='addresses')
    label = models.CharField(max_length=100)       # "Nhà", "Công ty"
    recipient_name = models.CharField(max_length=255)
    phone = models.CharField(max_length=20)
    address_line = models.TextField()
    city = models.CharField(max_length=100)
    is_default = models.BooleanField(default=False)
```
**Database Tables:** `customers`, `addresses`
```
POST /api/customers/                              # Đăng ký
POST /api/login/                                  # Đăng nhập
GET  /api/customers/{id}/                         # Xem hồ sơ
PUT  /api/customers/{id}/                         # Cập nhật
DELETE /api/customers/{id}/                       # Xóa khách hàng
GET  /api/customers/{id}/validate/                # Validate customer (inter-service)
GET  /api/customers/{id}/addresses/               # Danh sách địa chỉ
POST /api/customers/{id}/addresses/               # Thêm địa chỉ
GET  /api/customers/{id}/addresses/{addr_id}/     # Chi tiết địa chỉ
PUT  /api/customers/{id}/addresses/{addr_id}/     # Cập nhật địa chỉ
DELETE /api/customers/{id}/addresses/{addr_id}/   # Xóa địa chỉ
POST /api/customers/{id}/addresses/{addr_id}/set-default/
```
### 2.4.2 Staff Service (`:8002`)
```python
class Staff(models.Model):
    name = models.CharField(max_length=255)
    email = models.EmailField(unique=True)
    password = models.CharField(max_length=255)
    role = models.CharField(choices=['STAFF', 'SENIOR_STAFF'])
    is_active = models.BooleanField(default=True)
```
**Database Table:** `staff`
```
GET    /api/staff/          # Danh sách nhân viên
POST   /api/staff/          # Tạo nhân viên
GET    /api/staff/{id}/     # Chi tiết
PUT    /api/staff/{id}/     # Cập nhật
DELETE /api/staff/{id}/     # Xóa
GET    /api/staff/{id}/validate/   # Validate staff active
POST   /api/login/          # Đăng nhập nhân viên

# Staff proxy product management
POST   /api/products/               # staff_id + payload sản phẩm
PUT    /api/products/{product_id}/  # staff_id + payload cập nhật
DELETE /api/products/{product_id}/?staff_id=
```
### 2.4.3 Phân quyền (RBAC) — thực hiện tại API Gateway
| Role | Quyền |
|------|-------|
| `ADMIN` | Toàn quyền: CRUD sản phẩm, danh mục, xem tất cả khách hàng |
| `STAFF` | Quản lý sản phẩm, cập nhật đơn hàng |
| `CUSTOMER` | Xem sản phẩm, quản lý giỏ hàng, đặt hàng, viết review |
> **Lưu ý:** Tài khoản Admin là hardcoded trong API Gateway (`admin@ecommerce.com / admin123`), không lưu DB.
---
## 2.5 Thiết kế Cart Service (`:8006`)
```python
class Cart(models.Model):
    customer_id = models.IntegerField(unique=True)  # 1 cart / customer
class CartItem(models.Model):
    cart = models.ForeignKey(Cart, related_name='items')
    product_id = models.IntegerField()
    quantity = models.PositiveIntegerField(default=1)
    # unique_together: (cart, product_id)
```
**Database Tables:** `carts`, `cart_items`
```
GET    /api/carts/                                 # Danh sách cart (internal/admin)
GET    /api/carts/{customer_id}/                   # Chi tiết cart theo customer
GET    /api/carts/{customer_id}/summary/             # Lấy giỏ hàng kèm giá (gọi bởi order-service)
POST   /api/carts/{customer_id}/items/               # Thêm sản phẩm
PUT    /api/carts/{customer_id}/items/{item_id}/     # Cập nhật số lượng
DELETE /api/carts/{customer_id}/items/{item_id}/     # Xóa sản phẩm
DELETE /api/carts/{customer_id}/                     # Xóa toàn bộ giỏ (sau khi checkout)
```
---
## 2.6 Thiết kế Order Service (`:8007`)
```python
class Order(models.Model):
    order_number = models.CharField(max_length=50, unique=True)  # ORD-XXXXXXXXXX
    customer_id = models.IntegerField()
    status = models.CharField(choices=['PENDING','APPROVED','SHIPPING','DELIVERED','PAID','CANCELLED'])
    total_amount = models.DecimalField(max_digits=12, decimal_places=2)
    shipping_address = models.TextField()
    recipient_name = models.CharField(max_length=255)
    recipient_phone = models.CharField(max_length=20)
    shipping_method = models.CharField(max_length=50)   # STANDARD / EXPRESS / OVERNIGHT
    shipping_cost = models.DecimalField(max_digits=12, decimal_places=2)
    payment_method = models.CharField(max_length=50)    # COD
    tracking_number = models.CharField(max_length=50)
    notes = models.TextField()
class OrderItem(models.Model):
    order = models.ForeignKey(Order, related_name='items')
    product_id = models.IntegerField()
    product_name = models.CharField(max_length=255)    # snapshot tại thời điểm mua
    product_price = models.DecimalField(max_digits=10, decimal_places=2)
    product_image = models.URLField()
    quantity = models.PositiveIntegerField()
    subtotal = models.DecimalField(max_digits=12, decimal_places=2)
```
**Database Tables:** `orders`, `order_items`
### 2.6.1 Vòng đời đơn hàng
```
PENDING  ──► APPROVED  ──► SHIPPING  ──► DELIVERED  ──► PAID
   └──────────────────────────────────────────────► CANCELLED
```
### 2.6.2 Workflow tạo đơn hàng (Orchestration đồng bộ, Saga-like)
```
POST /api/orders/  ← nhận yêu cầu từ Gateway
  │
  ├─► cart-service     GET  summary      → lấy danh sách sản phẩm + tổng tiền
  ├─► ship-service     GET  methods      → lấy phí vận chuyển
  ├─► Tạo Order + OrderItems (DB Transaction)
  ├─► pay-service      POST /api/payments/ → tạo Payment PENDING
  ├─► ship-service     POST /api/shipments/ → tạo Shipment, lấy SHIP-xxx
  ├─► product-service  POST decrease-stock  → giảm tồn kho (ThreadPoolExecutor)
    ├─► recommender-svc  POST record-purchase → ghi nhận PurchaseEvent theo product_id
  └─► cart-service     DELETE            → xóa giỏ hàng
```
```
GET    /api/orders/                    # Tất cả đơn (filter theo customer_id)
POST   /api/orders/                    # Tạo đơn (orchestration đồng bộ)
GET    /api/orders/{id}/               # Chi tiết đơn
PUT    /api/orders/{id}/               # Cập nhật status (Staff/Admin)
DELETE /api/orders/{id}/               # Hủy đơn, hoàn tồn kho
GET    /api/orders/number/{order_number}/   # Tra cứu theo mã ORD-xxx
GET    /api/customers/{id}/orders/     # Đơn của 1 khách
```
---
## 2.7 Thiết kế Payment Service (`:8008`)
```python
class Payment(models.Model):
    transaction_id = models.CharField(max_length=50, unique=True)  # PAY-XXXXXXXXXX
    order_id = models.IntegerField(unique=True)   # 1 payment / order
    customer_id = models.IntegerField()
    method = models.CharField(choices=['COD'])
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    status = models.CharField(choices=['PENDING', 'SUCCESS', 'FAILED'])
    paid_at = models.DateTimeField(null=True)
```
**Database Table:** `payments`
### 2.7.2 Trạng thái Payment
```
PENDING  ──► SUCCESS  (khách xác nhận COD sau khi giao hàng)
         └─► FAILED   (khách từ chối thanh toán → Order CANCELLED)
```
```
POST /api/payments/                           # Tạo payment PENDING (gọi bởi order-service)
GET  /api/payments/order/{order_id}/          # Lấy payment theo order
PUT  /api/payments/{id}/confirm/              # Khách xác nhận COD → SUCCESS
PUT  /api/payments/{id}/fail/                 # Khách từ chối → FAILED
```
---
## 2.8 Thiết kế Shipping Service (`:8009`)
```python
class ShippingMethod(models.Model):
    name = models.CharField(max_length=100, unique=True)   # STANDARD / EXPRESS / OVERNIGHT
    description = models.TextField()
    base_cost = models.DecimalField(max_digits=10, decimal_places=2)
    estimated_days = models.IntegerField()
    is_active = models.BooleanField(default=True)
class Shipment(models.Model):
    tracking_number = models.CharField(max_length=50, unique=True)  # SHIP-XXXXXXXXXXXX
    order_id = models.IntegerField()
    order_number = models.CharField(max_length=50)
    customer_id = models.IntegerField()
    shipping_method = models.ForeignKey(ShippingMethod)
    shipping_address = models.TextField()
    recipient_name = models.CharField(max_length=255)
    recipient_phone = models.CharField(max_length=20)
    status = models.CharField(choices=['PENDING','PROCESSING','PICKED_UP','IN_TRANSIT',
                                        'OUT_FOR_DELIVERY','DELIVERED','FAILED','RETURNED'])
    shipping_cost = models.DecimalField(max_digits=10, decimal_places=2)
    shipped_at = models.DateTimeField(null=True)
    delivered_at = models.DateTimeField(null=True)
    estimated_delivery = models.DateTimeField(null=True)
class ShipmentHistory(models.Model):
    shipment = models.ForeignKey(Shipment, related_name='history')
    status = models.CharField(max_length=20)
    location = models.CharField(max_length=255)
    description = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
```
**Database Tables:** `app_shippingmethod`, `app_shipment`, `app_shipmenthistory`
### 2.8.2 Trạng thái vận chuyển
```
PENDING → PROCESSING → PICKED_UP → IN_TRANSIT → OUT_FOR_DELIVERY → DELIVERED
```
```
GET  /api/shipping-methods/                # Danh sách phương thức
POST /api/shipping-methods/                # Tạo phương thức ship
GET  /api/shipping-methods/{id}/           # Chi tiết phương thức
PUT  /api/shipping-methods/{id}/           # Cập nhật phương thức
DELETE /api/shipping-methods/{id}/         # Soft delete (is_active=False)

GET  /api/shipments/                       # Danh sách vận đơn (lọc theo customer/order/status)
POST /api/shipments/                       # Tạo vận đơn (gọi bởi order-service)
GET  /api/shipments/{id}/                  # Chi tiết vận đơn
PUT  /api/shipments/{id}/                  # Cập nhật vận đơn
POST /api/shipments/{id}/status/           # Cập nhật trạng thái (staff)
GET  /api/shipments/{id}/history/          # Lịch sử tracking
GET  /api/shipments/tracking/{SHIP-xx}/    # Tra cứu theo tracking number
GET  /api/shipments/order/{order_id}/      # Tra cứu theo order ID
```
---
## 2.9 Thiết kế Comment & Rate Service (`:8010`) — PostgreSQL
```python
class Review(models.Model):
    product_id       = models.IntegerField(db_index=True)   # product_id từ product-service
    customer_id   = models.IntegerField(db_index=True)
    customer_name = models.CharField(max_length=255)
    rating        = models.IntegerField()  # 1–5 sao
    title         = models.CharField(max_length=255, blank=True)
    content       = models.TextField(blank=True)
    is_verified_purchase = models.BooleanField(default=False)
    created_at    = models.DateTimeField(auto_now_add=True)
    updated_at    = models.DateTimeField(auto_now=True)
```
**Database Table:** `app_review` (PostgreSQL)

> **Thiết kế quyết định:** Thay vì 2 bảng riêng `Rating` + `Comment`, hệ thống gộp thành 1 model `Review` duy nhất. Điều này loại bỏ runtime JOIN, đảm bảo tính nhất quán (rating luôn đi kèm comment của cùng 1 người), và đơn giản hóa logic hiển thị.

```
POST /api/reviews/                          # Upsert review (tạo mới hoặc cập nhật)
GET  /api/reviews/?product_id=X             # Danh sách reviews của 1 sản phẩm
GET  /api/reviews/{id}/                     # Chi tiết review
PUT  /api/reviews/{id}/                     # Cập nhật review theo PK
DELETE /api/reviews/{id}/                   # Xóa review theo PK
GET  /api/reviews/my/?product_id=X&customer_id=Y  # Review của user hiện tại (để pre-fill form)
GET  /api/reviews/summary/{product_id}/     # Tổng hợp: điểm TB, phân bổ 1-5 sao, tổng review
GET  /api/reviews/bulk-summary/?product_ids=1,2,3  # Summary nhiều sản phẩm cùng lúc
GET  /api/reviews/customer/{customer_id}/   # Tất cả review của 1 khách hàng
```
---
## 2.10 Thiết kế Recommender Service (`:8011`)
### 2.10.1 Mục tiêu và dữ liệu đầu vào
- Service gợi ý hoạt động trên **product_id**.
- Dữ liệu hành vi được ghi nhận từ:
    - `record-view`: lượt xem sản phẩm (anonymous hoặc customer)
    - `record-purchase`: lượt mua từ order-service sau khi tạo đơn thành công
- Kết hợp 3 tín hiệu:
    - Collaborative filtering theo đồng mua trong cùng `order_id`
    - Content-based theo `category` (và `author` nếu thuộc BOOK domain)
    - Trending theo trọng số mua/xem theo cửa sổ thời gian

### 2.10.2 Models
```python
class ViewEvent(models.Model):
    customer_id = models.IntegerField(null=True, blank=True)
    product_id = models.IntegerField()
    created_at = models.DateTimeField(auto_now_add=True)

class PurchaseEvent(models.Model):
    customer_id = models.IntegerField()
    product_id = models.IntegerField()
    order_id = models.IntegerField()
    created_at = models.DateTimeField(auto_now_add=True)
```

### 2.10.3 Database Tables
| Table | Mô tả |
|-------|-------|
| `view_events` | Log lượt xem sản phẩm |
| `purchase_events` | Log lượt mua sản phẩm |

### 2.10.4 API Endpoints
```
GET  /api/recommendations/customer/{customer_id}/           # Cá nhân hóa theo user
GET  /api/recommendations/products/{product_id}/similar/    # Sản phẩm tương tự
GET  /api/recommendations/popular/                          # Top sản phẩm phổ biến
POST /api/recommendations/record-view/                      # Ghi nhận lượt xem (product_id)
POST /api/recommendations/record-purchase/                  # Ghi nhận lượt mua (product_id, order_id)

# Backward compatibility route
GET  /api/recommendations/book/{product_id}/similar/        # Alias cũ, vẫn trả kết quả theo product_id
```

### 2.10.5 Luồng hoạt động
```
1. Gateway gọi /popular hoặc /customer/{id} hoặc /products/{id}/similar
2. Recommender đọc PurchaseEvent + ViewEvent trong MySQL
3. Recommender gọi product-service để hydrate chi tiết sản phẩm
4. Recommender gọi comment-rate-service /api/reviews/summary/{product_id}/ để lấy rating aggregate khi fallback
5. Trả về danh sách gợi ý dưới dạng product list
```
---
## 2.11 Thiết kế API Gateway (`:8000`)
### 2.11.1 Kiến trúc Gateway
```
React Frontend (port 3000)
      │  HTTP/JSON  Bearer Token
      ▼
API Gateway (port 8000)
  ├── JWT Auth (stateless, không dùng Session)
  ├── RBAC (ADMIN / STAFF / CUSTOMER)
  ├── Request routing → downstream services
  └── HTTP Connection Pool (requests.Session + HTTPAdapter)
            │
            ├── customer-service  :8001
            ├── staff-service     :8002
            ├── product-service   :8004
            ├── cart-service      :8006
            ├── order-service     :8007
            ├── pay-service       :8008
            ├── ship-service      :8009
            ├── comment-rate-svc  :8010
            └── recommender-svc   :8011
```
### 2.11.2 Cơ chế tối ưu hiệu năng
#### 1. Database Connection Pool (`CONN_MAX_AGE = 60`)
Cấu hình trong `DATABASES` của **tất cả 10 backend services** (gồm cả gateway SQLite):
```python
DATABASES = {
    'default': {
        # MySQL services: django.db.backends.mysql
        # PG services:    django.db.backends.postgresql
        'ENGINE': '...',
        'CONN_MAX_AGE': 60,   # giữ kết nối DB tối đa 60s thay vì đóng sau mỗi request
    }
}
```
➜ Giảm overhead TCP handshake khi kết nối DB tại mỗi request.
#### 2. HTTP Connection Pool (Inter-service)
`api-gateway/app/services.py` dùng một **shared `requests.Session`** duy nhất với `HTTPAdapter`:
```python
adapter = HTTPAdapter(
    pool_connections=20,   # số pool (1 per host)
    pool_maxsize=20,       # max connections per pool
    max_retries=Retry(total=0),  # fail fast
)
session.mount('http://', adapter)
_session = _build_session()   # singleton, reuse TCP connections
```
➜ Tái sử dụng TCP connections khi gọi các downstream services.
#### 3. Stateless JWT — Không dùng Django Session
- **Loại bỏ `SessionMiddleware`** khỏi toàn bộ MIDDLEWARE stack của các services.
- Xác thực chỉ qua JWT token trong header `Authorization: Bearer <token>`.
- Gateway chỉ cần giải mã JWT bằng `JWT_SECRET_KEY` trong RAM — **không cần truy vấn DB**.
#### 4. Multi-threaded WSGI Server (Waitress)
```bash
waitress --listen=0.0.0.0:{port} --threads=8 {wsgi_app}
```
➜ Mỗi service xử lý 8 concurrent requests thay vì single-threaded `runserver`.
#### 5. ThreadPoolExecutor — Giảm tồn kho song song
Trong `order-service`, giảm stock nhiều sản phẩm cùng lúc:
```python
with ThreadPoolExecutor(max_workers=10) as executor:
    executor.map(_decrease_stock, cart_data['items'])
```
---
## 2.12 Luồng hệ thống tổng thể
### Luồng đăng ký & đăng nhập
```
1. Khách đăng ký        POST /api/auth/register/
       └─► customer-service tạo account
2. Đăng nhập            POST /api/auth/login/
       └─► customer-service xác thực → Gateway cấp JWT (access + refresh token)
       └─► Token lưu localStorage trên React Frontend
```
### Luồng mua hàng
```
3. Xem sản phẩm         GET  /api/products/  hoặc  /api/products/{id}/
    └─► (optional) POST /api/recommendations/record-view/ để ghi nhận lượt xem
4. Thêm giỏ hàng        POST /api/cart/  { product_id, quantity }
5. Xem giỏ hàng         GET  /api/cart/
6. Chọn ship & thanh toán
7. Đặt hàng             POST /api/orders/
    └─► Orchestration: cart → ship → tạo order → pay → shipment → giảm stock → record-purchase → xóa cart
8. Xem đơn hàng         GET  /api/orders/{id}/
9. Tra cứu vận chuyển   GET  /api/track/?tracking=SHIP-xxx
10. Nhận hàng & xác nhận COD
       └─► PUT /api/payments/{id}/confirm/ → Payment SUCCESS, Order PAID
```
### Luồng recommendation
```
1. Popular feed          GET /api/recommendations/popular/
2. Similar products      GET /api/recommendations/products/{id}/similar/
3. Personalized feed     GET /api/recommendations/customer/{customer_id}/
4. Ghi nhận hành vi      POST /api/recommendations/record-view/
5. Ghi nhận mua hàng     POST /api/recommendations/record-purchase/ (được gọi bởi order-service)
```
### Luồng quản lý đơn hàng (Staff / Admin)
```
1. Đăng nhập staff      POST /api/auth/staff-login/  → JWT role=STAFF
2. Xem danh sách đơn    GET  /api/orders/
3. Duyệt đơn            PUT  /api/orders/{id}/  { status: "APPROVED" }
4. Giao hàng            PUT  /api/orders/{id}/  { status: "SHIPPING" }
5. Xác nhận đã giao     PUT  /api/orders/{id}/  { status: "DELIVERED" }
```
---
## 2.13 Tổng hợp tất cả Entities / Database Tables
| Service | DB Engine | Database | Tables |
|---------|-----------|----------|--------|
| `customer-service` | MySQL | `bookstore_customer` | `customers`, `addresses` |
| `staff-service` | MySQL | `bookstore_staff` | `staff` |
| `product-service` | MySQL | `bookstore_book` | `categories`, `products`, `books`, `electronics`, `fashion` |
| `cart-service` | **PostgreSQL** | `bookstore_cart` | `carts`, `cart_items` |
| `order-service` | **PostgreSQL** | `bookstore_order` | `orders`, `order_items` |
| `pay-service` | **PostgreSQL** | `bookstore_pay` | `payments` |
| `ship-service` | **PostgreSQL** | `bookstore_ship` | `app_shippingmethod`, `app_shipment`, `app_shipmenthistory` |
| `comment-rate-service` | **PostgreSQL** | `bookstore_comment_rate` | `app_review` |
| `recommender-service` | MySQL | `bookstore_recommender` | `view_events`, `purchase_events` |
| `api-gateway` | SQLite | `db.sqlite3` | *(Django admin tables only)* |

**Tổng cộng: 10 backend services (+ frontend) · 10 databases (4 MySQL + 5 PostgreSQL + 1 SQLite) · 19 domain tables**
---
## 2.14 Quan hệ giữa các table/model trong dự án

### 2.14.1 Quan hệ trực tiếp trong từng service (FK/OneToOne)

| Service | Quan hệ | Cardinality | Ghi chú |
|---------|---------|-------------|---------|
| `product-service` | `categories.parent` -> `categories.id` | 1-N (self-reference) | Danh mục cha có nhiều danh mục con |
| `product-service` | `products.category_id` -> `categories.id` | N-1 | Mỗi product thuộc 1 category |
| `product-service` | `books.product_id` -> `products.id` | 1-1 | Thông tin chi tiết cho domain BOOK |
| `product-service` | `electronics.product_id` -> `products.id` | 1-1 | Thông tin chi tiết cho domain ELECTRONICS |
| `product-service` | `fashion.product_id` -> `products.id` | 1-1 | Thông tin chi tiết cho domain FASHION |
| `customer-service` | `addresses.customer_id` -> `customers.id` | N-1 | 1 customer có nhiều địa chỉ |
| `cart-service` | `cart_items.cart_id` -> `carts.id` | N-1 | 1 cart có nhiều item |
| `order-service` | `order_items.order_id` -> `orders.id` | N-1 | 1 order có nhiều order_item |
| `ship-service` | `app_shipment.shipping_method_id` -> `app_shippingmethod.id` | N-1 | Nhiều shipment dùng cùng 1 shipping method |
| `ship-service` | `app_shipmenthistory.shipment_id` -> `app_shipment.id` | N-1 | 1 shipment có nhiều history event |

### 2.14.2 Ràng buộc unique quan trọng (mô phỏng quan hệ 1-1)

| Service | Trường unique | Ý nghĩa quan hệ |
|---------|---------------|-----------------|
| `cart-service` | `carts.customer_id` (unique) | 1 customer chỉ có 1 cart |
| `pay-service` | `payments.order_id` (unique) | 1 order chỉ có 1 payment |
| `comment-rate-service` | `unique_together(product_id, customer_id)` | 1 customer chỉ có 1 review cho 1 sản phẩm |
| `cart-service` | `unique_together(cart_id, product_id)` | 1 sản phẩm chỉ xuất hiện 1 dòng trong 1 cart |

### 2.14.3 Quan hệ logic liên service (không FK vật lý do tách DB)

Do kiến trúc microservices + database riêng theo bounded context, dự án **không tạo FK chéo database**. Thay vào đó các service liên kết bằng ID và validate qua REST API.

| Nguồn dữ liệu | Trường tham chiếu | Đích logic | Cardinality logic |
|---------------|-------------------|------------|-------------------|
| `cart-service.carts` | `customer_id` | `customer-service.customers.id` | 1-1 (theo unique) |
| `cart-service.cart_items` | `product_id` | `product-service.products.id` | N-1 |
| `order-service.orders` | `customer_id` | `customer-service.customers.id` | N-1 |
| `order-service.order_items` | `product_id` | `product-service.products.id` | N-1 |
| `pay-service.payments` | `order_id`, `customer_id` | `order-service.orders.id`, `customer-service.customers.id` | 1-1 với order, N-1 với customer |
| `ship-service.app_shipment` | `order_id`, `customer_id` | `order-service.orders.id`, `customer-service.customers.id` | Thực tế nghiệp vụ 1-1 shipment/order |
| `comment-rate-service.app_review` | `product_id`, `customer_id` | `product-service.products.id`, `customer-service.customers.id` | N-1 (kèm unique theo cặp) |
| `recommender-service.purchase_events` | `order_id`, `product_id`, `customer_id` | `order-service.orders.id`, `product-service.products.id`, `customer-service.customers.id` | Event log N-1 |
| `recommender-service.view_events` | `product_id`, `customer_id` | `product-service.products.id`, `customer-service.customers.id` | Event log N-1 |

### 2.14.4 Mô hình tổng quát (domain relationship)

```text
Customer (customer-service)
    ├─ 1 --- N Address (customer-service)
    ├─ 1 --- 1 Cart (cart-service, logical by unique customer_id)
    │        └─ 1 --- N CartItem (cart-service)
    │                 └─ N --- 1 Product (product-service, by product_id)
    ├─ 1 --- N Order (order-service)
    │        └─ 1 --- N OrderItem (order-service)
    │                 └─ N --- 1 Product (product-service, by product_id)
    ├─ 1 --- N Review (comment-rate-service, by customer_id)
    │                 └─ N --- 1 Product (by product_id)
    └─ 1 --- N ViewEvent/PurchaseEvent (recommender-service)

Order (order-service)
    ├─ 1 --- 1 Payment (pay-service, by unique order_id)
    └─ 1 --- 1 Shipment (ship-service, nghiệp vụ)
                        └─ 1 --- N ShipmentHistory (ship-service)

Product (product-service)
    ├─ N --- 1 Category
    ├─ 1 --- 0..1 Book
    ├─ 1 --- 0..1 Electronics
    └─ 1 --- 0..1 Fashion
```

---
## 2.15 Hướng dẫn khởi chạy
### Cách 1: Docker Compose (khuyến nghị)
```bash
# Cấu hình biến môi trường
cp .env.docker .env
# Build & start toàn bộ hệ thống
docker-compose up --build
```
Truy cập: `http://localhost:3000` (Frontend) · `http://localhost:8000` (API Gateway)
### Cách 2: Local (Development)
**Yêu cầu:** Python 3.11+, Node.js 18+, MySQL 8.0, Docker (cho PostgreSQL)
```bash
# Bước 1: Khởi động PostgreSQL container (transactional services)
docker compose up postgres -d

# Bước 2: Cài dependencies backend
Get-ChildItem -Directory | ForEach-Object {
    if(Test-Path "$_\requirements.txt") { cd $_; pip install -r requirements.txt -q; cd .. }
}
# Bước 3: Khởi động 10 backend services + Frontend (tự động migrate, bao gồm recommender-service :8011)
python run_all.py
# Bước 4: Seed dữ liệu mẫu (chạy 1 lần, khi services đang chạy)
python seed_data.py
```
**Dữ liệu mẫu seed:**
- 9 danh mục (3 BOOK + 3 ELECTRONICS + 3 FASHION)
- 10 sách, 10 sản phẩm điện tử, 10 sản phẩm thời trang
- 1 khách hàng mẫu, 1 nhân viên mẫu
### Swagger UI — Tài liệu API
| Service | URL |
|---------|-----|
| Customer | http://localhost:8001/swagger/ |
| Staff | http://localhost:8002/swagger/ |
| Product | http://localhost:8004/swagger/ |
| Cart | http://localhost:8006/swagger/ |
| Order | http://localhost:8007/swagger/ |
| Pay | http://localhost:8008/swagger/ |
| Ship | http://localhost:8009/swagger/ |
| Comment & Rate | http://localhost:8010/swagger/ |
| Recommender | http://localhost:8011/swagger/ |
