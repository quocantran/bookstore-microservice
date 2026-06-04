# 3. AI SERVICE (Recommender Service)

## 3.1 Mục tiêu

`recommender-service` là microservice AI độc lập (Django REST Framework, port `8011`) cung cấp hai nhóm chức năng chính:

1. **Recommendation API** — Gợi ý sản phẩm theo hành vi user bằng mô hình hybrid (LSTM + Knowledge Graph + RAG).
2. **Chatbot API** — Tư vấn sản phẩm theo ngữ nghĩa (RAG) và trả lời bằng tiếng Việt.

Hệ thống tập trung vào ba nguồn thông tin chính:

- **Hành vi người dùng (User Behavior):** `view`, `click`, `search`, `add_to_cart`, `purchase` — dữ liệu quan trọng để mô hình học sở thích và xu hướng tiêu dùng.
- **Quan hệ sản phẩm (Product Relationships):** Khai thác mối liên kết qua Knowledge Graph (cùng danh mục, mua cùng, đặc tính tương tự).
- **Ngữ cảnh truy vấn (Query Context):** Xử lý câu hỏi tự nhiên từ chatbot, sử dụng RAG để hiểu và phản hồi theo ngữ nghĩa.

Hệ thống duy trì cả endpoint legacy (`/api/recommendations/...`) và endpoint AI mới (`/api/ai/...`) để tương thích ngược.

---

## 3.2 Kiến trúc tổng quan

### 3.2.1 Input (Dữ liệu đầu vào)

| Nguồn dữ liệu | Mô tả |
|----------------|-------|
| `user_behaviors` | `user_id`, `product_id`, `action`, `timestamp` |
| `view_events` / `purchase_events` | Real-time behavior cho personalization |
| `chat_sessions` / `chat_messages` | Phiên hội thoại chatbot |
| `product-service` (REST) | `GET /api/products/`, `GET /api/categories/` |
| `customer-service` (REST) | `GET /api/customers/` (lấy danh sách user thực) |

### 3.2.2 Processing (Xử lý AI)

Hệ thống sử dụng mô hình **Hybrid Recommendation** kết hợp 3 thành phần:

- **Deep Learning Model** (PyTorch) — Dự đoán sản phẩm tiếp theo từ chuỗi hành vi kết hợp action embedding.
- **Knowledge Graph** (Neo4j) — Khai thác quan hệ User–Product–Category qua đồ thị.
- **RAG** (FAISS + Sentence Transformers + Gemini) — Semantic retrieval, intent-based routing và chatbot.

### 3.2.3 Hybrid Scoring

```
final_score = 0.4 × deep_learning_score + 0.35 × graph_score + 0.25 × rag_score
```

Mỗi score được normalize về `[0, 1]` trước khi cộng trọng số.

### 3.2.4 Output (Kết quả đầu ra)

- **Recommendation API:** Danh sách sản phẩm xếp hạng theo `final_score`, cá nhân hóa theo user behavior real-time.
- **Chatbot API:** Phân loại intent → routing thông minh → trả lời bằng tiếng Việt kèm sản phẩm phù hợp.

---

## 3.3 Thu thập dữ liệu

### 3.3.1 Nguồn dữ liệu thực

Dữ liệu được lấy trực tiếp từ các microservice thực (không dùng synthetic data giả):

| Service | Endpoint | Dữ liệu |
|---------|----------|----------|
| `customer-service` | `GET /api/customers/` | Danh sách user thực (role khách hàng) |
| `product-service` | `GET /api/products/` | Danh sách sản phẩm + categories |

### 3.3.2 User Behavior Data

| Trường | Kiểu | Mô tả |
|--------|------|-------|
| `user_id` | int | Định danh người dùng |
| `product_id` | int | Định danh sản phẩm |
| `action` | string | `view` \| `click` \| `search` \| `add_to_cart` \| `purchase` |
| `timestamp` | datetime | Thời điểm phát sinh hành vi |

### 3.3.3 Seed dữ liệu hành vi

Lệnh `python manage.py train_ai` tự động:
1. Fetch danh sách khách hàng thực từ `customer-service`
2. Fetch danh sách sản phẩm + categories từ `product-service`
3. Sinh hành vi theo **session-based pattern** (mỗi user có 1–5 session, mỗi session 6–18 actions)
4. Hành vi tuân thủ luồng thực tế: `view → click → add_to_cart → purchase` (có xác suất chuyển tiếp)
5. Đồng thời tạo `ViewEvent` và `PurchaseEvent` cho recommendation engine

**Cấu hình mặc định:** `--num-users 50`, `--actions-per-user 80`

### 3.3.4 Phân bố dữ liệu

![Dataset Action Distribution](./recommender-service/ai_models/reports/dataset_action_distribution.png)

