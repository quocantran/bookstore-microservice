Chương 4
Xây dựng hệ thống hoàn chỉnh

4.1 Kiến trúc tổng thể
4.1.1 Mô hình hệ thống
Hệ thống được xây dựng theo kiến trúc microservices, bao gồm các service độc lập giao tiếp qua REST API. Các Backend service chủ yếu sử dụng Django REST Framework, kết hợp với Frontend React+Vite và API Gateway.
ˆ API Gateway (Django / Waitress)
ˆ Frontend (React + Vite + Nginx)
ˆ customer-service (Django - MySQL)
ˆ staff-service (Django - MySQL)
ˆ product-service (Django - MySQL)
ˆ cart-service (Django - PostgreSQL)
ˆ order-service (Django - PostgreSQL)
ˆ pay-service (Django - PostgreSQL)
ˆ ship-service (Django - PostgreSQL)
ˆ comment-rate-service (Django - PostgreSQL)
ˆ recommender-service (Django - MySQL & Neo4j)

4.1.2 Nguyên tắc
ˆ Mỗi nhóm service có database riêng (Database-per-service pattern)
ˆ Giao tiếp qua REST API (API Gateway làm trung gian)
ˆ Không truy cập trực tiếp Database của service khác

4.2 System Architecture
4.2.1 Overview
The proposed system, named ecom-final, is designed as a fully distributed microservice-based e-commerce platform. The architecture follows modern enterprise design principles, ensuring scalability, maintainability, and fault isolation.

Each core business domain is implemented as an independent Django REST microservice, while an API Gateway is employed to manage request routing, authentication, and system-wide policies. The Frontend is decoupled and implemented as a Single Page Application using React and Vite, served via Nginx.

4.2.2 Microservice Architecture
The system consists of the following core components:
ˆ Frontend: React + Vite application served by Nginx.
ˆ API Gateway: Central entry point routing requests to backend services.
ˆ Customer & Staff Service: Handles user management, authentication and authorization.
ˆ Product Service: Manages product catalog, categories, and inventory.
ˆ Cart & Order Service: Manages shopping cart and processes customer orders.
ˆ Pay & Ship Service: Handles payment transactions and shipping.
ˆ Comment-Rate & Recommender Service: Handles customer reviews and AI-based personalized product recommendations using Neo4j.

Each service is independently deployable and maintains its own database schema.

4.2.3 API Gateway & Frontend (Nginx)
The system adopts an API Gateway layer for backend services and an Nginx server for the frontend.
ˆ Nginx (Frontend): Serves static files for the React app and proxies `/api/` requests to the API Gateway container.
ˆ API Gateway: Routes incoming requests to appropriate Django microservices, handles authentication validation, and logs requests.

4.2.4 Service Communication
The system adopts a hybrid communication strategy:
ˆ Synchronous communication: RESTful APIs over HTTP for real-time operations (e.g., fetching product details).
ˆ Data Replication/Events: Shared databases or direct service-to-service REST calls to handle distributed transactions and aggregations.

4.2.5 Containerization and Deployment
All services are containerized using Docker to ensure consistency across environments. The system is orchestrated using Docker Compose for development and Kubernetes for production deployment.

4.2.6 System Structure
ecom-final/
|-- frontend/           (React + Vite + Nginx)
|-- api-gateway/        (Django)
|-- customer-service/
|-- staff-service/
|-- product-service/
|-- cart-service/
|-- order-service/
|-- pay-service/
|-- ship-service/
|-- comment-rate-service/
|-- recommender-service/
|-- k8s/                (Kubernetes Deployment Manifests)
|-- docker-compose.yml

4.2.7 Design Principles
The proposed architecture adheres to the following principles:
ˆ Loose Coupling: Services interact only through APIs.
ˆ High Cohesion: Each service encapsulates a single business domain.
ˆ Scalability: Services and databases can be scaled independently.
ˆ Fault Isolation: Failure in one service does not cripple the entire platform.

4.2.8 Security Considerations
Security is enforced through:
ˆ Token-based authentication
ˆ API Gateway request validation
ˆ Role-based access control (RBAC) separated between Staff and Customer domains.

4.2.9 Discussion
Compared to monolithic architectures, the proposed microservice design significantly improves system flexibility and scalability. However, it introduces additional complexity in deployment, database transaction management, and service coordination, which is mitigated through Docker containerization and Kubernetes orchestration.

4.3 Frontend & API Proxy (Nginx)
4.3.1 Vai trò
ˆ Serve file tĩnh cho ứng dụng React (build bằng Vite)
ˆ Entry point cho các client request tới giao diện người dùng
ˆ Proxy reverse các API request (có prefix /api/) tới API Gateway

