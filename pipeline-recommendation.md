# 🚀 Recommendation Pipeline — Mô tả chi tiết luồng xử lý

Hệ thống Recommendation sử dụng **Hybrid AI Engine** kết hợp 3 nguồn tín hiệu:
*   **Sequence Models (LSTM/GRU/Transformer):** Dự đoán hành vi ngắn hạn (Session-based).
*   **Knowledge Graph (Neo4j):** Khai thác mối quan hệ mạng lưới sâu và hành vi cộng đồng.
*   **RAG & Vector Search (FAISS):** Khai thác độ tương đồng về mặt ngữ nghĩa và nội dung sản phẩm.

```
Dữ liệu Hành vi (DB) ───► Huấn luyện & Đánh giá 3 Mô hình (LSTM + GRU + Transformer) ───► Chọn Mô hình Tốt Nhất (.pth)
                    ├───► Xây dựng Đồ thị Tri thức Neo4j (Knowledge Graph)
                    └───► Đánh chỉ mục FAISS Semantic Vector (.index)
                                         │
                                         ▼
User truy cập Dashboard ──► Hybrid Recommendation Engine (0.40×LSTM + 0.35×Graph + 0.25×RAG)
                         └──► Personalization Boost ──► Top-K Recommendations
```

### 📂 Bản đồ mã nguồn liên quan
*   `recommender-service/app/ai/train_ai.py` — `LSTMService`: Quy trình huấn luyện, đánh giá và so sánh 3 mô hình.
*   `recommender-service/app/ai/model_lstm.py` / `model_gru.py` / `model_transformer.py` — Định nghĩa kiến trúc các mô hình sequence.
*   `recommender-service/app/ai/graph_service.py` — `Neo4jService`: Xây dựng đồ thị tri thức và truy vấn Cypher traversal.
*   `recommender-service/app/ai/hybrid.py` — Chứa hàm phối hợp điểm số `hybrid_recommend()` và `hybrid_similar()`.
*   `recommender-service/app/views.py` — API Endpoints nhận ghi nhận hành vi, huấn luyện, và trả về gợi ý sản phẩm.
*   `recommender-service/app/models.py` — Lược đồ DB lưu trữ (`UserBehavior`, `ViewEvent`, `PurchaseEvent`, `ChatSession`).

---

## 1. Data Models — 3 Bảng Ghi Nhận Hành Vi

### 1.1 `UserBehavior` (Bảng chính phục vụ huấn luyện AI)
```python
class UserBehavior(models.Model):
    user_id = models.IntegerField()
    product_id = models.IntegerField()
    action = models.CharField(max_length=20, choices=ACTION_CHOICES) # view | click | search | add_to_cart | purchase
    timestamp = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'user_behaviors'
        ordering = ['timestamp']
        indexes = [
            models.Index(fields=['user_id', 'timestamp']), # Tối ưu hóa truy vấn chuỗi hành vi theo thời gian
        ]
```
> [!NOTE]
> Bảng này lưu trữ toàn bộ lịch sử tương tác một cách đồng nhất, là nguồn cấp dữ liệu trực tiếp cho huấn luyện Sequence Models và làm trọng số liên kết trong đồ thị Neo4j.

### 1.2 `ViewEvent` (Bảng phụ - Legacy)
```python
class ViewEvent(models.Model):
    customer_id = models.IntegerField(null=True, blank=True) # Cho phép Null để theo dõi user ẩn danh
    product_id = models.IntegerField()
    created_at = models.DateTimeField(auto_now_add=True)
```
*   **Vai trò:** Tính toán các sản phẩm thịnh hành (Trending) trong khoảng thời gian nhất định, bổ trợ thông tin ngữ cảnh thời gian thực cho chatbot.

### 1.3 `PurchaseEvent` (Bảng phụ - Legacy)
```python
class PurchaseEvent(models.Model):
    customer_id = models.IntegerField()
    product_id = models.IntegerField()
    order_id = models.IntegerField() # Dùng để gom nhóm các sản phẩm mua cùng một đơn hàng
    created_at = models.DateTimeField(auto_now_add=True)
```
*   **Vai trò:** Phát hiện các mẫu sản phẩm thường mua kèm nhau (Co-purchase pattern) phục vụ gợi ý Neo4j và dùng để loại trừ (exclude) các sản phẩm đã mua khỏi danh sách gợi ý.

### 1.4 Cơ chế ghi dữ liệu đồng bộ
Khi người dùng thực hiện một hành động trên Frontend, hệ thống sẽ thực hiện ghi nhận vào cả bảng legacy tương ứng và bảng hợp nhất `UserBehavior` để đảm bảo tính toàn vẹn:

*   **POST** `/api/recommendations/record-purchase/`
    ```python
    PurchaseEvent.objects.create(customer_id=uid, product_id=pid, order_id=oid)
    UserBehavior.objects.create(user_id=uid, product_id=pid, action='purchase')
    ```
*   **POST** `/api/recommendations/record-view/`
    ```python
    ViewEvent.objects.create(customer_id=uid, product_id=pid)
    UserBehavior.objects.create(user_id=uid, product_id=pid, action='view')
    ```