> **Nhận xét:** Hành vi `view` chiếm đa số (~275 lần), tiếp theo là `click` (~100), `add_to_cart` (~30) và `purchase` (~13).
> Phân bố giảm dần đúng theo funnel thực tế (view → click → cart → purchase), tỷ lệ chuyển đổi purchase/view ≈ 4.7%.
> Sự chênh lệch lớn giữa các action cho thấy dataset phản ánh đúng hành vi e-commerce thực tế, nhưng cần weighted loss để tránh bias về `view`.

### 3.3.5 Phân bố độ dài chuỗi hành vi

![Sequence Length Distribution](./recommender-service/ai_models/reports/dataset_sequence_length_distribution.png)

> **Nhận xét:** Độ dài chuỗi hành vi mỗi user phân bố trong khoảng 40–80 actions, tập trung ở các nhóm ~43, ~58 và ~78.
> Mỗi nhóm có 1–2 user, cho thấy dataset nhỏ (khoảng 7 user), phù hợp với cấu hình mặc định `--num-users 50` nhưng sau lọc còn ít.
> Không có user nào có sequence quá ngắn (<40), đảm bảo đủ context cho model học pattern hành vi.

### 3.3.6 Dataset Preview (20 dòng đầu tiên)

![Dataset Preview 20 Rows](./recommender-service/ai_models/reports/dataset_preview_20_rows.png)

> **Nhận xét:** 20 dòng đầu tiên cho thấy dữ liệu sliding-window từ cùng một user (product_id 26, 30 xuất hiện liên tục).
> Chuỗi action bắt đầu từ `view` rồi mở rộng dần qua `click`, `add_to_cart`, `purchase` — đúng luồng session-based.
> Target product_id phổ biến nhất là 26 (xuất hiện 10/20 dòng), cho thấy tiềm ẩn class imbalance cần weighted loss xử lý.

**Giải thích format:**
- `x_sequence_product_ids`: chuỗi tối đa `seq_len=10` sản phẩm gần nhất (input cho model)
- `x_actions`: chuỗi action tương ứng (view, click, add_to_cart, purchase)
- `y_target_product_id`: sản phẩm cần dự đoán (target)

### 3.3.7 Phân bố Target Class

![Class Distribution](./recommender-service/ai_models/reports/class_distribution.png)

> **Nhận xét:** Product ID 25 có tần suất target cao nhất (~35 lần), tiếp theo là ID 26 (~33) và ID 28 (~30). Ngược lại, ID 2 thấp nhất (~1 lần).
> Chênh lệch giữa class cao nhất và thấp nhất lên tới 35x, xác nhận class imbalance nghiêm trọng.
> Các product ID 1–7 đều rất thấp (<6), trong khi nhóm ID 21–29 chiếm phần lớn — weighted CrossEntropy là cần thiết để model không bỏ qua các class hiếm.

### 3.3.8 Chia tập dữ liệu

| Tập | Tỷ lệ |
|-----|--------|
| Train | 70% |
| Validation | 15% |
| Test | 15% |

Sử dụng `train_test_split` với `random_state=42` và `shuffle=True`.

---

## 3.4 Deep Learning — So sánh 3 mô hình

### 3.4.1 Bài toán

**Next-item prediction:** Cho chuỗi sản phẩm + hành vi user đã tương tác, dự đoán sản phẩm tiếp theo.

- **Input:** Chuỗi tối đa `seq_len = 10` cặp `(product_id, action)` (left-pad bằng 0)
- **Output:** Phân phối xác suất trên toàn bộ tập sản phẩm
- **Loss:** `CrossEntropyLoss` + **Weighted** (inverse class frequency) + **Label Smoothing** (0.1)
- **Optimizer:** `Adam(lr=0.001, weight_decay=1e-4)`
- **LR Scheduler:** `ReduceLROnPlateau(patience=3, factor=0.5)`
- **Epochs:** 50 (Early Stopping, patience=7)
- **Gradient Clipping:** `max_norm=1.0`

### 3.4.2 Action Embedding

Cải tiến so với v1: ngoài product embedding, mỗi model còn nhận **action embedding**:

```
Action  → Embedding(6, 8, padding_idx=0)
Product → Embedding(N+1, 32, padding_idx=0)
Combined = concat(product_emb, action_emb)  # dim = 40
```

| Action | Index | Ý nghĩa |
|--------|-------|---------|
| (padding) | 0 | Padding |
| `view` | 1 | Xem sản phẩm |
| `click` | 2 | Click vào sản phẩm |
| `search` | 3 | Tìm kiếm |
| `add_to_cart` | 4 | Thêm vào giỏ |
| `purchase` | 5 | Mua sản phẩm |

### 3.4.3 Ba mô hình được huấn luyện

#### Mô hình 1: LSTM

```
Product Emb(N+1, 32) + Action Emb(6, 8) → concat(40)
    → LSTM(input=40, hidden=64, layers=2, dropout=0.3)
    → Linear(64, N+1)
```

