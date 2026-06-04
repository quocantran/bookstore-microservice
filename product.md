# 2.11.4 Luồng quản lý đơn hàng (Staff / Admin) - Theo implementation hiện tại

## Điều chỉnh so với mô tả ban đầu
- `POST /api/auth/staff-login/`: **đúng**. Gateway trả JWT role `STAFF` (hoặc `ADMIN` cho tài khoản admin hardcoded).
- `GET /api/orders/`: **đúng**, yêu cầu JWT. Nếu role `STAFF/ADMIN` thì gateway lấy toàn bộ đơn.
- `PUT /api/orders/{id}/` với `APPROVED`, `SHIPPING`, `DELIVERED`: **đúng**.
- Trạng thái chạy thực tế theo transition:
  - `PENDING -> APPROVED|CANCELLED`
  - `APPROVED -> SHIPPING|CANCELLED`
  - `SHIPPING -> DELIVERED`
  - `DELIVERED -> PAID|CANCELLED`
- `PAID/CANCELLED` thường do luồng thanh toán COD ở phía user, không phải staff dashboard.

```mermaid
sequenceDiagram
    autonumber
    actor Staff as Nhân viên / Quản trị viên
    participant Client as Frontend Admin
    participant Gateway as API Gateway
    participant StaffSvc as Staff Service
    participant OrderSvc as Order Service
    participant OrderDB as Order DB

    %% 1) Staff/Admin login
    Staff->>Client: Nhập email/password
    Client->>Gateway: POST /api/auth/staff-login/
    alt Tài khoản admin hardcoded
        Gateway-->>Client: 200 + JWT(role=ADMIN)
    else Tài khoản staff service
        Gateway->>StaffSvc: POST /api/login/
        StaffSvc-->>Gateway: staff profile hợp lệ
        Gateway-->>Client: 200 + JWT(role=STAFF)
    else Sai thông tin
        Gateway-->>Client: 401 Invalid credentials
    end

    %% 2) Xem danh sách đơn hàng
    Staff->>Client: Mở trang "Quản lý đơn hàng"
    Client->>Gateway: GET /api/orders/ + JWT
    Gateway->>Gateway: Kiểm tra JWT (require_auth)
    Gateway->>OrderSvc: GET /api/orders/
    OrderSvc->>OrderDB: Query orders
    OrderDB-->>OrderSvc: orders[]
    OrderSvc-->>Gateway: {success: true, orders: [...]}
    Gateway-->>Client: {success: true, orders: [...]}

    %% 3) Duyệt đơn PENDING -> APPROVED
    Staff->>Client: Bấm "Duyệt đơn"
    Client->>Gateway: PUT /api/orders/{id}/ {status: APPROVED} + JWT
    Gateway->>Gateway: require_role(ADMIN, STAFF)
    Gateway->>OrderSvc: PUT /api/orders/{id}/ {status: APPROVED}
    OrderSvc->>OrderDB: Validate transition PENDING->APPROVED
    alt Hợp lệ
        OrderDB-->>OrderSvc: Updated
        OrderSvc-->>Gateway: {success: true, order}
        Gateway-->>Client: 200 OK
    else Không hợp lệ
        OrderSvc-->>Gateway: 400 Cannot change status
        Gateway-->>Client: 400 Bad Request
    end

    %% 4) Cập nhật APPROVED -> SHIPPING
    Staff->>Client: Bấm "Giao hàng"
    Client->>Gateway: PUT /api/orders/{id}/ {status: SHIPPING} + JWT
    Gateway->>Gateway: require_role(ADMIN, STAFF)
    Gateway->>OrderSvc: PUT /api/orders/{id}/ {status: SHIPPING}
    OrderSvc->>OrderDB: Validate transition APPROVED->SHIPPING
    OrderDB-->>OrderSvc: Updated / Error
    OrderSvc-->>Gateway: Result
    Gateway-->>Client: Result

    %% 5) Cập nhật SHIPPING -> DELIVERED
    Staff->>Client: Bấm "Đã giao"
    Client->>Gateway: PUT /api/orders/{id}/ {status: DELIVERED} + JWT
    Gateway->>Gateway: require_role(ADMIN, STAFF)
    Gateway->>OrderSvc: PUT /api/orders/{id}/ {status: DELIVERED}
    OrderSvc->>OrderDB: Validate transition SHIPPING->DELIVERED
    OrderDB-->>OrderSvc: Updated / Error
    OrderSvc-->>Gateway: Result
    Gateway-->>Client: Result

    Note right of Client: Sau DELIVERED, user-side COD flow mới có thể chuyển sang PAID/CANCELLED.
```