*   **POST** `/api/ai/record-behavior/` (Endpoint ghi nhận các hành vi click, search, add_to_cart)
    ```python
    UserBehavior.objects.create(user_id=uid, product_id=pid, action='add_to_cart')
    ```

---

## 2. Training Pipeline — POST `/api/ai/train/`

API huấn luyện tổng hợp `TrainModelView` chạy **4 bước tuần tự**:

```
Bước 1: Huấn luyện Sequence Models ──► So sánh HitRate@5 ──► Lưu Best Model (.pth + metadata.json)
Bước 2: Xây dựng Đồ thị Tri thức Neo4j ──► Tạo Nodes, Edges và các liên kết SIMILAR
Bước 3: Xây dựng Vector Index FAISS ──► Chuyển đổi mô tả sản phẩm thành Embeddings và lưu trữ
```

### 2.1 Bước 1: Huấn luyện Sequence Models (`train_ai.py`)

#### 2.1.1 Chuẩn bị và sắp xếp chuỗi dữ liệu
```python
# Lấy toàn bộ UserBehavior từ cơ sở dữ liệu
behaviors = UserBehavior.objects.all().values('user_id', 'product_id', 'action', 'timestamp')

# Nhóm theo user_id và sắp xếp tăng dần theo mốc thời gian hành vi
user_seqs = defaultdict(list)
for b in sorted(behaviors, key=lambda i: (i['user_id'], str(i['timestamp']))):
    user_seqs[b['user_id']].append({'product_id': b['product_id'], 'action': b['action']})
```

#### 2.1.2 Xây dựng dữ liệu dạng Cửa sổ trượt (Sliding Window)
Hệ thống sử dụng một cửa sổ trượt có độ dài `seq_len = 10` để tạo dữ liệu huấn luyện:
*   **Input (X_prod, X_act):** Gồm 10 sản phẩm đã tương tác gần nhất và 10 mã hành vi tương ứng. Nếu chuỗi ngắn hơn 10, hệ thống tự động thêm giá trị `0` (padding) vào phía trước.
*   **Target (y):** Mã sản phẩm tiếp theo người dùng sẽ tương tác.

*Ánh xạ hành vi (Action mapping):*
```python
ACTION_MAP = {'view': 1, 'click': 2, 'search': 3, 'add_to_cart': 4, 'purchase': 5}
```

*Ví dụ cấu trúc một mẫu dữ liệu (Sample):*
*   `X_prod` (Chuỗi sản phẩm): `[0, 0, 0, 0, 3, 7, 12, 5, 2, 9]` (Có 4 padding và 6 sản phẩm đã tương tác)
*   `X_act` (Chuỗi hành vi): `[0, 0, 0, 0, 1, 2,  4, 5, 1, 4]` (Tương ứng: view, click, add_to_cart, purchase, view, add_to_cart)
*   `y` (Nhãn/Target sản phẩm tiếp theo): `15` (Sản phẩm tiếp theo người dùng tương tác)

#### 2.1.3 Phân chia dữ liệu (Train/Val/Test Split)
Dữ liệu sau khi tạo dạng chuỗi sẽ được phân chia ngẫu nhiên theo tỷ lệ:
*   **70%** dùng để Huấn luyện (Train)
*   **15%** dùng để Đánh giá trong khi huấn luyện (Validation)
*   **15%** dùng để Kiểm thử hiệu năng độc lập (Test)

#### 2.1.4 Xử lý mất cân bằng dữ liệu (Class Weights)
Để tránh mô hình thiên vị (bias) vào các sản phẩm quá phổ biến (Popularity bias), hệ thống sử dụng kỹ thuật tính trọng số lớp đảo ngược (inverse class frequency):
```python
class_counts = np.bincount(y_data)
weights = 1.0 / class_counts
weights[0] = 0.0 # Bỏ qua index padding
class_weights = weights / weights.sum() * len(weights)
```
> [!TIP]
> Các sản phẩm có tần suất xuất hiện ít hơn trong tập dữ liệu sẽ nhận được trọng số phạt lớn hơn khi dự đoán sai, giúp nâng cao chất lượng gợi ý cho các sản phẩm thị trường ngách (Long-tail items).

---

## 3. Kiến Trúc 3 Sequence Models

### 3.1 LSTM Recommender (`model_lstm.py` / `train_ai.py`)
*   **Cơ chế Nhúng kép (Dual Embedding):** Concat Product Embedding (32d) và Action Embedding (8d) thành vector đặc trưng kết hợp (40d).
*   **Lớp LSTM:** Sử dụng 2 lớp LSTM tuần tự, có kích thước ẩn (hidden_dim) là 64, kết hợp với Dropout (0.3) để kiểm soát overfitting.
*   **Output:** Một lớp Tuyến tính (Linear) chiếu từ hidden state cuối cùng (ở bước thời gian thứ 10) về số chiều sản phẩm để tính Logits xác suất.