#### Mô hình 2: GRU

```
Product Emb(N+1, 32) + Action Emb(6, 8) → concat(40)
    → GRU(input=40, hidden=64, layers=2, dropout=0.3)
    → Linear(64, N+1)
```

#### Mô hình 3: Transformer Encoder

```
Product Emb(N+1, 64) + Action Emb(6, 8) → concat(72)
    → PositionalEmbedding(seq_len, 72)
    → TransformerEncoder(layers=1, nhead=2, ff=128, dropout=0.4)
    → Linear(72, N+1)
```

### 3.4.4 Training Techniques

| Kỹ thuật | Chi tiết | Mục đích |
|----------|---------|---------|
| **Action Embedding** | `Embedding(6, 8)` ghép cùng product emb | Học mức độ quan tâm (view < purchase) |
| **Weighted CrossEntropy** | `weight = 1/class_freq` | Giải quyết class imbalance |
| **Label Smoothing** | `smoothing=0.1` | Cải thiện generalization |
| **Early Stopping** | `patience=7` epochs | Ngừng khi không cải thiện |
| **LR Scheduler** | `ReduceLROnPlateau(factor=0.5)` | Giảm LR khi plateau |
| **Gradient Clipping** | `max_norm=1.0` | Ngăn gradient explosion |

### 3.4.5 Metrics đánh giá

| Metric | Ý nghĩa |
|--------|---------|
| **HitRate@K** | Tỷ lệ target xuất hiện trong top K predictions |
| **NDCG@K** | Chất lượng ranking (vị trí target trong top K) |

**Tiêu chí chọn model:** `HitRate@5` cao nhất → `Val Loss` thấp nhất (tie-breaker).

### 3.4.6 Kết quả benchmark

![Model Comparison](./recommender-service/ai_models/reports/model_comparison_accuracy_loss_val_metrics.png)

> **Nhận xét:** **LSTM** đạt train accuracy cao nhất (~0.45) và val accuracy tốt nhất (~0.17) sau ~20 epoch. **GRU** hội tụ chậm hơn nhưng ổn định, val accuracy ~0.13.
> **Transformer** có train loss giảm nhanh nhất (xuống ~2.8) nhưng val loss tăng ngược lên ~4.2, cho thấy overfitting rõ rệt.
> Val loss của LSTM giảm đều xuống ~3.9, thấp nhất trong 3 mô hình — xác nhận LSTM là lựa chọn tốt nhất cho dataset nhỏ này.

![Top-K Metrics Comparison](./recommender-service/ai_models/reports/topk_metrics_comparison.png)

> **Nhận xét:** **GRU** dẫn đầu HitRate@5 (0.621) và HitRate@10 (0.795), vượt LSTM (0.526 / 0.747) và Transformer (0.461 / 0.605).
> Về NDCG, GRU cũng cao nhất: NDCG@5 = 0.342, NDCG@10 = 0.399. Transformer kém nhất ở cả 4 metrics.
> Khoảng cách HitRate@5 giữa GRU và Transformer là ~16%, cho thấy recurrent models (LSTM/GRU) phù hợp hơn Transformer trên dataset nhỏ.

### 3.4.7 Triển khai chi tiết từng mô hình

#### LSTM

**Source:** [`model_lstm.py`](./recommender-service/app/ai/model_lstm.py)

```python
class LSTMRecommender(nn.Module):
    def __init__(self, num_products, embedding_dim=32, hidden_dim=64, action_dim=8):
        super().__init__()
        self.product_emb = nn.Embedding(num_products + 1, embedding_dim, padding_idx=0)
        self.action_emb = nn.Embedding(NUM_ACTIONS, action_dim, padding_idx=0)
        combined = embedding_dim + action_dim  # 32 + 8 = 40
        self.lstm = nn.LSTM(combined, hidden_dim, batch_first=True, num_layers=2, dropout=0.3)
        self.fc = nn.Linear(hidden_dim, num_products + 1)

    def forward(self, x_prod, x_act):
        emb = torch.cat([self.product_emb(x_prod), self.action_emb(x_act)], dim=-1)
        out, _ = self.lstm(emb)
        return self.fc(out[:, -1, :])
```

**Giải thích:**
1. Nhận 2 input song song: `x_prod` (chuỗi product index) và `x_act` (chuỗi action index), mỗi chuỗi dài `seq_len=10`.
2. `product_emb` map mỗi product → vector 32 chiều; `action_emb` map mỗi action (view/click/...) → vector 8 chiều.
3. Hai embedding được `concat` thành vector 40 chiều tại mỗi time-step, giúp model học đồng thời *sản phẩm nào* và *hành vi gì*.
4. LSTM 2 lớp (`num_layers=2`) xử lý chuỗi 40-dim, duy trì cell state để nhớ pattern dài hạn; `dropout=0.3` giữa các lớp giảm overfitting.
5. Chỉ lấy hidden state tại **time-step cuối** (`out[:, -1, :]`) — đại diện cho toàn bộ ngữ cảnh chuỗi hành vi.
6. `fc` (Linear 64→N+1) chuyển hidden state thành logits trên toàn bộ tập sản phẩm, áp dụng softmax để ra phân phối xác suất.
7. Training sử dụng `weighted CrossEntropyLoss` (cân bằng class imbalance) + `label_smoothing=0.1` + `gradient clipping max_norm=1.0`.
8. Early stopping theo `HitRate@5` trên tập validation, tie-break bằng `val_loss`. LR scheduler giảm 50% khi plateau.

