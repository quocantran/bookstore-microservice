4.1 Kiến trúc tổng thể
4.1.1 Mô hình hệ thống
Hệ thống được xây dựng theo kiến trúc Microservices kết hợp Event-Driven Architecture. Các service giao tiếp đồng bộ qua REST API và bất đồng bộ qua Apache Kafka (CDC + Transactional Outbox), đảm bảo tính nhất quán dữ liệu trong môi trường phân tán.

Tổng thể hệ thống gồm 4 tầng chính:

Tầng 1 — Presentation Layer:
  Frontend (React + Vite): Giao diện người dùng SPA, giao tiếp với backend qua API Gateway.

Tầng 2 — API Gateway (Django + Waitress):
  Điểm vào duy nhất (entry point) của hệ thống, chịu trách nhiệm:
  - Định tuyến request đến service tương ứng
  - Xác thực JWT (authentication/authorization)
  - Tổng hợp dữ liệu từ nhiều service (aggregation)
  - Phân quyền theo role: CUSTOMER, STAFF, ADMIN

Tầng 3 — Business Microservices:
  9 service độc lập, mỗi service sở hữu database riêng (Database-per-Service):

  | Service              | Port | Database   | Chức năng                                    |
  |----------------------|------|------------|----------------------------------------------|
  | customer-service     | 8001 | MySQL      | Quản lý tài khoản, hồ sơ khách hàng         |
  | staff-service        | 8002 | MySQL      | Quản lý nhân viên, phân quyền nội bộ         |
  | product-service      | 8003 | MySQL      | Danh mục, sản phẩm đa ngành (Book/Elec/Fashion) |
  | cart-service         | 8004 | PostgreSQL | Giỏ hàng (có outbox cho CDC)                 |
  | order-service        | 8007 | PostgreSQL | Đơn hàng + Outbox event (CDC source chính)   |
  | pay-service          | 8005 | PostgreSQL | Thanh toán COD + Outbox event                |
  | ship-service         | 8006 | PostgreSQL | Vận chuyển, tracking + Outbox event          |
  | comment-rate-service | 8010 | PostgreSQL | Đánh giá, bình luận sản phẩm                |
  | recommender-service  | 8008 | MySQL+Neo4j| AI: Recommendation (LSTM+Graph+RAG) + Chatbot|

Tầng 4 — Infrastructure Layer (Docker):
  | Component      | Vai trò                                                   |
  |----------------|-----------------------------------------------------------|
  | PostgreSQL 16  | CSDL transactional, WAL logical replication cho Debezium   |
  | MySQL 8.0      | CSDL read-heavy (customer, staff, product, recommender)    |
  | Apache Kafka   | Message broker (KRaft mode, không Zookeeper)               |
  | Debezium 2.5   | CDC connector, capture Outbox → publish lên Kafka topics   |
  | Neo4j 5.21     | Knowledge Graph cho product recommendation                 |
  | Kafka UI       | Monitoring: topics, consumer lag, messages (port 8099)     |

4.1.2 Mô hình giao tiếp
Hệ thống sử dụng hai mô hình giao tiếp:

4.1.2.1. Giao tiếp đồng bộ (Synchronous — REST API)
  Client → API Gateway → Service: Mọi request từ frontend đều đi qua Gateway.
  Service-to-Service: Một số flow cần dữ liệu liên service (ví dụ: order-service gọi cart-service lấy giỏ hàng, gọi ship-service lấy phí vận chuyển).
  Timeout ngắn (3s) giữa các service để đảm bảo fail-fast.

4.1.2.2. Giao tiếp bất đồng bộ (Asynchronous — CDC + Kafka)
  Áp dụng cho luồng đặt hàng (Order Saga Choreography):

  Transactional Outbox: Mỗi service ghi event vào bảng outbox cùng transaction với business data, đảm bảo atomicity — không bao giờ mất event.
  Debezium CDC: Theo dõi PostgreSQL WAL (wal_level=logical), phát hiện INSERT vào bảng outbox và publish lên Kafka topic tương ứng (order.events, payment.events, shipping.events).
  Kafka Consumers: Mỗi downstream service subscribe vào topic và xử lý event song song. Idempotent consumer (bảng processed_events) ngăn xử lý trùng lặp.

  | Topic            | Producer (via CDC)   | Consumers                        |
  |------------------|----------------------|----------------------------------|
  | order.events     | order-service        | pay, ship, product, cart         |
  | payment.events   | pay-service          | order-service                    |
  | shipping.events  | ship-service         | order-service                    |

4.1.3 Nguyên tắc thiết kế
4.1.3.1. Database-per-Service (Polyglot Persistence)
  Mỗi service sở hữu database riêng, không chia sẻ schema:
  - MySQL: Cho service read-heavy (product, customer) — tối ưu đọc nhanh
  - PostgreSQL: Cho service transactional (order, pay, ship) — hỗ trợ WAL logical replication cho CDC
  - Neo4j: Cho recommendation — khai thác quan hệ User-Product-Category bằng graph traversal

4.1.3.2. Saga Choreography
  Luồng đơn hàng không dùng orchestrator trung tâm. Mỗi service tự phản ứng theo event nhận được:
  - ORDER_CREATED → pay tạo payment, ship tạo shipment, product giảm stock, cart xóa giỏ
  - ORDER_CANCELLED → product hoàn stock, pay fail payment (compensating transaction)

4.1.3.3. Loose Coupling + Fail-fast
  - Service không gọi database của nhau, chỉ giao tiếp qua API hoặc event
  - Timeout 3s giữa service calls; nếu downstream không phản hồi → fallback hoặc degrade
  - Ví dụ: Gemini LLM unavailable → chatbot dùng dynamic template; product-service down → recommender dùng cached metadata

4.1.3.4. Idempotent Consumer
  Mọi Kafka consumer đều kiểm tra bảng processed_events trước khi xử lý, đảm bảo at-least-once delivery không gây duplicate side effects.

4.1.3.5. Independent Deployment
  Mỗi service có thể deploy, update, restart độc lập mà không ảnh hưởng toàn hệ thống. Hỗ trợ 2 môi trường: local development (run_all.py) và Docker (docker-compose).

4.1.4 Đánh giá kiến trúc
Ưu điểm:
  - Phù hợp hệ thống e-commerce đa ngành hàng với nhiều domain nghiệp vụ
  - Event-driven đảm bảo eventual consistency cho luồng đơn hàng phức tạp
  - Transactional Outbox + CDC tránh split-brain giữa DB commit và Kafka publish
  - Polyglot persistence tối ưu từng loại workload (SQL, Graph, Vector)
  - Dễ tích hợp AI (recommendation, chatbot) như một service độc lập
  - Kafka UI hỗ trợ monitoring event flow trong quá trình phát triển

Thách thức:
  - Quản lý 9 service + infrastructure phức tạp hơn monolithic
  - Debugging distributed transaction đòi hỏi tooling tốt (Kafka UI, structured logging)
  - Eventual consistency yêu cầu thiết kế compensating transaction cẩn thận
  - Infrastructure overhead: Kafka + Debezium + Neo4j tốn tài nguyên khi chạy local