### 3.2 GRU Recommender (`model_gru.py` / `train_ai.py`)
*   **Kiến trúc:** Hoàn toàn tương đồng về mặt embedding và số chiều đầu ra như LSTM, nhưng thay thế lớp LSTM bằng 2 lớp GRU.
*   **Đặc điểm:** Không có cell state, chỉ sử dụng cổng cập nhật (Update Gate) và cổng thiết lập lại (Reset Gate). Phù hợp với các tập dữ liệu nhỏ nhờ hội tụ nhanh và ít tham số hơn.

### 3.3 Transformer Recommender (`model_transformer.py` / `train_ai.py`)
*   **Nhúng sản phẩm:** Sử dụng số chiều lớn hơn để tăng năng lực biểu diễn: Product Embedding (64d) + Action Embedding (8d) = 72d.
*   **Vị trí nhúng (Positional Encoding):** Sử dụng *Learnable Positional Embedding* thay vì dạng hình sin cố định, phù hợp hơn với chuỗi hành vi độ dài ngắn (10).
*   **Lớp Transformer:** Sử dụng 1 lớp `TransformerEncoderLayer` với 2 Attention Heads, chiều rộng Feed-forward là 128 và Dropout tăng cường lên 0.4.

### 3.4 So sánh thông số kỹ thuật 3 mô hình

| Tiêu chí | LSTM Recommender | GRU Recommender | Transformer Recommender |
| :--- | :--- | :--- | :--- |
| **Product Embedding Dim** | 32 | 32 | 64 |
| **Action Embedding Dim** | 8 | 8 | 8 |
| **Tổng số chiều vào (d_model)** | 40 | 40 | 72 |
| **Kích thước ẩn (Hidden/FFN)** | 64 (Hidden state) | 64 (Hidden state) | 128 (Feed-forward) |
| **Số lượng tầng (Layers)** | 2 tầng LSTM | 2 tầng GRU | 1 tầng Encoder |
| **Tỷ lệ Dropout** | 0.3 | 0.3 | 0.4 (Tăng cường để tránh Overfit) |
| **Thông tin vị trí** | Tự học ngầm qua tuần tự dòng | Tự học ngầm qua tuần tự dòng | Học tường minh qua Positional Embedding |
| **Số lượng tham số (Params)** | Trung bình | Thấp nhất | Cao nhất |

---

## 4. Huấn Luyện và Đánh Giá Mô Hình

### 4.1 Cấu hình tối ưu hóa chung
*   **Bộ tối ưu:** Adam Optimizer với `Learning Rate = 0.001` và `Weight Decay (L2) = 1e-4`.
*   **Hàm mất mát:** CrossEntropyLoss kết hợp nhãn mượt mà `label_smoothing = 0.1` và bộ trọng số mất cân bằng lớp `class_weights`.
*   **Giảm LR tự động:** Sử dụng `ReduceLROnPlateau` tự động giảm một nửa tốc độ học nếu loss tập Validation không giảm sau 3 epochs.
*   **Cắt Gradient (Gradient Clipping):** Cắt định mức gradient tại `max_norm = 1.0` tránh bùng nổ gradient khi cập nhật trọng số.

### 4.2 Dừng huấn luyện sớm (Early Stopping)
Tiến trình huấn luyện của từng mô hình sẽ dừng sớm nếu chỉ số **HitRate@5** trên tập Validation không có sự cải thiện sau **7 epochs liên tiếp** (`patience = 7`). Nếu hai epochs có cùng điểm HitRate@5, hệ thống sẽ ưu tiên chọn epoch có `val_loss` thấp hơn.

### 4.3 Đánh giá và Chọn mô hình thắng cuộc
Sau khi huấn luyện cả 3 mô hình, hệ thống sẽ tải lại trạng thái tốt nhất (Best Weights) của từng mô hình và chạy đánh giá trên tập dữ liệu Test độc lập để thu thập các chỉ số:
*   **HitRate@K (K=5, 10):** Tần suất sản phẩm đích thực nằm trong Top-K sản phẩm dự đoán của mô hình.
*   **NDCG@K (Normalized Discounted Cumulative Gain):** Đánh giá vị trí xếp hạng của sản phẩm đích trong Top-K (vị trí càng cao điểm càng lớn).
*   **Test Accuracy & Test Loss**

> [!IMPORTANT]
> Mô hình có điểm **HitRate@5** cao nhất trên tập Validation sẽ được chọn làm **Best Model**. Trọng số mô hình này được lưu vào file `lstm_recommender.pth`, đồng thời siêu tham số và kết quả so sánh được ghi nhận tại `lstm_metadata.json`.

---

## 5. Neo4j Knowledge Graph (`graph_service.py`)

### 5.1 Lược đồ đồ thị (Graph Schema)

```
Nodes (Thực thể):
  (User)     {id}
  (Product)  {id, name, price, category}
  (Category) {id, name}

Edges (Quan hệ):
  (User)-[:VIEWED {count, weight}]──►(Product)          weight = 1 × count
  (User)-[:ADDED_TO_CART {count, weight}]──►(Product)    weight = 3 × count
  (User)-[:PURCHASED {count, weight}]──►(Product)        weight = 5 × count
  (Product)-[:BELONGS_TO]──►(Category)
  (Product)-[:SIMILAR {score, reason}]◄──►(Product)      (Mối quan hệ hai chiều)
```

