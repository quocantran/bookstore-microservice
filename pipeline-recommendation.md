# Recommendation Pipeline — Mô tả chi tiết luồng xử lý

## Tổng quan

Hệ thống Recommendation sử dụng **Hybrid AI Engine** kết hợp 3 nguồn tín hiệu:

```
UserBehavior DB → Train 3 Models (LSTM + GRU + Transformer) → Chọn best
                → Build Neo4j Knowledge Graph
                → Build FAISS Semantic Index
                            ↓
User truy cập Dashboard → Hybrid Engine (0.4×LSTM + 0.35×Graph + 0.25×RAG)
                        → Personalization Boost → Top-K Recommendations
```

**Files liên quan:**
- `app/ai/train_ai.py` (581 dòng) — LSTMService: train, predict, benchmark 3 models
- `app/ai/model_lstm.py` (119 dòng) — LSTMRecommender class + training loop
- `app/ai/model_gru.py` (115 dòng) — GRURecommender class + training loop
- `app/ai/model_transformer.py` (128 dòng) — TransformerRecommender class + training loop
- `app/ai/graph_service.py` (290 dòng) — Neo4jService: build graph, traversal queries
- `app/ai/hybrid.py` (165 dòng) — hybrid_recommend(), hybrid_similar()
- `app/views.py` (649 dòng) — API endpoints: train, recommend, record behavior
- `app/models.py` (88 dòng) — ViewEvent, PurchaseEvent, UserBehavior, ChatSession

---

## 1. Data Models — 3 bảng hành vi

### 1.1 UserBehavior (bảng chính cho AI)
```python
class UserBehavior(Model):
    user_id = IntegerField()          # ID khách hàng (bắt buộc)
    product_id = IntegerField()       # ID sản phẩm
    action = CharField(max_length=20) # view | click | search | add_to_cart | purchase
    timestamp = DateTimeField(auto_now_add=True)
    # Index: (user_id, timestamp) — tối ưu query sequence theo thời gian
```
**Vai trò:** Nguồn dữ liệu chính cho LSTM training (sequence) và Neo4j graph (weighted edges).

### 1.2 ViewEvent (bảng legacy)
```python
class ViewEvent(Model):
    customer_id = IntegerField(null=True)  # Nullable → track anonymous users
    product_id = IntegerField()
    created_at = DateTimeField(auto_now_add=True)
```
**Vai trò:** Tính trending (SP xem nhiều trong N ngày), chatbot personalization.

### 1.3 PurchaseEvent (bảng legacy)
```python
class PurchaseEvent(Model):
    customer_id = IntegerField()
    product_id = IntegerField()
    order_id = IntegerField()          # ← UserBehavior KHÔNG có field này
    created_at = DateTimeField(auto_now_add=True)
```
**Vai trò:** Co-purchase detection (SP mua cùng đơn qua `order_id`), exclude SP đã mua khỏi gợi ý.

### 1.4 Ghi dữ liệu đồng bộ
Khi frontend gọi API, hệ thống ghi **cả 2 bảng** đồng thời:
```python
# POST /api/recommendations/record-purchase/
PurchaseEvent.objects.create(customer_id=uid, product_id=pid, order_id=oid)
UserBehavior.objects.create(user_id=uid, product_id=pid, action='purchase')

# POST /api/recommendations/record-view/
ViewEvent.objects.create(customer_id=uid, product_id=pid)
UserBehavior.objects.create(user_id=uid, product_id=pid, action='view')

# POST /api/ai/record-behavior/ — endpoint mới cho mọi loại action
UserBehavior.objects.create(user_id=uid, product_id=pid, action='add_to_cart')
```

---

## 2. Training Pipeline — POST /api/ai/train/

Endpoint `TrainModelView` (`views.py` dòng 540–587) chạy **3 bước tuần tự**:

```
Step 1: Train LSTM/GRU/Transformer → So sánh → Chọn best → Save .pth
Step 2: Build Neo4j Knowledge Graph → Nodes + Weighted Edges + SIMILAR
Step 3: Build FAISS Vector Index → Encode products → Save .index
```

### 2.1 Step 1 — Train Sequence Models (`train_ai.py`)

#### 2.1.1 Chuẩn bị dữ liệu
```python
# Lấy toàn bộ UserBehavior từ DB
behaviors = UserBehavior.objects.all().values('user_id', 'product_id', 'action', 'timestamp')

# Nhóm theo user, sắp xếp theo thời gian
user_seqs = defaultdict(list)
for b in sorted(behaviors, key=lambda i: (i['user_id'], str(i['timestamp']))):
    user_seqs[b['user_id']].append({'product_id': b['product_id'], 'action': b['action']})
```

#### 2.1.2 Build sequences (sliding window)
```python
ACTION_MAP = {'view': 1, 'click': 2, 'search': 3, 'add_to_cart': 4, 'purchase': 5}
seq_len = 10  # Chiều dài chuỗi input

# Với mỗi user có >= 2 hành vi:
for i in range(1, len(seq)):
    window = seq[max(0, i-seq_len) : i]           # Lấy tối đa 10 hành vi gần nhất
    X_prod = [product_to_idx[item['product_id']]]  # Chuỗi product index
    X_act  = [ACTION_MAP[item['action']]]           # Chuỗi action index
    y      = product_to_idx[seq[i]['product_id']]   # Target: SP tiếp theo
    # Padding bên trái nếu window < seq_len
```

**Ví dụ 1 sample:**
```
X_prod: [0, 0, 0, 0, 0, 0, 3, 7, 12, 5]   ← 4 padding + 6 SP đã tương tác
X_act:  [0, 0, 0, 0, 0, 0, 1, 2, 4,  5]   ← view, click, add_cart, purchase
y:      8                                    ← SP tiếp theo user sẽ tương tác
```

#### 2.1.3 Train/Val/Test Split
```python
# 70% train / 15% validation / 15% test
train_test_split(X, y, test_size=0.30)  # → 70% train, 30% tmp
train_test_split(tmp, test_size=0.50)   # → 15% val, 15% test
```

#### 2.1.4 Class Weights (xử lý imbalanced data)
```python
class_counts = np.bincount(y_data)        # Đếm số lần mỗi SP xuất hiện làm target
weights = 1.0 / class_counts              # Inverse frequency
weights[0] = 0.0                          # Padding index không tính
class_weights = weights / weights.sum() * len(weights)  # Normalize
# → SP ít xuất hiện nhận weight cao hơn, tránh model bias về SP phổ biến
```

---

## 3. Kiến trúc 3 Models

### 3.1 LSTM Recommender (`model_lstm.py`)
```python
class LSTMRecommender(nn.Module):
    product_emb = Embedding(num_products+1, 32, padding_idx=0)  # Product vector
    action_emb  = Embedding(6, 8, padding_idx=0)                # Action vector
    # Concat: 32 + 8 = 40 chiều
    lstm = LSTM(input=40, hidden=64, num_layers=2, dropout=0.3, batch_first=True)
    fc   = Linear(64, num_products+1)                           # Output logits

    def forward(x_prod, x_act):
        emb = concat(product_emb(x_prod), action_emb(x_act))   # [batch, seq, 40]
        out, _ = lstm(emb)                                       # [batch, seq, 64]
        return fc(out[:, -1, :])                                 # [batch, num_products+1]
```
**Đặc điểm:** 2-layer LSTM, Forget/Input/Output gates giữ long-term memory, ~50K params.

