## 2.10.4 Thiet ke Database cho tung Service (Cap nhat theo code hien tai)

### Nguyen tac Microservices
- Moi service co database rieng (database-per-service).
- Khong tao foreign key cheo giua cac service vi tach DB theo bounded context.
- Lien ket lien-service bang ID logic va validate qua REST API.
- Schema duoc mo ta theo code thuc te trong models.py + migrations cua tung service.

---

## 1. Tong quan Polyglot Persistence trong he thong

### 1.1 Mapping engine va database

| Service | Engine | Database name | Port service |
|---|---|---|---|
| customer-service | MySQL | bookstore_customer | 8001 |
| staff-service | MySQL | bookstore_staff | 8002 |
| product-service | MySQL | bookstore_book | 8004 |
| cart-service | PostgreSQL | bookstore_cart | 8006 |
| order-service | PostgreSQL | bookstore_order | 8007 |
| pay-service | PostgreSQL | bookstore_pay | 8008 |
| ship-service | PostgreSQL | bookstore_ship | 8009 |
| comment-rate-service | PostgreSQL | bookstore_comment_rate | 8010 |
| recommender-service | MySQL | bookstore_recommender | 8011 |
| api-gateway | SQLite | db.sqlite3 | 8000 |

### 1.2 Luu y ha tang
- MySQL duoc expose local qua host port 3307 -> container 3306.
- PostgreSQL duoc expose local qua host port 5433 -> container 5432.
- Cac service deu cau hinh CONN_MAX_AGE = 60 (DB connection pooling level cua Django).

### 1.3 Ly do chon engine theo tung service

| Service | Engine | Ly do chon |
|---|---|---|
| customer-service | MySQL | Du lieu tai khoan/ho so khach hang co cau truc quan he don gian, CRUD nhieu, de van hanh va phu hop luong auth co ban. |
| staff-service | MySQL | Bai toan nhan su noi bo (staff, role, active) gon nhe, schema on dinh, uu tien su don gian va dong bo voi nhom auth. |
| product-service | MySQL | Du lieu master product, category va detail theo domain co tinh tham chieu ro rang; MySQL dap ung tot truy van danh muc/phan trang va van ho tro cot JSON cho specs. |
| recommender-service | MySQL | Luu event view/purchase dang append log, mo hinh bang don gian, can toc do ghi/đoc on dinh va de ket hop voi cac service MySQL khac. |
| cart-service | PostgreSQL | Du lieu giao dich cart can tinh nhat quan cao khi cap nhat so luong/unique item, PostgreSQL xu ly transaction va concurrency tot. |
| order-service | PostgreSQL | Order la core transaction cua he thong, can ACID manh, rollback ro rang va do tin cay cao cho luong tao/huy/doi trang thai don. |
| pay-service | PostgreSQL | Payment la giao dich nhay cam (1 order-1 payment), can rang buoc unique + transaction chat che de tranh sai lech. |
| ship-service | PostgreSQL | Shipment co luong cap nhat trang thai lien tuc va lich su tracking, can toan ven du lieu theo chuoi su kien van chuyen. |
| comment-rate-service | PostgreSQL | Review can rang buoc unique (1 user/1 product) va tong hop rating; PostgreSQL phu hop truy van tong hop va tinh nhat quan du lieu danh gia. |

---

## 2. Product Service Database (MySQL)

### 2.0 Ly do chon MySQL cho product-service
- Product-service la du lieu master, relation ro rang giua category -> product -> detail table.
- Luong chinh la CRUD, list/filter/phan trang va tim kiem co ban, MySQL xu ly tot va de toi uu.
- Du lieu ky thuat linh hoat van dap ung duoc bang cot JSON (electronics.specs).

### 2.1 Bang va quan he
- categories (self-reference parent_id)
- products (FK -> categories.id)
- books (OneToOne -> products.id)
- electronics (OneToOne -> products.id)
- fashion (OneToOne -> products.id)