### 5.2 Cơ chế tạo liên kết tương đồng `SIMILAR` giữa hai sản phẩm

Liên kết `SIMILAR` trên đồ thị Neo4j được tạo thành từ 2 nguồn tín hiệu bổ trợ:

*   **Nguồn 1: Cùng Danh mục (Same Category - Score mặc định = 1.0)**
    ```cypher
    MATCH (p1:Product)-[:BELONGS_TO]->(c:Category)<-[:BELONGS_TO]-(p2:Product)
    WHERE p1.id < p2.id
    MERGE (p1)-[s:SIMILAR {reason: 'same_category'}]->(p2)
      ON CREATE SET s.score = 1.0
      ON MATCH SET s.score = s.score + 1.0
    ```
*   **Nguồn 2: Đồng Mua sắm (Co-purchase Pattern - Tăng cường dựa trên số lượng khách hàng mua chung)**
    ```cypher
    MATCH (u:User)-[:PURCHASED]->(p1:Product), (u)-[:PURCHASED]->(p2:Product)
    WHERE p1.id < p2.id
    WITH p1, p2, COUNT(u) AS co_buyers
    MERGE (p1)-[s:SIMILAR]->(p2)
      ON CREATE SET s.score = co_buyers * 0.5, s.reason = 'co_purchase'
      ON MATCH SET s.score = s.score + (co_buyers * 0.5)
    ```

### 5.3 Truy vấn Cypher gợi ý sản phẩm dựa trên hành vi đồ thị
Khi lấy gợi ý từ đồ thị cho một người dùng, hệ thống duyệt từ User qua các sản phẩm họ đã tương tác, tìm các sản phẩm tương tự (`SIMILAR`) chưa từng mua:
```cypher
MATCH (u:User {id: $uid})-[r:PURCHASED|VIEWED|ADDED_TO_CART]->(p:Product)-[s:SIMILAR]->(rec:Product)
WHERE NOT EXISTS { MATCH (u)-[:PURCHASED]->(rec) }
WITH rec, SUM(r.weight * s.score) AS total_score
RETURN rec.id AS product_id, total_score
ORDER BY total_score DESC LIMIT $limit
```

---

## 6. Hybrid Recommendation Engine (`hybrid.py`)

### 6.1 Công thức tính điểm tích hợp (Hybrid Score)
Hệ thống kết hợp cả 3 nguồn dự báo để ra điểm số cuối cùng. Trước khi cộng, điểm của mỗi nguồn được chuẩn hóa (Normalize) về dải `[0.0, 1.0]`:

$$\text{Final Score} = w_1 \times S_{\text{LSTM}} + w_2 \times S_{\text{Graph}} + w_3 \times S_{\text{RAG}}$$

*Trọng số mặc định của hệ thống:*
*   $w_1$ (LSTM): **0.40** (Bám sát ý định hành vi ngắn hạn)
*   $w_2$ (Graph): **0.35** (Khai thác hành vi cộng đồng và liên kết mạng lưới)
*   $w_3$ (RAG): **0.25** (Tìm kiếm tương đồng ngữ nghĩa văn bản)

### 6.2 Các hàm phối hợp trong `hybrid.py`
*   `hybrid_recommend(user_id, product_sequence, query, limit, exclude_ids)`: Gợi ý sản phẩm cho trang Dashboard. Kết hợp đầy đủ 3 nguồn.
*   `hybrid_similar(product_id, query, limit)`: Tìm kiếm sản phẩm tương tự khi người dùng xem một sản phẩm cụ thể. Sử dụng công thức tinh giản chỉ kết hợp Graph và RAG (tỷ lệ **0.6 × Graph + 0.4 × RAG**), không yêu cầu chuỗi hành vi người dùng.

---

## 7. Quy trình Phục vụ Gợi ý trên Dashboard

Khi người dùng mở trang chủ, tiến trình sau sẽ diễn ra tại API Endpoint của Recommender Service:

```
Người dùng truy cập Dashboard ──► Gọi API GET /api/recommendations/customer/{customer_id}/
                                                     │
                                                     ▼
                                      Truy vấn DB lấy thông tin:
                                 ├── Lấy purchased_ids (để loại bỏ)
                                 ├── Lấy viewed_ids
                                 └── Lấy 20 hành vi gần nhất từ UserBehavior
                                                     │
                                                     ▼
                                         Có dữ liệu hành vi?
                                         ├── [CÓ] ──► Chạy Hybrid Engine:
                                         │             ├── 1. Gọi hybrid_recommend()
                                         │             ├── 2. Tính điểm Personalization Boost
                                         │             └── 3. Sắp xếp và trả về Top-K
                                         │
                                         └── [KHÔNG] ─► Chạy Luồng Fallback:
                                                       ├── 1. Lọc sản phẩm cùng Category/Domain ưa thích
                                                       ├── 2. Gợi ý theo sản phẩm đồng mua sắm chung
                                                       └── 3. Bổ sung sản phẩm phổ biến/ngẫu nhiên
```