4.3.2 Cấu hình Nginx chuẩn (nginx.conf)
```nginx
server {
    listen 80;
    server_name _;

    root /usr/share/nginx/html;
    index index.html;

    # Proxy /api/* to api-gateway container
    location /api/ {
        proxy_pass http://api-gateway:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_read_timeout 30s;
    }

    # SPA fallback — all routes serve index.html
    location / {
        try_files $uri $uri/ /index.html;
    }

    # Cache static assets
    location ~* \.(js|css|png|jpg|jpeg|gif|ico|svg|woff2?)$ {
        expires 1y;
        add_header Cache-Control "public, immutable";
    }
}
```

4.4 Authentication (JWT / Token)
4.4.1 Cài đặt
Sử dụng authentication token chuẩn thông qua API Gateway, định tuyến xuống Customer Service hoặc Staff Service tùy thuộc vào loại người dùng.

4.4.2 Luồng
ˆ User login → nhận token từ Customer/Staff service
ˆ Client lưu token (localStorage/Cookies)
ˆ Gửi token trong header của mọi request gửi qua API Gateway
ˆ Các service verify token và xác thực quyền (RBAC)

4.5 Giao tiếp giữa các Service
4.5.1 REST API call
Ví dụ giao tiếp nội bộ giữa các service thông qua hostname của container (Service Discovery qua Docker DNS hoặc Kubernetes DNS):
```python
import requests
response = requests.get("http://product-service:8000/api/products/")
```

4.5.2 Best Practice
ˆ Timeout cho mọi request
ˆ Retry mechanism khi kết nối thất bại
ˆ Tránh lặp vô tận (Circular Dependency) giữa các services.

4.6 Docker hóa hệ thống
4.6.1 Dockerfile (Backend - Django)
```dockerfile
FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
CMD ["sh", "-c", "python manage.py migrate --no-input && waitress-serve --listen=0.0.0.0:8000 --threads=8 app.wsgi:application"]
```

4.6.2 docker-compose.yml (Trích lược)
```yaml
version: '3'
services:
  api-gateway:
    build: ./api-gateway
    ports: - "8000:8000"
    depends_on: [customer-service, product-service, ...]
  frontend:
    build: ./frontend
    ports: - "3000:80"
    depends_on: [api-gateway]
```

4.7 Luồng hệ thống (End-to-End)
4.7.1 Use case: Mua hàng
1. User login (Gửi request -> api-gateway -> customer-service)
2. Xem sản phẩm và AI Recommend (product-service, recommender-service)
3. Add to cart (cart-service)
4. Tạo order (order-service)
5. Thanh toán (pay-service)
6. Giao hàng (ship-service)

4.7.2 Sequence logic
Hệ thống sử dụng các synchronous/asynchronous request để đảm bảo tính toàn vẹn hoặc đồng bộ data. (Ví dụ: order tạo thành công gọi tới pay-service).

4.8 Triển khai Kubernetes (Production Deployment)
Hệ thống cung cấp sẵn các manifest (Deployment, Service, PVC) cho từng microservice và database.
Cấu trúc k8s resources được định nghĩa trong thư mục `/k8s`.

4.8.1 Deployment Mẫu (api-gateway.yaml)
```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: api-gateway
  labels:
    app: api-gateway
spec:
  replicas: 2
  selector:
    matchLabels:
      app: api-gateway
  template:
    metadata:
      labels:
        app: api-gateway
    spec:
      containers:
      - name: api-gateway
        image: myregistry/api-gateway:latest
        ports:
        - containerPort: 8000
```

4.8.2 Service Mẫu (frontend.yaml)
```yaml
apiVersion: v1
kind: Service
metadata:
  name: frontend
spec:
  type: LoadBalancer
  ports:
  - port: 80
    targetPort: 80
  selector:
    app: frontend
```

4.8.3 PersistentVolumeClaim (mysql-db.yaml)
```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: mysql-pvc
spec:
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 10Gi
```

4.9 Logging và Monitoring
ˆ Logging: Tích hợp hệ thống phân tán để tracking request qua Nginx và API Gateway.
ˆ AI Metrics: Recommender service ghi nhận tương tác để điều chỉnh model Neo4j + AI.

4.10 Đánh giá hệ thống
4.10.1 Hiệu năng
ˆ Response time tối ưu do tách biệt workload cho từng domain.
ˆ Throughput có thể mở rộng (scale-out) bằng Kubernetes (HPA).

4.10.2 Khả năng mở rộng
ˆ Scale từng service tuỳ thuộc vào tải (VD: Frontend và API-Gateway có replicas lớn hơn).
ˆ Load balancing tự động bằng K8s Service / Nginx ingress.

4.10.3 Ưu điểm
ˆ Mức độ phân tách cao (Loose Coupling), an toàn dữ liệu.
ˆ Dễ mở rộng và áp dụng các công nghệ khác nhau (VD: Neo4j cho AI).

4.10.4 Nhược điểm
ˆ Quản trị phức tạp (Cần Kubernetes/Docker Compose).
ˆ Overhead về network khi giao tiếp nội bộ giữa các microservices.