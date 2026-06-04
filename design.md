2.6. Quản lý đơn hàng — Event-Driven Saga Choreography

2.6.1. Vòng đời đơn hàng (Order State Machine)
Đơn hàng được quản lý theo chuỗi trạng thái rõ ràng, chuyển đổi bởi Staff/Admin hoặc tự động bởi Kafka consumer:

PENDING → APPROVED → SHIPPING → DELIVERED → PAID
                                            → CANCELLED (bất kỳ giai đoạn nào trước PAID)

- PENDING: Đơn hàng vừa được tạo, chờ duyệt.
- APPROVED: Đã xác nhận bởi Staff/Admin.
- SHIPPING: Đang vận chuyển.
- DELIVERED: Giao hàng thành công.
- PAID: Thanh toán hoàn tất (COD: sau khi giao hàng, khách xác nhận qua gateway).
- CANCELLED: Hủy bởi user hoặc tự động khi STOCK_DECREASE_FAILED / PAYMENT_FAILED.

2.6.2. Workflow tạo đơn hàng (Transactional Outbox + CDC)
Quá trình tạo đơn hàng kết hợp đồng bộ (lấy dữ liệu) và bất đồng bộ (xử lý downstream) theo mô hình Saga Choreography — không có orchestrator trung tâm, mỗi service tự phản ứng theo event nhận được.

Bước 1 — order-service xử lý request (đồng bộ):
  a. Nhận POST /api/orders/ từ API Gateway (đã xác thực JWT).
  b. Gọi cart-service (GET /summary) lấy danh sách sản phẩm + tổng tiền.
  c. Gọi ship-service (GET /shipping-methods) tính phí vận chuyển.
  d. Trong một transaction.atomic():
     - Tạo Order (status=PENDING) + OrderItems
     - Ghi OutboxEvent ORDER_CREATED vào bảng outbox (cùng transaction)
  e. Return 201 ngay lập tức cho client — không chờ downstream xử lý.

Bước 2 — Debezium CDC capture (tự động):
  - Debezium PostgreSQL connector theo dõi WAL (wal_level=logical).
  - Khi phát hiện INSERT vào bảng outbox, Debezium capture row mới.
  - Outbox EventRouter transform đọc field aggregate_type, route event đến Kafka topic tương ứng (ví dụ: aggregate_type=order → topic order.events).

Bước 3 — Downstream consumers xử lý song song (bất đồng bộ):
  Bốn consumer đều subscribe vào topic order.events, nhận event ORDER_CREATED:

  | Consumer           | Hành động                                                | Outbox Event tiếp theo      |
  |--------------------|-----------------------------------------------------------|-----------------------------|
  | pay-service        | Tạo Payment (status=PENDING)                             | PAYMENT_CREATED             |
  | ship-service       | Tạo Shipment + tracking number (SHIP-xxxx)               | SHIPMENT_CREATED            |
  | product-service    | Giảm stock (select_for_update → atomic)                  | — (MySQL, không produce CDC)|
  | cart-service       | Xóa toàn bộ items trong giỏ hàng của customer            | — (chỉ consume)             |

  Mỗi consumer kiểm tra idempotency qua bảng processed_events trước khi xử lý, đảm bảo at-least-once delivery không gây duplicate.

Bước 4 — Phản hồi ngược về order-service (Saga tiếp tục):
  order-service subscribe vào payment.events và shipping.events:
  - SHIPMENT_CREATED → cập nhật tracking_number trên Order.
  - PAYMENT_PROCESSED → chuyển Order sang PAID (khi user xác nhận COD qua gateway).
  - PAYMENT_FAILED → chuyển Order sang CANCELLED.
  - STOCK_DECREASE_FAILED → chuyển Order sang CANCELLED (compensating action).

2.6.3. Luồng hủy đơn hàng (Compensating Transaction)
  a. User/Staff gọi DELETE /api/orders/{id}/ (chỉ cho phép khi status chưa PAID).
  b. order-service cập nhật status=CANCELLED + ghi OutboxEvent ORDER_CANCELLED.
  c. Debezium CDC capture → publish lên order.events.
  d. Downstream consumers phản ứng:
     - product-service: hoàn tồn kho (stock += quantity cho từng item).
     - pay-service: chuyển Payment sang FAILED nếu đang PENDING.

2.6.4. Cơ chế đảm bảo tin cậy
- Transactional Outbox: Event được ghi cùng transaction với business data, đảm bảo không mất event ngay cả khi Kafka/Debezium tạm thời down.
- Idempotent Consumer: Bảng processed_events (PostgreSQL) hoặc raw SQL (MySQL) ngăn xử lý trùng lặp.
- CDC thay vì Dual Write: Không gọi Kafka producer trực tiếp — Debezium đọc WAL tránh split-brain giữa DB commit và Kafka publish.

2.6.5. Kafka Topics & Consumer Groups

  | Topic             | Producers (via CDC)        | Consumers                               |
  |-------------------|----------------------------|------------------------------------------|
  | order.events      | order-service outbox       | pay, ship, product, cart                 |
  | payment.events    | pay-service outbox         | order-service                            |
  | shipping.events   | ship-service outbox        | order-service                            |

2.6.6. API Endpoints

  | Phương thức | Endpoint                        | Mô tả                                              |
  |-------------|----------------------------------|------------------------------------------------------|
  | GET         | /api/orders/                     | Danh sách đơn hàng (lọc theo customer_id)            |
  | POST        | /api/orders/                     | Tạo đơn hàng (trigger Saga Choreography)             |
  | GET         | /api/orders/{id}/                | Chi tiết đơn hàng                                    |
  | PUT         | /api/orders/{id}/                | Cập nhật trạng thái (Staff/Admin, theo state machine) |
  | DELETE      | /api/orders/{id}/                | Hủy đơn hàng + compensating transaction              |
  | GET         | /api/orders/number/{number}/     | Tra cứu theo mã đơn hàng                            |
  | GET         | /api/customers/{id}/orders/      | Đơn hàng của khách hàng                              |