### 2.2 DDL tham chieu (MySQL)
```sql
CREATE TABLE categories (
	id BIGINT AUTO_INCREMENT PRIMARY KEY,
	name VARCHAR(100) NOT NULL,
	domain VARCHAR(20) NOT NULL DEFAULT 'BOOK',
	description LONGTEXT NULL,
	is_active BOOLEAN NOT NULL DEFAULT TRUE,
	created_at DATETIME(6) NOT NULL,
	updated_at DATETIME(6) NOT NULL,
	CONSTRAINT fk_categories_parent
		FOREIGN KEY (parent_id) REFERENCES categories(id)
		ON DELETE CASCADE
);

CREATE TABLE products (
	id BIGINT AUTO_INCREMENT PRIMARY KEY,
	name VARCHAR(255) NOT NULL,
	description LONGTEXT NULL,
	price DOUBLE NOT NULL,
	stock INT NOT NULL DEFAULT 0,
	image_url VARCHAR(200) NULL,
	category_id BIGINT NOT NULL,
	is_active BOOLEAN NOT NULL DEFAULT TRUE,
	created_at DATETIME(6) NOT NULL,
	updated_at DATETIME(6) NOT NULL,
	CONSTRAINT fk_products_category
		FOREIGN KEY (category_id) REFERENCES categories(id)
		ON DELETE CASCADE
);

CREATE TABLE books (
	id BIGINT AUTO_INCREMENT PRIMARY KEY,
	product_id BIGINT NOT NULL UNIQUE,
	author VARCHAR(255) NOT NULL,
	publisher VARCHAR(255) NOT NULL DEFAULT '',
	isbn VARCHAR(20) NOT NULL UNIQUE,
	pages INT NULL,
	language VARCHAR(50) NOT NULL DEFAULT 'Vietnamese',
	CONSTRAINT fk_books_product
		FOREIGN KEY (product_id) REFERENCES products(id)
		ON DELETE CASCADE
);

CREATE TABLE electronics (
	id BIGINT AUTO_INCREMENT PRIMARY KEY,
	product_id BIGINT NOT NULL UNIQUE,
	brand VARCHAR(100) NOT NULL,
	warranty INT NOT NULL,
	model_number VARCHAR(100) NOT NULL DEFAULT '',
	specs JSON NULL,
	CONSTRAINT fk_electronics_product
		FOREIGN KEY (product_id) REFERENCES products(id)
		ON DELETE CASCADE
);

CREATE TABLE fashion (
	id BIGINT AUTO_INCREMENT PRIMARY KEY,
	product_id BIGINT NOT NULL UNIQUE,
	size VARCHAR(10) NOT NULL DEFAULT 'M',
	color VARCHAR(50) NOT NULL,
	material VARCHAR(100) NOT NULL DEFAULT '',
	gender VARCHAR(10) NOT NULL DEFAULT 'U',
	CONSTRAINT fk_fashion_product
		FOREIGN KEY (product_id) REFERENCES products(id)
		ON DELETE CASCADE
);
```

### 2.3 Rang buoc nghiep vu chinh
- Domain category: BOOK, ELECTRONICS, FASHION.
- 1 product co toi da 1 dong detail trong bang books hoac electronics hoac fashion.
- isbn unique tren toan bo he thong product-service.

---

## 3. Customer Service Database (MySQL)

### 3.0 Ly do chon MySQL cho customer-service
- Mo hinh customer/address la quan he don gian, schema ro rang, it bien dong.
- Uu tien van hanh nhe, de backup/restore va de ket noi voi luong auth tai gateway.
- Phu hop workload CRUD ho so va validate customer lien-service.

### 3.1 Bang va quan he
- customers
- addresses (FK -> customers.id)