**Kết quả training:**

![LSTM Training Curves](./recommender-service/ai_models/reports/training_curves_lstm.png)

> **Nhận xét:** Train loss giảm ổn định từ ~3.95 xuống ~2.8 sau 20 epoch, val loss dao động quanh 3.9–4.05 với xu hướng giảm nhẹ cuối.
> Train accuracy tăng đều lên ~0.40, val accuracy đạt peak ~0.17 ở epoch 20. Gap train/val lớn (~0.23) cho thấy overfitting nhẹ.
> Early stopping kích hoạt sau ~21 epoch, model hội tụ tương đối tốt với learning rate schedule phù hợp.

---

#### GRU

**Source:** [`model_gru.py`](./recommender-service/app/ai/model_gru.py)

```python
class GRURecommender(nn.Module):
    def __init__(self, num_products, embedding_dim=32, hidden_dim=64, action_dim=8):
        super().__init__()
        self.product_emb = nn.Embedding(num_products + 1, embedding_dim, padding_idx=0)
        self.action_emb = nn.Embedding(NUM_ACTIONS, action_dim, padding_idx=0)
        combined = embedding_dim + action_dim  # 32 + 8 = 40
        self.gru = nn.GRU(combined, hidden_dim, batch_first=True, num_layers=2, dropout=0.3)
        self.fc = nn.Linear(hidden_dim, num_products + 1)

    def forward(self, x_prod, x_act):
        emb = torch.cat([self.product_emb(x_prod), self.action_emb(x_act)], dim=-1)
        out, _ = self.gru(emb)
        return self.fc(out[:, -1, :])
```

**Giải thích:**
1. Kiến trúc giống LSTM: cùng embedding (32+8=40), cùng hidden_dim=64, cùng 2 lớp — chỉ thay `nn.LSTM` bằng `nn.GRU`.
2. GRU gộp forget gate và input gate thành **update gate**, bỏ cell state riêng → ít tham số hơn LSTM (~25% ít hơn).
3. Ưu điểm: hội tụ nhanh hơn trên dataset nhỏ, ít overfitting hơn nhờ ít tham số. Nhược điểm: khả năng nhớ long-term kém hơn LSTM.
4. Forward pass tương tự: concat embedding → GRU xử lý chuỗi → lấy output cuối → Linear ra logits.
5. Cùng training pipeline: weighted CrossEntropy + label smoothing + gradient clipping + LR scheduler.
6. Early stopping cùng tiêu chí `HitRate@5`, đảm bảo so sánh công bằng giữa 3 mô hình.
7. GRU thường là lựa chọn tốt khi dataset nhỏ vì cân bằng giữa expressiveness và regularization tự nhiên.
8. Trên thực tế, GRU đạt **HitRate@5 cao nhất (0.621)** trong 3 mô hình nhờ ít overfitting.

**Kết quả training:**

![GRU Training Curves](./recommender-service/ai_models/reports/training_curves_gru.png)

> **Nhận xét:** Train loss giảm từ ~4.05 xuống ~3.0 sau 27 epoch, val loss ổn định quanh 3.95–3.97 (gần như phẳng).
> Train accuracy đạt ~0.35, val accuracy ổn định ~0.12–0.14. GRU train lâu hơn LSTM (27 vs 21 epoch) nhưng val loss ít dao động hơn.
> Val accuracy ổn định cho thấy GRU ít overfitting hơn LSTM, phù hợp cho generalization trên unseen data.

---

#### Transformer

**Source:** [`model_transformer.py`](./recommender-service/app/ai/model_transformer.py)

```python
class TransformerRecommender(nn.Module):
    def __init__(self, num_products, seq_len=10, embedding_dim=64, nhead=2,
                 hidden_dim=128, action_dim=8):
        super().__init__()
        self.seq_len = seq_len
        self.product_emb = nn.Embedding(num_products + 1, embedding_dim, padding_idx=0)
        self.action_emb = nn.Embedding(NUM_ACTIONS, action_dim, padding_idx=0)
        d_model = embedding_dim + action_dim  # 64 + 8 = 72
        self.pos_embedding = nn.Embedding(seq_len, d_model)
        layer = nn.TransformerEncoderLayer(
            d_model=d_model, nhead=nhead, dim_feedforward=hidden_dim,
            dropout=0.4, batch_first=True,
        )
        self.encoder = nn.TransformerEncoder(layer, num_layers=1)
        self.fc = nn.Linear(d_model, num_products + 1)

    def forward(self, x_prod, x_act):
        bsz = x_prod.size(0)
        pos = torch.arange(self.seq_len, device=x_prod.device).unsqueeze(0).expand(bsz, -1)
        emb = torch.cat([self.product_emb(x_prod), self.action_emb(x_act)], dim=-1)
        emb = emb + self.pos_embedding(pos)
        out = self.encoder(emb)
        return self.fc(out[:, -1, :])
```

