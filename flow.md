2.11.2. Luồng đặt hàng (Event-Driven Saga Choreography)
Luồng đặt hàng là nghiệp vụ cốt lõi của hệ thống, được triển khai theo mô hình Saga Choreography kết hợp Transactional Outbox + CDC (Change Data Capture) qua Debezium và Apache Kafka. Quá trình tạo đơn hàng kết hợp hai pha: đồng bộ (thu thập dữ liệu) và bất đồng bộ (xử lý downstream qua event).

Pha đồng bộ (Synchronous — trong request/response):
  Khởi tạo yêu cầu: Người dùng bấm "Đặt hàng" trên giao diện React. Client gửi POST /api/orders/ đến API Gateway, nơi xác thực JWT và chuyển tiếp đến Order Service.
  Thu thập dữ liệu: Order Service gọi Cart Service (GET /summary) lấy danh sách sản phẩm + tổng tiền, và gọi Shipping Service (GET /shipping-methods) lấy phí vận chuyển.
  Ghi nhận đơn hàng + Outbox Event: Trong một transaction.atomic() duy nhất, Order Service:
    - Tạo bản ghi Order (status=PENDING) + OrderItems
    - Ghi OutboxEvent ORDER_CREATED vào bảng outbox (cùng transaction, đảm bảo atomicity)
  Phản hồi ngay: Order Service trả 201 Created cho client — không chờ downstream xử lý.

Pha bất đồng bộ (Asynchronous — CDC + Kafka):
  CDC Capture: Debezium PostgreSQL connector theo dõi WAL, phát hiện INSERT vào bảng outbox. Outbox EventRouter transform route event theo field aggregate_type đến Kafka topic order.events.
  Downstream consumers nhận ORDER_CREATED và xử lý song song:
    - pay-service: Tạo Payment (PENDING) + ghi outbox PAYMENT_CREATED → CDC publish lên payment.events
    - ship-service: Tạo Shipment + tracking number + ghi outbox SHIPMENT_CREATED → CDC publish lên shipping.events
    - product-service: Giảm tồn kho (select_for_update, atomic) cho từng sản phẩm
    - cart-service: Xóa toàn bộ items trong giỏ hàng của customer
  Phản hồi ngược (Saga tiếp tục): order-service consumer nhận event từ payment.events và shipping.events:
    - SHIPMENT_CREATED → cập nhật tracking_number trên Order
    - PAYMENT_PROCESSED → chuyển Order sang PAID (khi user xác nhận COD)
    - PAYMENT_FAILED / STOCK_DECREASE_FAILED → chuyển Order sang CANCELLED

Luồng hủy đơn hàng (Compensating Transaction):
  Khi user/staff hủy đơn, Order Service ghi outbox ORDER_CANCELLED → CDC publish → downstream xử lý:
    - product-service: Hoàn tồn kho (stock += quantity)
    - pay-service: Chuyển Payment sang FAILED nếu đang PENDING

Cơ chế đảm bảo tin cậy: Mọi consumer đều kiểm tra bảng processed_events (idempotency) trước khi xử lý, đảm bảo at-least-once delivery không gây duplicate. Event được ghi cùng transaction với business data (Transactional Outbox), tránh split-brain giữa DB commit và Kafka publish.