### 3.2 DDL tham chieu (MySQL)
```sql
CREATE TABLE customers (
	id BIGINT AUTO_INCREMENT PRIMARY KEY,
	name VARCHAR(255) NOT NULL,
	email VARCHAR(254) NOT NULL UNIQUE,
	password VARCHAR(255) NOT NULL,
	phone VARCHAR(20) NULL,
	address LONGTEXT NULL,
	created_at DATETIME(6) NOT NULL,
	updated_at DATETIME(6) NOT NULL
);

CREATE TABLE addresses (
	id BIGINT AUTO_INCREMENT PRIMARY KEY,
	customer_id BIGINT NOT NULL,
	label VARCHAR(100) NOT NULL DEFAULT '',
	recipient_name VARCHAR(255) NOT NULL,
	phone VARCHAR(20) NOT NULL,
	address_line LONGTEXT NOT NULL,
	city VARCHAR(100) NOT NULL DEFAULT '',
	is_default BOOLEAN NOT NULL DEFAULT FALSE,
	created_at DATETIME(6) NOT NULL,
	updated_at DATETIME(6) NOT NULL,
	CONSTRAINT fk_addresses_customer
		FOREIGN KEY (customer_id) REFERENCES customers(id)
		ON DELETE CASCADE
);
```

### 3.3 Rang buoc nghiep vu chinh
- email unique (1 email chi thuoc 1 customer).
- 1 customer co nhieu address.
- Service co endpoint set-default, nhung khong co unique partial index ep 1 default o DB level.

---

## 4. Staff Service Database (MySQL)

### 4.0 Ly do chon MySQL cho staff-service
- Bai toan staff account va role-based management khong phuc tap, tap trung CRUD + login.
- MySQL phu hop cho schema on dinh, khoi luong vua phai va de dong bo voi customer-service.

### 4.1 Bang
- staff

### 4.2 DDL tham chieu (MySQL)
```sql
CREATE TABLE staff (
	id BIGINT AUTO_INCREMENT PRIMARY KEY,
	name VARCHAR(255) NOT NULL,
	email VARCHAR(254) NOT NULL UNIQUE,
	password VARCHAR(255) NOT NULL,
	role VARCHAR(20) NOT NULL DEFAULT 'STAFF',
	is_active BOOLEAN NOT NULL DEFAULT TRUE,
	created_at DATETIME(6) NOT NULL
);
```

### 4.3 Rang buoc nghiep vu chinh
- role: STAFF hoac SENIOR_STAFF.
- email unique.

---

## 5. Cart Service Database (PostgreSQL)

### 5.0 Ly do chon PostgreSQL cho cart-service
- Cart co cap nhat dong thoi (them/sua/xoa item), can tinh nhat quan cao de tranh duplicate va sai quantity.
- Unique (cart_id, product_id) va transaction cap nhat gio hang huong loi tu co che ACID cua PostgreSQL.
- Phu hop cho du lieu giao dich ngan han, tan suat ghi cap nhat cao.

### 5.1 Bang va quan he
- carts
- cart_items (FK -> carts.id)

### 5.2 DDL tham chieu (PostgreSQL)
```sql
CREATE TABLE carts (
	id BIGSERIAL PRIMARY KEY,
	customer_id BIGINT NOT NULL UNIQUE,
	created_at TIMESTAMP NOT NULL,
	updated_at TIMESTAMP NOT NULL
);

CREATE TABLE cart_items (
	id BIGSERIAL PRIMARY KEY,
	cart_id BIGINT NOT NULL,
	product_id BIGINT NOT NULL,
	quantity INTEGER NOT NULL DEFAULT 1,
	added_at TIMESTAMP NOT NULL,
	updated_at TIMESTAMP NOT NULL,
	CONSTRAINT fk_cart_items_cart
		FOREIGN KEY (cart_id) REFERENCES carts(id)
		ON DELETE CASCADE,
	CONSTRAINT uq_cart_product UNIQUE (cart_id, product_id)
);
```

### 5.3 Rang buoc nghiep vu chinh
- 1 customer chi co 1 cart (UNIQUE customer_id).
- 1 product chi xuat hien 1 dong trong 1 cart (UNIQUE cart_id + product_id).

---

## 6. Order Service Database (PostgreSQL)