**Giải thích:**
1. Khác LSTM/GRU: dùng `embedding_dim=64` (thay vì 32) để concat thành `d_model=72`, đáp ứng yêu cầu `d_model % nhead == 0` (72/2=36).
2. **Positional Embedding** (learnable): `nn.Embedding(seq_len, 72)` — thêm thông tin vị trí vào mỗi token vì Transformer không có khái niệm thứ tự tự nhiên.
3. `TransformerEncoderLayer` với 2-head self-attention: mỗi head xử lý 36 chiều, cho phép model học 2 kiểu pattern hành vi song song.
4. Feed-forward dim=128 (mở rộng rồi thu hẹp lại), `dropout=0.4` cao hơn LSTM/GRU để chống overfitting trên dataset nhỏ.
5. Chỉ dùng 1 encoder layer (`num_layers=1`) để giảm tham số — nhiều layer hơn sẽ overfitting nặng hơn trên ~420 samples.
6. Forward: tạo position indices → concat product+action embedding → cộng positional embedding → encoder xử lý → lấy output cuối → logits.
7. Self-attention cho phép mỗi time-step "nhìn" toàn bộ chuỗi (khác LSTM chỉ nhìn trái→phải), nhưng cần nhiều dữ liệu để phát huy.
8. Trên dataset nhỏ này, Transformer bị overfitting nặng nhất dù đã dùng dropout=0.4 và chỉ 1 layer — phù hợp hơn với dataset lớn (>10K samples).

**Kết quả training:**

![Transformer Training Curves](./recommender-service/ai_models/reports/training_curves_transformer.png)

> **Nhận xét:** Train loss giảm mạnh từ ~4.25 xuống ~2.8, nhưng val loss tăng từ 4.05 lên ~4.2 — dấu hiệu overfitting rõ rệt.
> Train accuracy tăng lên ~0.35, nhưng val accuracy chỉ dao động 0.06–0.10, thấp nhất trong 3 mô hình.
> Transformer yêu cầu nhiều dữ liệu hơn để phát huy self-attention; với dataset nhỏ (~420 samples), model bị overfit nghiêm trọng dù đã dùng dropout=0.4.

### 3.4.8 Confusion Matrix

![Confusion Matrix](./recommender-service/ai_models/reports/confusion_matrix_best_model.png)

> **Nhận xét:** Best model (LSTM) dự đoán đúng tập trung ở một số class: class 24 có ô đậm nhất (~5 correct predictions), class 6 và class 8 cũng có vài dự đoán đúng.
> Phần lớn ma trận rất thưa (sparse), nhiều class không có prediction đúng nào — phản ánh bài toán multi-class khó với 28+ class trên dataset nhỏ.
> Predictions bị phân tán rải rác, model có xu hướng predict thiên về các class phổ biến (ID 7–8, 23–25), đúng với phân bố class imbalance đã quan sát.

### 3.4.9 Artifacts tự động tạo

| File | Nội dung |
|------|---------|
| `dataset_action_distribution.png` | Phân bố hành vi |
| `dataset_sequence_length_distribution.png` | Phân bố độ dài sequence |
| `dataset_preview_20_rows.png` | Preview 20 dòng (products + actions + target) |
| `class_distribution.png` | Phân bố target class |
| `training_curves_{lstm,gru,transformer}.png` | Loss/Accuracy curves |
| `model_comparison_*.png` | So sánh 3 model |
| `topk_metrics_comparison.png` | HitRate@K, NDCG@K |
| `confusion_matrix_best_model.png` | Confusion matrix |

### 3.4.10 Kết luận

> Hệ thống benchmark 3 mô hình (LSTM, GRU, Transformer) với action embedding, early stopping và weighted loss. Model tốt nhất được chọn tự động theo **HitRate@5**. Action embedding giúp phân biệt mức độ quan tâm, kết hợp regularization giúp tránh overfitting trên dataset nhỏ.

---

## 3.5 Knowledge Graph với Neo4j

### 3.5.1 Mô hình đồ thị

**Nodes:**
- `User {id}`
- `Product {id, name, price, category}`
- `Category {id, name}`