### 7.1 Cơ chế Tăng Cường Cá Nhân Hóa (Personalization Boost)
Trong `CustomerRecommendationsView`, hệ thống xây dựng một hồ sơ sở thích nhanh (`user_profile`) dựa trên đếm tần suất các thẻ đặc trưng (ví dụ: `domain:books`, `category:fiction`) từ các sản phẩm người dùng đã xem và mua:
```python
# views.py
def _personalization_boost(product, user_profile):
    tags = _product_tags(product) # Ví dụ: {'domain:books', 'category:fiction'}
    return sum(user_profile.get(tag, 0) for tag in tags)

# Điểm số cuối cùng sau khi cộng boost và trừ phạt thứ hạng (rank tie-break)
for item in hybrid_results:
    product = products_dict.get(item['product_id'])
    boost = _personalization_boost(product, user_profile)
    item['final_score'] = item['score'] + (boost * 0.2) - (rank * 0.001)
```

---

## 8. Phân Tích Tác Động của Hành Vi Người Dùng

Mỗi tương tác của khách hàng lên Frontend sẽ làm thay đổi điểm số gợi ý ngay lập tức hoặc sau khi chạy cập nhật huấn luyện định kỳ:

| Hành vi người dùng | Trọng số (Weight) | Tác động tức thì (Real-time) | Tác động sau khi Huấn luyện lại (Retrain) |
| :--- | :--- | :--- | :--- |
| **Xem sản phẩm (View)** | **1** | Bổ sung sản phẩm vào `ViewEvent`. Thay đổi hồ sơ `user_profile` dẫn đến cập nhật điểm Personalization Boost. | Đưa vào chuỗi huấn luyện mô hình sequence (LSTM/GRU/Transformer) với mã hành vi 1. Tạo/tăng nhẹ liên kết `VIEWED` trong Neo4j. |
| **Nhấp chuột (Click)** | **2** | Không có bảng legacy riêng. | Ghi nhận hành vi click vào chuỗi huấn luyện (mã hành vi 2). |
| **Tìm kiếm (Search)** | **3** | Không có bảng legacy riêng. | Ghi nhận hành vi tìm kiếm vào chuỗi huấn luyện (mã hành vi 3). |
| **Thêm giỏ hàng (Add to Cart)** | **4** | Không có bảng legacy riêng. | Đưa vào chuỗi huấn luyện (mã hành vi 4). Tạo/tăng liên kết `ADDED_TO_CART` trên Neo4j với trọng số cộng thêm 3. |
| **Mua hàng (Purchase)** | **5** | Thêm vào `PurchaseEvent`. Loại bỏ ngay lập tức sản phẩm này khỏi danh sách gợi ý của người dùng (Exclude list). | Đưa vào chuỗi huấn luyện (mã hành vi 5). Tạo liên kết `PURCHASED` trên Neo4j với trọng số 5. Cập nhật các liên kết đồng mua sắm `SIMILAR` giữa các sản phẩm trong cùng giỏ hàng. |

---

## 9. API Endpoints Quản lý Hệ Thống

| URL Endpoint | Phương thức | Chức năng |
| :--- | :--- | :--- |
| `/api/ai/train/` | `POST` | Thực hiện huấn luyện song song 3 mô hình, cập nhật Neo4j và build lại chỉ mục FAISS. |
| `/api/ai/status/` | `GET` | Kiểm tra trạng thái hoạt động của các thành phần AI (Model đang dùng, số sản phẩm trong FAISS, Neo4j connection). |
| `/api/ai/record-behavior/` | `POST` | Ghi nhận hành vi người dùng trực tiếp vào bảng `UserBehavior`. |
| `/api/ai/seed-behavior/` | `POST` | Sinh dữ liệu mô phỏng hành vi phục vụ mục đích kiểm thử hệ thống. |
| `/api/recommendations/customer/{id}/` | `GET` | Trả về danh sách sản phẩm gợi ý cá nhân hóa cho khách hàng (trang chủ). |
| `/api/recommendations/products/{id}/similar/` | `GET` | Tìm các sản phẩm tương tự sản phẩm đang xem (trang chi tiết sản phẩm). |
| `/api/recommendations/popular/` | `GET` | Lấy danh sách sản phẩm phổ biến nhất hệ thống (Trending). |

---

## 10. Trả Lời Nhanh — Bộ Câu Hỏi Vấn Đáp Kỹ Thuật (Q&A)

### Q1: Hệ thống huấn luyện bao nhiêu mô hình? Cơ chế chọn lựa mô hình tốt nhất hoạt động ra sao?
Hệ thống huấn luyện song song **3 mô hình học sâu**: LSTM, GRU và Transformer Encoder trên cùng một tập dữ liệu chuỗi hành vi.
*   **Tiêu chí chọn lựa:** Hệ thống tính toán chỉ số **HitRate@5** trên tập Validation. Mô hình nào có HitRate@5 cao nhất sẽ được chọn làm **Best Model**. Nếu điểm số bằng nhau, mô hình có hàm mất mát `val_loss` thấp hơn sẽ được ưu tiên. Trọng số của mô hình chiến thắng được lưu vào file `lstm_recommender.pth` để phục vụ dự đoán.