### 3.2 GRU Recommender (`model_gru.py`)
```python
class GRURecommender(nn.Module):
    # Cùng kiến trúc embedding như LSTM
    product_emb = Embedding(num_products+1, 32, padding_idx=0)
    action_emb  = Embedding(6, 8, padding_idx=0)
    gru  = GRU(input=40, hidden=64, num_layers=2, dropout=0.3, batch_first=True)
    fc   = Linear(64, num_products+1)
```
**Đặc điểm:** Ít tham số hơn LSTM (không có cell state, chỉ có Reset + Update gates). Hội tụ nhanh hơn trên dataset nhỏ, ít overfitting.

### 3.3 Transformer Recommender (`model_transformer.py`)
```python
class TransformerRecommender(nn.Module):
    product_emb   = Embedding(num_products+1, 64, padding_idx=0)  # Lớn hơn LSTM (64 vs 32)
    action_emb    = Embedding(6, 8, padding_idx=0)
    # d_model = 64 + 8 = 72
    pos_embedding = Embedding(seq_len=10, d_model=72)             # Learnable positional encoding
    encoder       = TransformerEncoder(
        TransformerEncoderLayer(d_model=72, nhead=2, dim_feedforward=128, dropout=0.4),
        num_layers=1
    )
    fc = Linear(72, num_products+1)

    def forward(x_prod, x_act):
        pos = arange(seq_len).expand(batch, -1)
        emb = concat(product_emb(x_prod), action_emb(x_act))  # [batch, 10, 72]
        emb = emb + pos_embedding(pos)                          # Cộng positional
        out = encoder(emb)                                       # Self-attention
        return fc(out[:, -1, :])                                 # [batch, num_products+1]
```

**Đặc điểm:**
- `embedding_dim=64` (lớn hơn LSTM/GRU=32) bù cho chỉ 1 encoder layer
- `dropout=0.4` (cao hơn LSTM/GRU=0.3) vì self-attention dễ memorize dataset nhỏ
- **Learnable positional encoding** thay vì sinusoidal — phù hợp sequence ngắn (10 steps)
- `nhead=2` — 2 attention heads, mỗi head 36 chiều (72/2)

### 3.4 So sánh 3 Models

| Tiêu chí | LSTM | GRU | Transformer |
|----------|------|-----|-------------|
| Embedding dim | 32 | 32 | 64 |
| Hidden dim | 64 | 64 | 128 (feedforward) |
| Input dim | 40 | 40 | 72 |
| Layers | 2 LSTM layers | 2 GRU layers | 1 encoder layer |
| Dropout | 0.3 | 0.3 | 0.4 |
| Gates | Forget+Input+Output | Reset+Update | Self-Attention |
| Positional info | Implicit (sequential) | Implicit | Explicit (pos_embedding) |
| Ưu điểm | Long-term memory tốt | Nhanh, ít params | Capture global patterns |
| Nhược điểm | Chậm hơn GRU | Kém hơn LSTM ở long seq | Dễ overfit dataset nhỏ |

---

## 4. Training Loop — Chi tiết cơ chế train

### 4.1 Pipeline chung cho cả 3 models
```python
optimizer = Adam(lr=0.001, weight_decay=1e-4)          # L2 regularization
criterion = CrossEntropyLoss(weight=class_weights, label_smoothing=0.1)
scheduler = ReduceLROnPlateau(mode='min', patience=3, factor=0.5)
```

### 4.2 Mỗi epoch
```
Training phase:
  for batch in train_loader:
    logits = model(x_prod, x_act)          # Forward pass
    loss = criterion(logits, targets)       # Weighted CE + label smoothing
    loss.backward()                         # Backpropagation
    clip_grad_norm_(params, max_norm=1.0)   # Gradient clipping (tránh exploding)
    optimizer.step()                        # Update weights

Validation phase:
  for batch in val_loader:
    logits = model(x_prod, x_act)
    val_loss = criterion(logits, targets)
    hitrate@5 = (topk(logits, 5) contains target).mean()   # Metric chính
  scheduler.step(val_loss)                  # Giảm LR nếu val_loss plateau
```