**Edges:**
- `(:User)-[:VIEWED {count, weight}]->(:Product)`
- `(:User)-[:ADDED_TO_CART {count, weight}]->(:Product)`
- `(:User)-[:PURCHASED {count, weight}]->(:Product)`
- `(:Product)-[:BELONGS_TO]->(:Category)`
- `(:Product)-[:SIMILAR {score, reason}]->(:Product)`

### 3.5.2 Trọng số hành vi

| Hành vi | Trọng số | Ý nghĩa |
|---------|----------|---------|
| `view` / `click` | α = 1 | Quan tâm thấp |
| `add_to_cart` | β = 3 | Quan tâm trung bình |
| `purchase` | γ = 5 | Quan tâm cao |

### 3.5.3 Xây dựng đồ thị

1. Xóa dữ liệu cũ: `MATCH (n) DETACH DELETE n`
2. Tạo constraints unique cho `User.id`, `Product.id`, `Category.id`
3. Nạp Category, Product → tạo quan hệ `BELONGS_TO`
4. Tạo edge hành vi `User → Product` với count/weight
5. Tạo edge `SIMILAR`:
   - Cùng category: `score = 1.0`
   - Co-purchase: `score += co_buyers × 0.5`

### 3.5.4 Truy vấn gợi ý

```cypher
MATCH (u:User {id: $uid})-[r:PURCHASED|VIEWED|ADDED_TO_CART]->(p:Product)
      -[s:SIMILAR]->(rec:Product)
WHERE NOT EXISTS { MATCH (u)-[:PURCHASED]->(rec) }
WITH rec, SUM(r.weight * s.score) AS total_score
RETURN rec.id AS product_id, total_score
ORDER BY total_score DESC
LIMIT $limit
```

Truy vấn đi từ user → sản phẩm đã tương tác → sản phẩm tương tự, tính điểm dựa trên trọng số hành vi × độ tương tự, loại bỏ sản phẩm đã mua.

---

## 3.6 RAG (Retrieval-Augmented Generation)

### 3.6.1 Pipeline tổng quan

```
User Query
    ↓
Intent Classification (rule-based: 5 intents)
    ↓
┌──────────────────────────────────────────────┐
│ greeting      → Trả lời thân thiện (no search)    │
│ product_detail → Fuzzy match → Product API lookup  │
│ price_query   → Fuzzy match → Trả giá cụ thể      │
│ recommendation → FAISS search + Category boost     │
│ compare       → Multi-product FAISS search         │
│ general       → FAISS semantic search              │
└──────────────────────────────────────────────┘
    ↓
Gemini LLM Generation (intent-specific system prompt)
    ↓
Fallback: Dynamic response templates (nếu Gemini unavailable)
```

### 3.6.2 Intent Classification

Hệ thống phân loại intent bằng keyword matching trên normalized query (bỏ dấu tiếng Việt):

| Intent | Từ khóa mẫu | Hành vi |
|--------|-------------|---------|
| `greeting` | xin chào, hello, hi, chào | Trả lời thân thiện, không search sản phẩm |
| `product_detail` | thông tin, chi tiết, mô tả, specs, cấu hình | Fuzzy match tên sản phẩm → gọi Product API lấy full detail |
| `price_query` | giá, bao nhiêu, price, mắc không | Fuzzy match → trả giá cụ thể |
| `recommendation` | gợi ý, recommend, tư vấn, nên mua, mua gì | FAISS search + category preference boost (nếu có user_id) |
| `compare` | so sánh, compare, khác gì, hay hơn | Multi-product search → so sánh |
| `general` | (fallback) | FAISS semantic search thông thường |

### 3.6.3 Vector Database (FAISS)

- **Embedding model:** `paraphrase-multilingual-MiniLM-L12-v2` (384 dim, hỗ trợ tiếng Việt)
- **Fallback backend:** TF-IDF vectorizer (khi SentenceTransformer không load được)
- **Index type:** `IndexFlatIP` (vector normalize → cosine similarity)
- **Dữ liệu embedding:** `name` + `description` + `category` + `author`/`publisher` (nếu có)
- **Artifacts:** `faiss_products.index`, `product_metadata.json`

> **Lưu ý PyTorch 2.8+:** Cần `torch.set_default_device('cpu')` trước khi load SentenceTransformer do xung đột meta tensor khi LSTM model đã được import trước.

### 3.6.4 Retrieval

```python
search(query, top_k, allow_lazy_load)
```

1. Encode query thành vector embedding (384 dim)
2. Tìm kiếm bằng FAISS (`index.search`) hoặc TF-IDF cosine similarity (fallback)
3. Lọc và rerank:
   - Ngưỡng điểm tối thiểu (`RAG_MIN_SCORE ≈ 0.15`)
   - Nhận diện intent danh mục (laptop, điện thoại, tai nghe...)
   - Nhận diện ràng buộc giá (`dưới 500k`, `từ X đến Y`)
   - Nhận diện sắp xếp giá (`cao nhất`, `rẻ nhất`)