### Q2: Cơ chế Nhúng kép (Dual Embedding) hoạt động như thế nào? Tại sao lại cần thiết?
Mỗi bước thời gian trong chuỗi hành vi đầu vào của mô hình học sâu sẽ nhận đồng thời 2 nguồn thông tin: ID sản phẩm và Loại hành động (action). Hệ thống chuyển đổi chúng thông qua hai bảng nhúng riêng biệt: `product_embedding` và `action_embedding` rồi ghép nối (concatenate) chúng lại làm một vector đầu vào duy nhất.
*   **Tác dụng:** Giúp mô hình phân biệt được mức độ quan tâm của người dùng. Ví dụ, hành vi *xem sản phẩm A* (ít quan tâm, action weight = 1) sẽ được đại diện khác biệt hoàn toàn với hành vi *mua sản phẩm A* (cực kỳ quan tâm, action weight = 5).

### Q3: Các trọng số liên kết (edges weight) trong đồ thị Neo4j được quy định thế nào?
Để phản ánh đúng mức độ tương tác của khách hàng, Neo4j quy định trọng số cho mỗi hành vi như sau:
*   `VIEWED` (Xem): **1**
*   `ADDED_TO_CART` (Thêm vào giỏ): **3**
*   `PURCHASED` (Mua hàng): **5**
Các trọng số này sẽ được nhân với độ tương đồng của sản phẩm để tính ra điểm ưu tiên gợi ý cuối cùng trên đồ thị.

### Q4: Công thức tính điểm phối hợp của bộ công cụ gợi ý Hybrid là gì?
Điểm số gợi ý cuối cùng kết hợp từ 3 nguồn:
$$\text{Final Score} = 0.40 \times S_{\text{LSTM}} + 0.35 \times S_{\text{Graph}} + 0.25 \times S_{\text{RAG}}$$
Điểm số của từng nguồn thành phần sẽ được chuẩn hóa về khoảng `[0.0, 1.0]` trước khi nhân trọng số.

### Q5: Khi khách hàng thực hiện mua (Purchase) một sản phẩm, gợi ý của họ thay đổi thế nào?
*   **Tức thì:** ID sản phẩm đó được thêm vào danh sách loại trừ (`exclude_ids`) và không bao giờ xuất hiện lại trong các gợi ý tiếp theo của người dùng này để tránh lãng phí không gian hiển thị.
*   **Sau khi huấn luyện lại:** Neo4j sẽ tạo liên kết `PURCHASED` với trọng số cao nhất (5), đồng thời cập nhật liên kết tương đồng đồng mua sắm `SIMILAR` giữa sản phẩm này và các sản phẩm khác trong đơn hàng của họ.

### Q6: Xử lý vấn đề người dùng mới chưa có lịch sử hành vi (Cold Start)?
Khi người dùng mới truy cập, Hybrid Engine của LSTM và Graph sẽ trả về kết quả rỗng do không có chuỗi hành vi. Hệ thống tự động chuyển sang luồng **Fallback**:
1.  Gợi ý sản phẩm dựa trên sở thích danh mục lọc từ một vài lượt xem đầu tiên (nếu có).
2.  Gợi ý các sản phẩm thường mua kèm nhau của cộng đồng khách hàng.
3.  Lấy danh sách các sản phẩm đang phổ biến nhất hệ thống (Trending) hoặc các sản phẩm ngẫu nhiên để lấp đầy hàng gợi ý.

### Q7: Các liên kết tương đồng `SIMILAR` giữa các sản phẩm trong Neo4j được tạo dựng bằng cách nào?
Được xây dựng tự động thông qua hai phương pháp:
*   **Theo danh mục (Same Category):** Nếu hai sản phẩm cùng thuộc một danh mục, hệ thống tạo liên kết `SIMILAR` với điểm số cơ sở là **1.0**.
*   **Đồng mua sắm (Co-purchase):** Nếu có nhiều khách hàng mua chung cả 2 sản phẩm A và B trong các đơn hàng khác nhau, Neo4j sẽ tạo/cộng thêm điểm vào liên kết `SIMILAR` giữa A và B với công thức: $\text{score} = \text{số người mua chung} \times 0.5$.

### Q8: Cơ chế Dừng huấn luyện sớm (Early Stopping) dựa trên chỉ số nào?
Quá trình dừng sớm dựa trên chỉ số **HitRate@5** tính toán trên tập dữ liệu Validation. Số lượng epoch kiên nhẫn giới hạn là **7** (`patience = 7`). Nếu sau 7 epochs liên tiếp HitRate@5 không cải thiện, tiến trình huấn luyện mô hình đó sẽ dừng lại nhằm tránh hiện tượng quá khớp (Overfitting).