### 4.3 Early Stopping
```python
# Điều kiện: HitRate@5 không cải thiện sau `patience=7` epochs
# Tie-break: nếu HitRate@5 bằng nhau → chọn model có val_loss thấp hơn
if cur_hitrate5 > best_hitrate5 or (same_hitrate and val_loss < best_val_loss):
    save_best_state()
    epochs_no_improve = 0
else:
    epochs_no_improve += 1
    if epochs_no_improve >= 7: break  # Stop
```

### 4.4 Benchmark & Model Selection
```python
# Train cả 3 models trên cùng dataset
for name in ['lstm', 'gru', 'transformer']:
    model = build_model(name)
    train(model, train_loader, val_loader)
    test_metrics = evaluate(model, test_loader)
    benchmark[name] = {hitrate@5, hitrate@10, ndcg@5, ndcg@10, test_acc, test_loss}

# Chọn model có HitRate@5 cao nhất trên validation set
best_model = max(benchmark, key=lambda m: benchmark[m]['hitrate@5'])
torch.save(best_state, 'ai_models/lstm_recommender.pth')
json.dump(metadata, 'ai_models/lstm_metadata.json')  # Lưu cả architecture name
```

### 4.5 Evaluation Metrics
- **HitRate@K**: Target product có nằm trong top-K predictions không? (binary, 0 hoặc 1)
- **NDCG@K**: Target nằm ở vị trí nào trong top-K? Vị trí cao hơn → score cao hơn (`1/log2(rank+2)`)
- **Confusion Matrix**: Visualize bằng seaborn heatmap, lưu `reports/confusion_matrix_best_model.png`

### 4.6 Training Artifacts (output)
```
ai_models/
├── lstm_recommender.pth              # Best model weights
├── lstm_metadata.json                # product_to_idx, architecture, benchmark
├── reports/
│   ├── dataset_action_distribution.png
│   ├── dataset_sequence_length_distribution.png
│   ├── dataset_preview_20_rows.png
│   ├── class_distribution.png
│   ├── training_curves_lstm.png
│   ├── training_curves_gru.png
│   ├── training_curves_transformer.png
│   ├── model_comparison_accuracy_loss_val_metrics.png
│   ├── topk_metrics_comparison.png
│   └── confusion_matrix_best_model.png
```

---

## 5. Neo4j Knowledge Graph (`graph_service.py`)

### 5.1 Graph Schema
```
Nodes:
  • User     {id}
  • Product  {id, name, price, category}
  • Category {id, name}

Edges:
  • (User)-[:VIEWED {count, weight}]→(Product)         weight = 1 × count
  • (User)-[:ADDED_TO_CART {count, weight}]→(Product)   weight = 3 × count
  • (User)-[:PURCHASED {count, weight}]→(Product)       weight = 5 × count
  • (Product)-[:BELONGS_TO]→(Category)
  • (Product)-[:SIMILAR {score, reason}]→(Product)      Bidirectional
```

### 5.2 Build Graph (chạy trong POST /api/ai/train/)
```python
# 1. Clear existing → CREATE constraints (UNIQUE on id)
# 2. Create Category nodes từ product-service API
# 3. Create Product nodes + BELONGS_TO edges
# 4. Aggregate behaviors per user per product:
user_product_actions[uid][pid] = {'view': count, 'add_to_cart': count, 'purchase': count}
# 5. Create User nodes + weighted behavior edges
# 6. Build SIMILAR edges (2 cách)
```

### 5.3 SIMILAR Edges — 2 nguồn
**Cách 1 — Same Category (score=1.0):**
```cypher
MATCH (p1:Product)-[:BELONGS_TO]->(c:Category)<-[:BELONGS_TO]-(p2:Product)
WHERE p1.id < p2.id
CREATE (p1)-[:SIMILAR {score: 1.0, reason: 'same_category'}]->(p2)
CREATE (p2)-[:SIMILAR {score: 1.0, reason: 'same_category'}]->(p1)
```