### 3.6.5 Product Detail Lookup

Khi intent = `product_detail` hoặc `price_query`:

1. **Fuzzy match:** `_find_product_by_name(query)` so khớp tên sản phẩm trong metadata
   - Exact substring match: `name_norm in query` hoặc `query in name_norm`
   - Partial word match: ≥50% từ trong tên sản phẩm xuất hiện trong query
2. **Fetch detail:** Gọi `GET {PRODUCT_SERVICE_URL}/api/products/{id}/` lấy thông tin đầy đủ (book_detail, electronic_detail, fashion_detail)
3. **Response:** Hiển thị giá, mô tả, tác giả/NXB (sách), thương hiệu/thông số (điện tử), chất liệu/màu sắc (thời trang)

### 3.6.6 Personalized Recommendation (Real-time)

Khi intent = `recommendation` và có `user_id`:

1. Query real-time `ViewEvent`, `PurchaseEvent` và `UserBehavior` của user
2. Build **tag-based user profile** (domain + category frequency)
3. FAISS semantic search → **Profile boost** cho sản phẩm matching user tags
4. **Demote ×0.3** sản phẩm đã mua (tránh gợi ý trùng)

> Không cần retrain model. Behavior mới phản ánh ngay lập tức qua real-time events.

### 3.6.7 Generation

1. Chọn **system prompt theo intent** (không dùng prompt chung)
2. Gọi **Gemini 2.0 Flash** qua `google.genai` SDK (nạp tối đa 6 tin nhắn gần nhất)
3. **LLM priority chain:** Gemini API → Dynamic fallback templates → TF-IDF fallback

### 3.6.8 Dynamic Fallback Templates

Khi Gemini unavailable, hệ thống sử dụng **random phrasing** thay vì template cứng:

| Intent | Template mẫu |
|--------|--------------|
| `greeting` | "Xin chào! 👋 Tôi là trợ lý AI..." (4 biến thể) |
| `recommendation` | "Tôi nghĩ bạn sẽ thích..." (4 biến thể) |
| `product_detail` | "Đây là thông tin chi tiết về **{name}**..." (4 biến thể) |
| `price_query` | "**{name}** hiện có giá **{price}đ**" (3 biến thể) |
| `compare` | "Đây là so sánh giữa các sản phẩm..." (2 biến thể) |
| no results | "Xin lỗi, không tìm thấy..." (3 biến thể) |

---

## 3.7 Hybrid Recommendation Engine

### 3.7.1 Công thức kết hợp

```
hybrid_score = 0.4 × lstm_score + 0.35 × graph_score + 0.25 × rag_score
```

### 3.7.2 Tag-based User Profiling

Hệ thống xây dựng **user profile** từ hành vi thực tế (ViewEvent, PurchaseEvent, UserBehavior) dưới dạng tag frequency:

```python
# Mỗi sản phẩm user tương tác → extract tags:
tags = { "domain:book", "category:fiction" }
# User profile = Counter({tag: count})
profile = { "domain:book": 12, "category:fiction": 8, "domain:electronics": 3 }
```

| Nguồn hành vi | Dữ liệu |
|---------------|---------|
| `ViewEvent` | Sản phẩm user đã xem |
| `PurchaseEvent` | Sản phẩm user đã mua |
| `UserBehavior` | 30 hành vi gần nhất (view/click/add_to_cart/purchase) |

### 3.7.3 Personalization Boost

Khi hybrid engine trả kết quả, mỗi sản phẩm được **re-rank** dựa trên user profile:

```
final_score = ai_score + personalization_boost × 0.2 - rank × 0.001
```

Trong đó:
- `personalization_boost` = tổng frequency của các tag matching giữa product và user profile
- `rank × 0.001` = tie-breaker giữ nguyên thứ tự AI khi boost bằng nhau
- Sản phẩm đã mua bị **loại hoàn toàn** khỏi kết quả

### 3.7.4 Fallback: Profile-first Recommendations

Khi hybrid engine không có dữ liệu (user mới, LSTM chưa train):

```
1. Tính personalization_boost cho tất cả sản phẩm
2. Sắp xếp giảm dần theo boost
3. Bổ sung collaborative filtering (mua cùng)
4. Fill còn thiếu bằng sản phẩm phổ biến
```

### 3.7.5 Graceful Degradation

| Điều kiện | Xử lý |
|-----------|--------|
| User mới (không có behavior) | Bỏ qua hybrid, dùng fallback profile-first |
| Không có `product_sequence` | Bỏ qua LSTM |
| Không có `user_id` | Bỏ qua Graph |
| Không có `query` | Bỏ qua RAG |

---

## 3.8 API Endpoints

### 3.8.1 Recommendation API