### 6.0 Ly do chon PostgreSQL cho order-service
- Order la tam giao dich cua he thong, yeu cau toan ven manh trong qua trinh tao don + order items.
- Can dam bao nhat quan khi chuyen trang thai don, huy don, va xu ly cac buoc orchestration lien service.
- PostgreSQL phu hop cho transaction nghiep vu phuc tap va do tin cay cao.

### 6.1 Bang va quan he
- orders
- order_items (FK -> orders.id)

### 6.2 DDL tham chieu (PostgreSQL)
```sql
CREATE TABLE orders (
	id BIGSERIAL PRIMARY KEY,
	order_number VARCHAR(50) NOT NULL UNIQUE,
	customer_id BIGINT NOT NULL,
	status VARCHAR(20) NOT NULL DEFAULT 'PENDING',
	total_amount NUMERIC(12,2) NOT NULL DEFAULT 0,
	shipping_address TEXT NOT NULL,
	recipient_name VARCHAR(255) NOT NULL DEFAULT '',
	recipient_phone VARCHAR(20) NOT NULL DEFAULT '',
	shipping_method VARCHAR(50) NOT NULL DEFAULT 'STANDARD',
	shipping_cost NUMERIC(12,2) NOT NULL DEFAULT 0,
	payment_method VARCHAR(50) NOT NULL DEFAULT 'COD',
	tracking_number VARCHAR(50) NOT NULL DEFAULT '',
	notes TEXT NULL,
	created_at TIMESTAMP NOT NULL,
	updated_at TIMESTAMP NOT NULL
);

CREATE TABLE order_items (
	id BIGSERIAL PRIMARY KEY,
	order_id BIGINT NOT NULL,
	product_id BIGINT NOT NULL,
	product_name VARCHAR(255) NOT NULL,
	product_price NUMERIC(10,2) NOT NULL,
	product_image VARCHAR(200) NOT NULL DEFAULT '',
	quantity INTEGER NOT NULL,
	subtotal NUMERIC(12,2) NOT NULL,
	CONSTRAINT fk_order_items_order
		FOREIGN KEY (order_id) REFERENCES orders(id)
		ON DELETE CASCADE
);
```

### 6.3 Rang buoc nghiep vu chinh
- order_number unique (dang ORD-XXXXXXXXXX).
- Trang thai don hien tai trong code:
  - PENDING
  - APPROVED
  - SHIPPING
  - DELIVERED
  - PAID
  - CANCELLED

---

## 7. Pay Service Database (PostgreSQL)

### 7.0 Ly do chon PostgreSQL cho pay-service
- Payment la du lieu nhay cam, can tranh trung lap giao dich va dam bao 1 order chi co 1 payment.
- Rang buoc unique(order_id) + luong confirm/fail can transaction chat che.
- PostgreSQL giup tang do tin cay cho trang thai thanh toan.

### 7.1 Bang
- payments

### 7.2 DDL tham chieu (PostgreSQL)
```sql
CREATE TABLE payments (
	id BIGSERIAL PRIMARY KEY,
	transaction_id VARCHAR(50) NOT NULL UNIQUE,
	order_id BIGINT NOT NULL UNIQUE,
	customer_id BIGINT NOT NULL,
	method VARCHAR(20) NOT NULL DEFAULT 'COD',
	amount NUMERIC(12,2) NOT NULL,
	status VARCHAR(20) NOT NULL DEFAULT 'PENDING',
	paid_at TIMESTAMP NULL,
	created_at TIMESTAMP NOT NULL,
	updated_at TIMESTAMP NOT NULL
);
```

### 7.3 Rang buoc nghiep vu chinh
- 1 order chi co 1 payment (UNIQUE order_id).
- payment status: PENDING, SUCCESS, FAILED.
- method hien tai: COD.

### 7.4 Luu y migration
- Migration 0001 tao them payment_methods va refunds.
- Migration 0002 da xoa 2 bang tren, schema hien hanh chi con bang payments.

---

## 8. Ship Service Database (PostgreSQL)