**Cách 2 — Co-purchase Pattern (score = co_buyers × 0.5):**
```cypher
MATCH (u:User)-[:PURCHASED]->(p1:Product), (u)-[:PURCHASED]->(p2:Product)
WHERE p1.id < p2.id
WITH p1, p2, COUNT(u) AS co_buyers
MERGE (p1)-[s:SIMILAR]->(p2)
  ON CREATE SET s.score = co_buyers * 0.5, s.reason = 'co_purchase'
  ON MATCH SET s.score = s.score + co_buyers * 0.5
```
VD: 3 users cùng mua SP A và B → A↔B SIMILAR score = 1.5 (3×0.5).

### 5.4 Graph Traversal — User Recommendations
```cypher
MATCH (u:User {id: $uid})-[r:PURCHASED|VIEWED|ADDED_TO_CART]->(p:Product)
      -[s:SIMILAR]->(rec:Product)
WHERE NOT EXISTS { MATCH (u)-[:PURCHASED]->(rec) }   -- Loại SP đã mua
WITH rec, SUM(r.weight * s.score) AS total_score
RETURN rec ORDER BY total_score DESC LIMIT $limit
```
**Ý nghĩa:** User → SP đã tương tác → SIMILAR → SP mới. Score = Σ(behavior_weight × similarity_score).

---

## 6. Hybrid Engine (`hybrid.py`)

### 6.1 Công thức
```
final_score = 0.40 × lstm_score + 0.35 × graph_score + 0.25 × rag_score
```

### 6.2 Luồng `hybrid_recommend()`
```python
def hybrid_recommend(user_id, product_sequence, query, limit, exclude_ids):
    all_scores = {}  # pid → {lstm: x, graph: y, rag: z}

    # 1. LSTM — nếu có product_sequence
    lstm_results = lstm_service.predict(product_sequence, top_k=limit*3)
    # → [(pid, probability), ...]

    # 2. Graph — nếu có user_id
    graph_results = neo4j_service.get_user_recommendations(user_id, limit=limit*3)
    # → [(pid, total_score), ...]

    # 3. RAG — nếu có query text
    rag_results = rag_service.search(query, top_k=limit*3)
    # → [(meta, similarity_score), ...]

    # Normalize mỗi nguồn về [0, 1]: score / max_score
    # Combine: 0.4×lstm + 0.35×graph + 0.25×rag
    # Sort descending, return top-limit
```

### 6.3 `hybrid_similar()` — SP tương tự
```python
# Khi user xem 1 SP → tìm SP tương tự
# Chỉ dùng Graph + RAG (không cần user sequence):
final_score = 0.6 × graph_score + 0.4 × rag_score
```

### 6.4 Tại sao cần Hybrid?
| Model đơn lẻ | Hạn chế |
|--------------|---------|
| LSTM only | Cold-start (user mới không có sequence) |
| Graph only | Chỉ biết quan hệ đã có, không hiểu ngữ nghĩa SP |
| RAG only | Không biết hành vi cá nhân user |
| **Hybrid** | **Bù trừ lẫn nhau:** LSTM dự đoán sequence → Graph mở rộng qua quan hệ → RAG bổ sung semantic |

---

## 7. Luồng User nhận Recommend khi truy cập Dashboard