### Q9: Mô hình Transformer Encoder trong hệ thống có gì khác biệt so với LSTM/GRU?
*   **Độ rộng Embedding:** Nhúng sản phẩm rộng hơn (64 chiều so với 32 chiều ở LSTM/GRU) để tăng khả năng học thuộc lòng.
*   **Cơ chế chống quá khớp:** Tăng Dropout lên **0.4** (LSTM/GRU là 0.3).
*   **Thông tin vị trí:** Sử dụng lớp nhúng vị trí có thể học được (`pos_embedding` kích thước 10) thay vì hàm hình sin cố định.
*   **Kiến trúc Attention:** Sử dụng 2 đầu chú ý (Attention Heads), cho phép mô hình tập trung vào nhiều sản phẩm khác nhau trong chuỗi cùng một lúc.

### Q10: Sự khác biệt giữa hàm gợi ý `hybrid_recommend()` và `hybrid_similar()`?
*   `hybrid_recommend()`: Gợi ý cá nhân hóa cho người dùng cụ thể trên trang chủ. Kết hợp cả **3 nguồn** (LSTM + Graph + RAG) theo tỷ lệ **0.40 / 0.35 / 0.25**. Yêu cầu đầu vào là ID khách hàng và chuỗi hành vi tương tác gần nhất của họ.
*   `hybrid_similar()`: Gợi ý sản phẩm tương tự khi khách hàng đang xem trang chi tiết của một sản phẩm. Chỉ kết hợp **2 nguồn** là Graph và RAG theo tỷ lệ **0.60 / 0.40**, không đòi hỏi chuỗi hành vi cá nhân của người dùng.

### Q11: Các sản phẩm đầu ra (Artifacts) sau khi hoàn thành huấn luyện gồm những gì?
Sau khi huấn luyện thành công, hệ thống lưu trữ các tệp tin tại thư mục `recommender-service/ai_models/`:
*   `lstm_recommender.pth`: Trọng số của mô hình chiến thắng (Best Model).
*   `lstm_metadata.json`: Bản đồ ánh xạ sản phẩm, cấu hình huấn luyện và kết quả benchmark của cả 3 mô hình.
*   Thư mục con `reports/` chứa **10 biểu đồ trực quan hóa**: Phân phối hành vi, phân phối chiều dài chuỗi, phân phối sản phẩm mục tiêu, đường cong huấn luyện Loss/Acc của từng mô hình, so sánh Top-K metrics và ma trận nhầm lẫn (Confusion Matrix) của mô hình tốt nhất.

### Q12: Cơ chế tăng cường cá nhân hóa (Personalization Boost) hoạt động thế nào?
Hệ thống phân tích lịch sử xem và mua của khách hàng để tạo ra một hồ sơ sở thích (`user_profile`) chứa số điểm tích lũy của các thẻ đặc trưng (như danh mục hay phân khúc sản phẩm).
*   Khi có danh sách kết quả thô từ Hybrid Engine, hệ thống tính toán điểm Boost cho từng sản phẩm: $\text{Boost Score} = \text{Tổng điểm các thẻ trùng khớp với hồ sơ} \times 0.2$. Điểm Boost này được cộng trực tiếp vào điểm Hybrid gốc để nâng cao vị trí hiển thị của các sản phẩm đúng "gu" người dùng.

### Q13: Tại sao hệ thống lại chọn huấn luyện song song 3 mô hình (LSTM, GRU, Transformer)?
*   **LSTM (Long Short-Term Memory):** Là mô hình nền tảng cực kỳ mạnh mẽ cho dữ liệu dạng chuỗi nhờ cơ chế các cổng kiểm soát (quên, vào, ra). LSTM học rất tốt các phụ thuộc thời gian dài hạn, ghi nhớ hành trình tương tác từ đầu đến cuối của khách hàng để đoán ý định tiếp theo.
*   **GRU (Gated Recurrent Unit):** Là biến thể rút gọn của LSTM, lược bỏ cell state giúp giảm số lượng tham số cần học. Nhờ đó, GRU huấn luyện nhanh hơn, hội tụ tốt trên các tập dữ liệu nhỏ hoặc thưa thớt (sparse), giảm thiểu tối đa rủi ro Overfitting.
*   **Transformer Encoder:** Tận dụng cơ chế tự chú ý (Self-Attention) để liên kết trực tiếp tất cả sản phẩm trong chuỗi mà không phụ thuộc tuần tự bước đi. Điều này giúp Transformer cực kỳ nhạy bén trong việc bắt được các pha bẻ hướng sở thích đột ngột của khách hàng. Việc train song song giúp hệ thống luôn chọn được mô hình phù hợp nhất với phân phối dữ liệu tại mỗi thời điểm cập nhật.

