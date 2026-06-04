# 2.11.3 Luồng gợi ý sản phẩm (Recommendation) - Theo implementation hiện tại

## Điều chỉnh so với mô tả ban đầu
- `GET /api/recommendations/popular/`: **đúng**.
- `GET /api/recommendations/products/{id}/similar/`: **đúng**.
- `GET /api/recommendations/customer/{customer_id}/`: **đúng endpoint**, nhưng **cần JWT** ở gateway (`@require_auth`), và role `CUSTOMER` chỉ được gọi cho chính mình.
- `POST /api/recommendations/record-view/`: **đúng**; có thể gọi không cần auth, nếu có JWT customer thì sẽ ghi thêm `customer_id`.
- Dữ liệu hành vi đúng là đầu vào cho recommendation: `ViewEvent`, `PurchaseEvent`, và `UserBehavior` trong `recommender-service`.

```mermaid
sequenceDiagram
    autonumber
    actor User as Người dùng
    participant Client as Client (React)
    participant Gateway as API Gateway
    participant RecoSvc as Recommender Service
    participant RecoDB as Reco DB (view/purchase/behavior)
    participant ProductSvc as Product Service

    %% A) Popular products
    User->>Client: Mở trang chủ / mục gợi ý
    Client->>Gateway: GET /api/recommendations/popular/?limit&days
    Gateway->>RecoSvc: GET /api/recommendations/popular/?limit&days
    RecoSvc->>RecoDB: Tổng hợp PurchaseEvent + ViewEvent theo thời gian
    RecoDB-->>RecoSvc: product_id + score
    RecoSvc->>ProductSvc: GET /api/products/...(theo top product_id)
    ProductSvc-->>RecoSvc: Product details
    RecoSvc-->>Gateway: {popular_products: [...]}
    Gateway-->>Client: {success: true, popular_products: [...]}

    %% B) Similar products
    User->>Client: Xem chi tiết sản phẩm {id}
    Client->>Gateway: GET /api/recommendations/products/{id}/similar/?limit
    Gateway->>RecoSvc: GET /api/recommendations/products/{id}/similar/?limit
    RecoSvc->>ProductSvc: GET /api/products/{id}/
    ProductSvc-->>RecoSvc: Product info
    RecoSvc->>RecoDB: Lấy PurchaseEvent đồng mua + behavior liên quan
    RecoDB-->>RecoSvc: Candidate product_id
    RecoSvc->>ProductSvc: GET /api/products/...(candidate ids)
    ProductSvc-->>RecoSvc: Product details
    RecoSvc-->>Gateway: {similar_products: [...], ai_scores?: [...]}
    Gateway-->>Client: {success: true, similar_products: [...]}

    %% C) Personalized recommendations
    User->>Client: Mở trang gợi ý cá nhân
    Client->>Gateway: GET /api/recommendations/customer/{customer_id}/?limit + JWT
    Gateway->>Gateway: Validate JWT + role
    alt role=CUSTOMER nhưng customer_id != user_id
        Gateway-->>Client: 403 Permission denied
    else Hợp lệ
        Gateway->>RecoSvc: GET /api/recommendations/customer/{customer_id}/?limit
        RecoSvc->>RecoDB: Đọc PurchaseEvent + UserBehavior gần đây
        RecoDB-->>RecoSvc: Candidate/sequence dữ liệu
        RecoSvc->>ProductSvc: GET /api/products/...(recommended ids)
        ProductSvc-->>RecoSvc: Product details
        RecoSvc-->>Gateway: {recommendations: [...], ai_scores?: [...]}
        Gateway-->>Client: {success: true, recommendations: [...]}
    end

    %% D) Record view event (feedback loop)
    User->>Client: Xem sản phẩm {id}
    Client->>Gateway: POST /api/recommendations/record-view/ {product_id}
    Gateway->>Gateway: Parse JWT tùy chọn (nếu có)
    Gateway->>RecoSvc: POST /api/recommendations/record-view/ {product_id, customer_id?}
    RecoSvc->>RecoDB: Insert ViewEvent
    opt Có customer_id
        RecoSvc->>RecoDB: Insert UserBehavior(action=view)
    end
    RecoSvc-->>Gateway: {success: true}
    Gateway-->>Client: 201 Created
```