### 7.1 Flow hoàn chỉnh
```
Customer mở trang chủ
  │
  ├─ Frontend gọi: GET /api/recommendations/customer/{customer_id}/?limit=6
  │
  ├─ Backend (CustomerRecommendationsView):
  │   ├─ Lấy purchased_ids từ PurchaseEvent (để exclude)
  │   ├─ Lấy viewed_ids từ ViewEvent
  │   ├─ Lấy recent 20 product_ids từ UserBehavior (order by -timestamp)
  │   ├─ Build user_profile: Counter({'domain:electronics': 5, 'category:laptops': 3, ...})
  │   │
  │   ├─ Nếu user có behavior data:
  │   │   ├─ Gọi hybrid_recommend(user_id, product_sequence=recent, exclude=purchased)
  │   │   ├─ Hybrid trả về [{product_id, score, sources: {lstm, graph, rag}}]
  │   │   ├─ Personalization boost: ai_score + profile_match × 0.2 - rank × 0.001
  │   │   ├─ Sort by final_score → fetch product details → return top-6
  │   │   └─ Nếu hybrid fail → fallback
  │   │
  │   └─ Fallback (user mới hoặc hybrid fail):
  │       ├─ Profile-based: lọc SP cùng domain/category user đã xem → sort by boost
  │       ├─ Collaborative: co-purchase từ PurchaseEvent
  │       └─ Random: lấy SP bất kỳ nếu vẫn thiếu
  │
  └─ Frontend hiển thị: "Gợi ý cho bạn" section trên dashboard
```

### 7.2 Personalization Boost trong views.py
```python
def _personalization_boost(product, user_profile):
    tags = _product_tags(product)  # {'domain:electronics', 'category:laptops'}
    return sum(user_profile.get(tag, 0) for tag in tags)

# Trong CustomerRecommendationsView:
for item in hybrid_results:
    ai_score = item['score']
    boost = _personalization_boost(product, user_profile)
    final_score = ai_score + boost * 0.2 - rank * 0.001  # rank tie-break
```

---

## 8. Impact Analysis — Khi customer tương tác sản phẩm

### 8.1 Customer VIEW 1 product
```
Frontend gọi: POST /api/recommendations/record-view/
  ├─ ViewEvent.create(customer_id, product_id)     ← Legacy table
  ├─ UserBehavior.create(user_id, product_id, action='view')  ← AI table
  │
  Ảnh hưởng ngay lập tức:
  ├─ Trending: ViewEvent count tăng → SP có thể lên Popular
  ├─ Chatbot: viewed_pids thêm SP → user_profile thay đổi → FAISS search boost
  │
  Ảnh hưởng sau khi retrain:
  ├─ LSTM: view event thêm vào sequence → model học pattern mới
  ├─ Neo4j: VIEWED edge weight += 1 (α=1, thấp nhất)
  └─ Hybrid: graph_score thay đổi nhẹ
```
**Trọng số ảnh hưởng:** Thấp nhất (weight=1). View chỉ thể hiện "đã xem", chưa chắc quan tâm.

### 8.2 Customer ADD TO CART 1 product
```
Frontend gọi: POST /api/ai/record-behavior/ {action: 'add_to_cart'}
  ├─ UserBehavior.create(user_id, product_id, action='add_to_cart')
  │
  Ảnh hưởng sau khi retrain:
  ├─ LSTM: action_emb(4) cho add_to_cart → model phân biệt với view
  ├─ Neo4j: ADDED_TO_CART edge weight += 3 (β=3, trung bình)
  └─ Hybrid: graph_score tăng đáng kể (×3 so với view)
```
**Trọng số ảnh hưởng:** Trung bình (weight=3). Add to cart = intent mua khá rõ.

### 8.3 Customer PURCHASE 1 product
```
Frontend gọi: POST /api/recommendations/record-purchase/
  ├─ PurchaseEvent.create(customer_id, product_id, order_id)  ← Có order_id
  ├─ UserBehavior.create(user_id, product_id, action='purchase')
  │
  Ảnh hưởng ngay lập tức:
  ├─ Exclude: SP này bị loại khỏi recommendations (purchased_ids)
  ├─ Co-purchase: nếu đơn hàng có nhiều SP → PurchaseEvent liên kết qua order_id
  │
  Ảnh hưởng sau khi retrain:
  ├─ LSTM: action_emb(5) cho purchase → signal mạnh nhất
  ├─ Neo4j: PURCHASED edge weight += 5 (γ=5, cao nhất)
  ├─ Neo4j SIMILAR: co-purchase pattern → tạo/tăng SIMILAR edge giữa các SP
  ├─ Chatbot: purchased_pids → giảm boost ×0.3 (tránh gợi ý lại SP đã mua)
  └─ Hybrid: SP đã mua bị exclude hoàn toàn khỏi kết quả
```
**Trọng số ảnh hưởng:** Cao nhất (weight=5). Purchase = strong intent, ảnh hưởng nhiều nhất.