### 8.0 Ly do chon PostgreSQL cho ship-service
- Shipment co nhieu trang thai va lich su tracking theo thoi gian, can toan ven du lieu theo chuoi su kien.
- Co quan he 1-N ro rang giua shipment va shipment_history, can cap nhat dong bo khi doi trang thai.
- PostgreSQL phu hop cho workload transaction + truy van lich su van don.

### 8.1 Bang va quan he
- app_shippingmethod
- app_shipment (FK nullable -> app_shippingmethod.id)
- app_shipmenthistory (FK -> app_shipment.id)

### 8.2 DDL tham chieu (PostgreSQL)
```sql
CREATE TABLE app_shippingmethod (
	id BIGSERIAL PRIMARY KEY,
	name VARCHAR(100) NOT NULL UNIQUE,
	description TEXT NOT NULL DEFAULT '',
	base_cost NUMERIC(10,2) NOT NULL DEFAULT 0,
	estimated_days INTEGER NOT NULL DEFAULT 3,
	is_active BOOLEAN NOT NULL DEFAULT TRUE,
	created_at TIMESTAMP NOT NULL,
	updated_at TIMESTAMP NOT NULL
);

CREATE TABLE app_shipment (
	id BIGSERIAL PRIMARY KEY,
	tracking_number VARCHAR(50) NOT NULL UNIQUE,
	order_id BIGINT NOT NULL,
	order_number VARCHAR(50) NOT NULL DEFAULT '',
	customer_id BIGINT NOT NULL,
	shipping_method_id BIGINT NULL,
	shipping_address TEXT NOT NULL,
	recipient_name VARCHAR(255) NOT NULL DEFAULT '',
	recipient_phone VARCHAR(20) NOT NULL DEFAULT '',
	status VARCHAR(20) NOT NULL DEFAULT 'PENDING',
	shipping_cost NUMERIC(10,2) NOT NULL DEFAULT 0,
	created_at TIMESTAMP NOT NULL,
	updated_at TIMESTAMP NOT NULL,
	shipped_at TIMESTAMP NULL,
	delivered_at TIMESTAMP NULL,
	estimated_delivery TIMESTAMP NULL,
	CONSTRAINT fk_shipment_method
		FOREIGN KEY (shipping_method_id) REFERENCES app_shippingmethod(id)
		ON DELETE SET NULL
);

CREATE TABLE app_shipmenthistory (
	id BIGSERIAL PRIMARY KEY,
	shipment_id BIGINT NOT NULL,
	status VARCHAR(20) NOT NULL,
	location VARCHAR(255) NOT NULL DEFAULT '',
	description TEXT NOT NULL DEFAULT '',
	created_at TIMESTAMP NOT NULL,
	CONSTRAINT fk_shipmenthistory_shipment
		FOREIGN KEY (shipment_id) REFERENCES app_shipment(id)
		ON DELETE CASCADE
);
```

### 8.3 Rang buoc nghiep vu chinh
- tracking_number unique (dang SHIP-XXXXXXXXXXXX).
- shipment status hien tai:
  - PENDING, PROCESSING, PICKED_UP, IN_TRANSIT, OUT_FOR_DELIVERY, DELIVERED, FAILED, RETURNED.

---

## 9. Comment & Rate Service Database (PostgreSQL)

### 9.0 Ly do chon PostgreSQL cho comment-rate-service
- Review can rang buoc nghiem (1 customer/1 product), can tong hop rating chinh xac.
- Du lieu co ghi/cap nhat thuong xuyen (upsert review) va can giu nhat quan cao.
- PostgreSQL manh ve aggregate query va toan ven du lieu danh gia.

### 9.1 Bang
- app_review