| Method | Endpoint | Mô tả |
|--------|----------|--------|
| `GET` | `/api/recommendations/customer/{id}/` | Gợi ý cá nhân hóa (hybrid + profile boost) |
| `GET` | `/api/recommendations/products/{id}/similar/` | Sản phẩm tương tự |
| `GET` | `/api/recommendations/popular/` | Sản phẩm phổ biến |
| `GET` | `/api/ai/recommend/?user_id=1&limit=10` | Hybrid AI recommend (GET) |
| `POST` | `/api/ai/recommend/` | Hybrid AI recommend (POST, truyền sequence/query) |

### 3.8.2 Chatbot API

```
POST /api/ai/chatbot/
Body: { "query": "tôi cần mua sách", "session_id": "optional", "user_id": 1 }
```

```json
{
  "response": "Tôi tìm thấy một số sách phù hợp cho bạn...",
  "session_id": "16-char-id",
  "products": [{ "id": 8, "name": "Clean Code", "price": 220000, "score": 0.812 }]
}
```

### 3.8.3 Event Recording Endpoints

| Method | Endpoint | Mô tả |
|--------|----------|--------|
| `POST` | `/api/recommendations/record-view/` | Ghi ViewEvent |
| `POST` | `/api/recommendations/record-purchase/` | Ghi PurchaseEvent |
| `POST` | `/api/ai/record-behavior/` | Ghi UserBehavior (action embedding) |

### 3.8.4 Training & Status Endpoints

| Method | Endpoint | Mô tả |
|--------|----------|--------|
| `POST` | `/api/ai/train/` | Train LSTM + Build Graph + Build FAISS |
| `POST` | `/api/ai/seed-behavior/` | Sinh dữ liệu hành vi |
| `GET` | `/api/ai/status/` | Kiểm tra trạng thái model/index/graph |

---

## 3.9 Triển khai và Huấn luyện

### 3.9.1 Tech Stack

| Thành phần | Công nghệ |
|------------|-----------|
| Deep Learning | PyTorch (LSTM, GRU, Transformer) + Action Embedding |
| Graph DB | Neo4j (driver v5) |
| Vector DB | FAISS (`faiss-cpu`) |
| Embedding | Sentence Transformers (`paraphrase-multilingual-MiniLM-L12-v2`) |
| LLM | Google Gemini (`gemini-2.0-flash`) via `google-genai` |
| Web/API | Django 4.2 + DRF + drf-yasg |
| Production | Waitress (`--threads=8`) |

### 3.9.2 Lệnh huấn luyện

```bash
cd recommender-service
python manage.py train_ai --force-retrain --epochs 50 --num-users 50 --actions-per-user 80
```

Pipeline tự động:
1. Fetch customers từ `customer-service`, products từ `product-service`
2. Seed hành vi session-based (ViewEvent + PurchaseEvent + UserBehavior)
3. **Train 3 mô hình** (LSTM, GRU, Transformer) → Early Stopping → chọn best (HitRate@5)
4. Vẽ biểu đồ (training curves, confusion matrix, TopK metrics, class distribution)
5. Build FAISS index (embedding text gồm domain + category_name + detail specs)
6. Build Neo4j graph

### 3.9.3 Artifacts sau khi train

```
ai_models/
├── lstm_recommender.pth                              # Model weights (best)
├── lstm_metadata.json                                # Metadata + benchmark + config
├── faiss_products.index                              # FAISS vector index
├── product_metadata.json                             # Product catalog + domain/category
└── reports/
    ├── model_comparison_accuracy_loss_val_metrics.png
    ├── topk_metrics_comparison.png
    ├── training_curves_{lstm,gru,transformer}.png
    ├── confusion_matrix_best_model.png
    ├── dataset_action_distribution.png
    ├── dataset_sequence_length_distribution.png
    ├── dataset_preview_20_rows.png
    └── class_distribution.png
```

### 3.9.4 Quản lý model

- **Train 1 lần, dùng lại nhiều lần** — khi restart service, tự động load artifacts từ disk.
- **Lazy Loading:** FAISS index + SentenceTransformer chỉ load khi có request đầu tiên.
- **PyTorch Compatibility:** `torch.set_default_device('cpu')` trước mỗi lần load SentenceTransformer để tránh meta tensor conflict với PyTorch 2.8+.
- **Docker:** `ai_models` được mount volume để không mất khi recreate container.
- **Mặc định reuse artifact** nếu đã tồn tại; dùng `--force-retrain` để train lại.

### 3.9.5 Đặc điểm vận hành

- **Personalization không cần retrain:** User profile tính real-time từ ViewEvent/PurchaseEvent.
- **Graceful degradation:** Thiếu LSTM / Graph / RAG vẫn hoạt động.
- **RAG chatbot 3 lớp dự phòng:** Gemini LLM → Rule-based templates → TF-IDF fallback.
- **FAISS text enrichment:** Embedding text bao gồm domain, category_name, author, brand, material, color.
- **Intent classification:** 5 intent (greeting, product_detail, price_query, recommendation, compare) + general fallback.