### 8.4 Tóm tắt trọng số

| Hành vi | Weight | Ảnh hưởng LSTM | Ảnh hưởng Neo4j | Ảnh hưởng Recommend |
|---------|--------|---------------|-----------------|---------------------|
| View | 1 | Thêm vào sequence (action_emb=1) | VIEWED edge +1 | Nhẹ |
| Click | 2 | action_emb=2 | Gộp chung VIEWED | Nhẹ |
| Search | 3 | action_emb=3 | Không tạo edge | Chỉ LSTM |
| Add to Cart | 4 | action_emb=4 | ADDED_TO_CART +3 | Trung bình |
| Purchase | 5 | action_emb=5 | PURCHASED +5, SIMILAR tăng | Cao + Exclude |

---

## 9. Recommend sản phẩm mới dựa trên behavior — Cơ chế chi tiết

### 9.1 Ví dụ cụ thể
```
User #1 behavior sequence:
  1. View  Laptop A        → action_emb(1)
  2. Click Laptop A        → action_emb(2)
  3. View  Laptop B        → action_emb(1)
  4. Add_cart Laptop A     → action_emb(4)
  5. Purchase Laptop A     → action_emb(5)
  6. View  Phone X         → action_emb(1)

Khi user truy cập Dashboard:

LSTM predict:
  Input: [LaptopA, LaptopA, LaptopB, LaptopA, LaptopA, PhoneX] + actions
  → Softmax → Top predictions: [PhoneY: 0.35, LaptopC: 0.28, CaseX: 0.15, ...]

Neo4j traversal:
  User#1 -[:PURCHASED]→ LaptopA -[:SIMILAR]→ LaptopC (same_category, score=1.0)
  User#1 -[:VIEWED]→ PhoneX -[:SIMILAR]→ PhoneY (same_category, score=1.0)
  User#1 -[:PURCHASED]→ LaptopA -[:SIMILAR]→ CaseZ (co_purchase, score=0.5)
  → Scores: LaptopC=5.0, PhoneY=1.0, CaseZ=2.5 (weight×similarity)

RAG semantic: (không có query text → skip)

Hybrid combine (exclude LaptopA vì đã mua):
  PhoneY:  0.4×0.35 + 0.35×(1/5) + 0.25×0 = 0.21
  LaptopC: 0.4×0.28 + 0.35×(5/5) + 0.25×0 = 0.462
  CaseZ:   0.4×0.15 + 0.35×(2.5/5)+ 0.25×0 = 0.235
  → Sorted: LaptopC (0.46) > CaseZ (0.24) > PhoneY (0.21)
```

### 9.2 Cold Start — User mới
```
User mới (không có behavior) → Hybrid LSTM + Graph đều trống
  → Fallback: Profile-based (nếu có vài view) hoặc Popular products
  → Khi user bắt đầu view/purchase → sequence tích lũy → Hybrid hoạt động sau retrain
```

---

## 10. API Endpoints tổng hợp