### Q14: Tập dữ liệu (dataset) huấn luyện có bao nhiêu dòng?
*   **Đặc tính động:** Quy mô tập dữ liệu không cố định mà thay đổi linh hoạt theo số lượng khách hàng thực tế và cấu hình tham số khi chạy sinh dữ liệu mẫu.
*   **Tính toán quy mô mặc định:** Với cấu hình mặc định (50 người dùng giả lập và tối đa 80 hành động cho mỗi người dùng), hệ thống sinh ra khoảng **3,000 đến 4,000 dòng hành vi** tương tác lưu trữ trong cơ sở dữ liệu.
*   **Cơ cấu dữ liệu:** Bảng `UserBehavior` sẽ chứa toàn bộ số dòng hành vi này. Trong đó hành vi `view` chiếm tỷ lệ lớn nhất (khoảng 50-60%), tiếp theo là các hành vi `click` (20%), `add_to_cart` (10-15%), và `purchase` (5-10%).
*   **Khả năng mở rộng:** Khi hệ thống vận hành thực tế hoặc khi chạy lệnh sinh dữ liệu với quy mô lớn hơn (ví dụ: `--num-users 500 --actions-per-user 100`), số lượng dòng dữ liệu huấn luyện có thể dễ dàng đạt ngưỡng **40,000 đến 50,000 dòng**.

### Q15: Quy trình sinh dữ liệu hành vi mẫu (Seed Behavior Data) chi tiết ra sao?
Quy trình sinh dữ liệu mẫu giả lập hành vi thực tế thông qua các bước logic chặt chẽ:
1.  **Lấy thông tin nền tảng:** Hệ thống truy vấn API của `customer-service` để lấy ID khách hàng thực tế và `product-service` để lấy thông tin sản phẩm cùng danh mục. Nếu hai dịch vụ này ngoại tuyến, hệ thống tự động sử dụng danh mục sản phẩm tĩnh gồm 30 cuốn sách/thiết bị mẫu và sinh 50 ID khách hàng giả lập.
2.  **Thiết lập sở thích (Preferences):** Với mỗi người dùng, hệ thống chọn ngẫu nhiên ra từ 1 đến 3 danh mục ưa thích để làm "gu mua sắm". Khi sinh chuỗi tương tác, hệ thống sẽ ưu tiên chọn các sản phẩm nằm trong danh mục ưa thích này với **xác suất 75%**, còn 25% cơ hội sẽ chọn sản phẩm ngẫu nhiên ngoài danh mục ưa thích để tạo độ nhiễu thực tế.
3.  **Mô phỏng phễu hành vi (Session Funnel):** Tạo ra từ 3 đến 8 phiên truy cập độc lập cho mỗi user. Trong mỗi phiên, độ dài chuỗi hành động ngẫu nhiên từ 4 đến 15 bước được điều phối theo mô hình phễu chuyển đổi:
    *   Bắt đầu bằng `view`.
    *   Từ `view`, có 45% cơ hội chuyển sang `click` sản phẩm, 55% tiếp tục `view` sản phẩm khác.
    *   Từ `click`, có 35% cơ hội sẽ `add_to_cart` sản phẩm đó, 65% quay lại `view` sản phẩm khác.
    *   Từ `add_to_cart`, có 50% cơ hội sẽ thực hiện mua hàng (`purchase`), 50% quay lại `view` sản phẩm khác.
    *   Từ `purchase`, hành động tiếp theo bắt buộc phải là `view` sản phẩm khác (mở ra chu trình mua sắm mới).
4.  **Tạo tương tác lặp lại (Re-engagement):** Sau chuỗi phiên duyệt chính, hệ thống tự động chèn thêm từ 1 đến 3 hành động `view` ngẫu nhiên hướng vào các sản phẩm người dùng đã tương tác gần nhất trong chuỗi để mô phỏng hành vi xem lại đồ cũ trước khi rời trang.
5.  **Ghi nhận dữ liệu:** Toàn bộ chuỗi hành vi được lưu đồng thời vào bảng `UserBehavior` và phân phối tương ứng sang các bảng `ViewEvent`, `PurchaseEvent` trong cơ sở dữ liệu.

### Q16: Lệnh cụ thể nào được dùng để sinh dữ liệu hành vi và thực hiện huấn luyện?
Hệ thống sử dụng một Django management command tích hợp để kiểm soát toàn bộ quy trình:
*   **Huấn luyện toàn bộ (Mặc định tự động sinh dữ liệu mẫu trước, huấn luyện AI sau):**
    ```bash
    python manage.py train_ai
    ```
*   **Chỉ sinh dữ liệu hành vi mẫu (Bỏ qua bước huấn luyện mô hình):**
    ```bash
    python manage.py train_ai --seed-only
    ```
*   **Chỉ thực hiện huấn luyện AI (Giữ nguyên dữ liệu cũ trong cơ sở dữ liệu, không sinh thêm dữ liệu mới):**
    ```bash
    python manage.py train_ai --train-only
    ```
*   **Xóa sạch các bản ghi hành vi cũ trước khi sinh dữ liệu mới để tránh trùng lặp:**
    ```bash
    python manage.py train_ai --clear-behaviors
    ```
*   **Cấu hình chi tiết số lượng người dùng giả lập, số lượng hành vi tối đa và số vòng lặp huấn luyện (Epochs):**
    ```bash
    python manage.py train_ai --num-users 150 --actions-per-user 100 --epochs 40
    ```