```mermaid
sequenceDiagram
    autonumber
    actor KhachHang as Khách hàng
    participant Client as Client (React)
    participant Gateway as API Gateway
    participant OrderService as Order Service
    participant CartService as Cart Service
    participant ShipService as Shipping Service
    participant OrderDB as PostgreSQL (Order)
    participant Outbox as Bảng Outbox
    participant Debezium as Debezium CDC
    participant Kafka as Apache Kafka
    participant PayConsumer as Pay Consumer
    participant ShipConsumer as Ship Consumer
    participant ProductConsumer as Product Consumer
    participant CartConsumer as Cart Consumer

    %% ═══ PHA 1: ĐỒNG BỘ — Thu thập dữ liệu + Ghi Order + Outbox ═══
    rect rgb(230, 245, 255)
    Note over Client, OrderDB: Pha đồng bộ (Synchronous)

    KhachHang->>Client: Bấm "Đặt hàng"
    activate Client
    Client->>Gateway: POST /api/orders/
    activate Gateway
    Gateway->>OrderService: POST /api/orders/
    activate OrderService

    OrderService->>CartService: GET /api/carts/{id}/summary/
    activate CartService
    CartService-->>OrderService: items + total_amount
    deactivate CartService

    OrderService->>ShipService: GET /api/shipping-methods/
    activate ShipService
    ShipService-->>OrderService: phương thức + phí vận chuyển
    deactivate ShipService

    Note over OrderService, Outbox: transaction.atomic()
    OrderService->>OrderDB: INSERT Order (PENDING) + OrderItems
    OrderService->>Outbox: INSERT OutboxEvent (ORDER_CREATED)

    OrderService-->>Gateway: 201 Created (order data)
    deactivate OrderService
    Gateway-->>Client: 201 Created
    deactivate Gateway
    Client-->>KhachHang: Hiển thị "Đặt hàng thành công"
    deactivate Client
    end

    %% ═══ PHA 2: BẤT ĐỒNG BỘ — CDC + Kafka + Saga Choreography ═══
    rect rgb(255, 245, 230)
    Note over Outbox, CartConsumer: Pha bất đồng bộ (Event-Driven Saga)

    Debezium->>Outbox: Đọc WAL (logical replication)
    Outbox-->>Debezium: Phát hiện INSERT mới
    Debezium->>Kafka: Publish ORDER_CREATED → topic order.events
    Note over Debezium: Outbox EventRouter route<br/>theo aggregate_type

    par pay-service consumer
        Kafka->>PayConsumer: ORDER_CREATED
        PayConsumer->>PayConsumer: Tạo Payment (PENDING)<br/>+ ghi outbox PAYMENT_CREATED
    and ship-service consumer
        Kafka->>ShipConsumer: ORDER_CREATED
        ShipConsumer->>ShipConsumer: Tạo Shipment + tracking<br/>+ ghi outbox SHIPMENT_CREATED
    and product-service consumer
        Kafka->>ProductConsumer: ORDER_CREATED
        ProductConsumer->>ProductConsumer: Giảm stock<br/>(select_for_update, atomic)
    and cart-service consumer
        Kafka->>CartConsumer: ORDER_CREATED
        CartConsumer->>CartConsumer: Xóa giỏ hàng customer
    end
    end

    %% ═══ PHA 3: SAGA PHẢN HỒI — Downstream events quay về Order ═══
    rect rgb(230, 255, 230)
    Note over Kafka, OrderService: Saga phản hồi ngược

    Debezium->>Kafka: SHIPMENT_CREATED → shipping.events
    Kafka->>OrderService: SHIPMENT_CREATED
    OrderService->>OrderDB: Cập nhật tracking_number

    Debezium->>Kafka: PAYMENT_CREATED → payment.events
    Note over OrderService: Chờ user xác nhận COD
    end

    %% ═══ PHA 4: XÁC NHẬN / HỦY THANH TOÁN COD ═══
    opt Khách xác nhận thanh toán COD (sau DELIVERED)
        KhachHang->>Client: Bấm "Xác nhận thanh toán"
        Client->>Gateway: PUT /api/payments/{id}/confirm/
        Gateway->>PayConsumer: confirm → status=SUCCESS
        Gateway->>OrderService: PUT /api/orders/{id}/ (PAID)
        OrderService->>OrderDB: Update status → PAID
        Gateway-->>Client: 200 OK
        Client-->>KhachHang: "Đã thanh toán"
    end

    opt Khách hủy thanh toán COD
        KhachHang->>Client: Bấm "Hủy thanh toán"
        Client->>Gateway: PUT /api/payments/{id}/fail/
        Gateway->>PayConsumer: fail → status=FAILED
        Gateway->>OrderService: PUT /api/orders/{id}/ (CANCELLED)
        OrderService->>OrderDB: Update status → CANCELLED
        Gateway-->>Client: 200 OK
        Client-->>KhachHang: "Đã hủy"
    end
```