| Endpoint | Method | Chức năng |
|----------|--------|-----------|
| `/api/ai/train/` | POST | Train 3 models + Build graph + Build FAISS |
| `/api/ai/recommend/?user_id=1` | GET | Hybrid recommend cho user |
| `/api/ai/recommend/` | POST | Hybrid recommend với custom params |
| `/api/ai/record-behavior/` | POST | Ghi UserBehavior (view/click/cart/purchase) |
| `/api/ai/seed-behavior/` | POST | Tạo synthetic data cho testing |
| `/api/ai/status/` | GET | Check trạng thái LSTM, Graph, FAISS |
| `/api/recommendations/customer/{id}/` | GET | Personalized recommend (hybrid + fallback) |
| `/api/recommendations/products/{id}/similar/` | GET | SP tương tự (hybrid_similar) |
| `/api/recommendations/popular/` | GET | Trending/popular products |
| `/api/recommendations/record-view/` | POST | Ghi ViewEvent + UserBehavior |
| `/api/recommendations/record-purchase/` | POST | Ghi PurchaseEvent + UserBehavior |

---

## 11. Trả lời nhanh — Câu hỏi vấn đáp (30 giây)

**Q1: Hệ thống train bao nhiêu model? Chọn best bằng cách nào?**
→ 3 models: LSTM, GRU, Transformer. Train trên cùng dataset, so sánh HitRate@5 trên validation set, chọn model cao nhất. Lưu 1 file `.pth` duy nhất.

**Q2: Dual Embedding là gì? Tại sao cần?**
→ Mỗi timestep nhận 2 embeddings: product_emb (32d) + action_emb (8d) = 40d. Giúp model phân biệt view SP A (quan tâm nhẹ) vs purchase SP A (quan tâm mạnh).

**Q3: Neo4j trọng số behavior edges bao nhiêu?**
→ view=1, add_to_cart=3, purchase=5. Purchase cao nhất vì intent mua mạnh nhất.

**Q4: Hybrid Recommendation công thức?**
→ `final_score = 0.4×LSTM + 0.35×Graph + 0.25×RAG`. Normalize mỗi nguồn về [0,1] trước khi combine.

**Q5: Khi user purchase 1 SP thì recommend thay đổi gì?**
→ SP bị exclude khỏi kết quả (không gợi ý lại). Neo4j thêm PURCHASED edge (weight=5). Co-purchase pattern tạo SIMILAR edges mới. Chatbot giảm boost ×0.3.

**Q6: Cold start user mới xử lý thế nào?**
→ Hybrid trả về rỗng → Fallback: profile-based (nếu có view) → Collaborative filtering → Popular/random products.

**Q7: SIMILAR edges trong Neo4j xây bằng cách nào?**
→ 2 cách: (1) Same category → score=1.0; (2) Co-purchase (users cùng mua 2 SP) → score = co_buyers × 0.5.

**Q8: Early stopping dựa vào metric nào?**
→ HitRate@5 trên validation set. Patience=7 epochs. Tie-break bằng val_loss thấp hơn.

**Q9: Transformer khác gì LSTM/GRU trong hệ thống?**
→ embedding_dim=64 (vs 32), dropout=0.4 (vs 0.3), 1 encoder layer, learnable positional encoding, nhead=2. Dễ overfit dataset nhỏ nhưng capture global patterns tốt.

**Q10: `hybrid_similar()` khác `hybrid_recommend()` thế nào?**
→ `hybrid_similar`: tìm SP tương tự 1 SP cụ thể, dùng Graph + RAG (0.6/0.4), không cần user sequence. `hybrid_recommend`: gợi ý cho user, dùng cả 3 nguồn (0.4/0.35/0.25).

**Q11: Training artifacts gồm những gì?**
→ `lstm_recommender.pth` (weights), `lstm_metadata.json` (mapping + benchmark), `reports/` (10 biểu đồ: training curves, confusion matrix, topk comparison, dataset distribution).

**Q12: Personalization boost trong views.py hoạt động thế nào?**
→ Build user_profile từ domain/category đã view+purchase. Boost SP cùng domain/category: `ai_score + boost × 0.2`. Giữ AI ranking signal, tăng nhẹ SP phù hợp sở thích user.