### 9.2 DDL tham chieu (PostgreSQL)
```sql
CREATE TABLE app_review (
	id BIGSERIAL PRIMARY KEY,
	product_id BIGINT NOT NULL,
	customer_id BIGINT NOT NULL,
	customer_name VARCHAR(255) NOT NULL DEFAULT '',
	rating INTEGER NOT NULL,
	title VARCHAR(255) NOT NULL DEFAULT '',
	content TEXT NOT NULL DEFAULT '',
	is_verified_purchase BOOLEAN NOT NULL DEFAULT FALSE,
	created_at TIMESTAMP NOT NULL,
	updated_at TIMESTAMP NOT NULL,
	CONSTRAINT uq_review_product_customer UNIQUE (product_id, customer_id),
	CONSTRAINT ck_review_rating_range CHECK (rating >= 1 AND rating <= 5)
);

CREATE INDEX idx_review_product ON app_review(product_id);
CREATE INDEX idx_review_customer ON app_review(customer_id);
```

### 9.3 Rang buoc nghiep vu chinh
- 1 customer chi duoc 1 review cho 1 product (UNIQUE product_id + customer_id).
- rating trong khoang 1-5 (validator tren model; CHECK minh hoa nhu tren).

### 9.4 Luu y migration
- migration 0001 su dung ten cot book_id.
- migration 0002 da rename thanh product_id va update unique constraint.

---

## 10. Recommender Service Database (MySQL)

### 10.0 Ly do chon MySQL cho recommender-service
- Service luu event view/purchase dang log table don gian, workload chu yeu la ghi su kien + doc tong hop.
- Khong yeu cau transaction lien bang qua phuc tap, uu tien su gon nhe va de scale ngang.
- Chon MySQL de dong nhat van hanh voi nhom master data service.

### 10.1 Bang
- purchase_events
- view_events

### 10.2 DDL tham chieu (MySQL)
```sql
CREATE TABLE purchase_events (
	id BIGINT AUTO_INCREMENT PRIMARY KEY,
	customer_id BIGINT NOT NULL,
	product_id BIGINT NOT NULL,
	order_id BIGINT NOT NULL,
	created_at DATETIME(6) NOT NULL
);

CREATE TABLE view_events (
	id BIGINT AUTO_INCREMENT PRIMARY KEY,
	customer_id BIGINT NULL,
	product_id BIGINT NOT NULL,
	created_at DATETIME(6) NOT NULL
);
```

### 10.3 Rang buoc nghiep vu chinh
- Day la event log nen khong dat unique tren (customer_id, product_id, order_id).
- Du lieu dung cho trend + collaborative filtering + personalized recommendation.

---

## 11. API Gateway Database (SQLite)

### 11.1 File DB
- db.sqlite3 (nam trong api-gateway/).

### 11.2 Pham vi su dung
- Chu yeu cho bang he thong Django (admin/contenttypes/auth neu migrate).
- Khong luu du lieu nghiep vu thuong mai (product/order/cart/payment...).

---

## 12. Quan he lien-service (logical, khong FK vat ly)

| Source table.column | Target service/table.column | Kieu quan he |
|---|---|---|
| carts.customer_id | customer-service.customers.id | 1-1 logic |
| cart_items.product_id | product-service.products.id | N-1 logic |
| orders.customer_id | customer-service.customers.id | N-1 logic |
| order_items.product_id | product-service.products.id | N-1 logic |
| payments.order_id | order-service.orders.id | 1-1 logic |
| payments.customer_id | customer-service.customers.id | N-1 logic |
| app_shipment.order_id | order-service.orders.id | 1-1 logic nghiep vu |
| app_shipment.customer_id | customer-service.customers.id | N-1 logic |
| app_review.product_id | product-service.products.id | N-1 logic |
| app_review.customer_id | customer-service.customers.id | N-1 logic |
| purchase_events.order_id | order-service.orders.id | Event log |
| purchase_events.product_id | product-service.products.id | Event log |
| purchase_events.customer_id | customer-service.customers.id | Event log |
| view_events.product_id | product-service.products.id | Event log |
| view_events.customer_id | customer-service.customers.id | Event log |

---

## 13. Tong ket schema hien hanh
- Tong backend services: 10.
- Tong databases: 10 (4 MySQL + 5 PostgreSQL + 1 SQLite).
- Tong domain tables chinh hien hanh: 19.
- Cac service giao tiep qua REST API, khong dung message broker, khong FK cheo DB.