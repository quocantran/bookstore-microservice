# RAG Pipeline — Mô tả chi tiết luồng xử lý code

## Tổng quan
File `pipeline_rag.py` (~360 dòng) là phiên bản rút gọn của `rag_service.py` (~891 dòng), giữ nguyên toàn bộ core logic của RAG Pipeline. Pipeline xử lý chatbot theo 4 bước chính:

```
User Query → Intent Classification → Retrieval (FAISS) → Generation (Gemini LLM)
```

## Bước 1: Intent Classification (Rule-based)
**Hàm:** `detect_intent(query)` — Dòng 58–65 (`pipeline_rag.py`) / Dòng 611–618 (`rag_service.py`)

Khi nhận câu hỏi từ người dùng, hệ thống phân loại intent trước khi quyết định pipeline xử lý:

1. **Normalize** câu query: `_normalize_text()` chuyển lowercase → bỏ dấu tiếng Việt (NFD) → bỏ ký tự đặc biệt.
2. **Keyword matching**: So sánh query đã normalize với từ điển `CONVERSATION_INTENTS` (dòng 33–40).
3. **Trả về intent**: `greeting`, `product_detail`, `price_query`, `recommendation`, `compare`, hoặc `general` (fallback).

| Intent         | Trigger keywords                          | Pipeline xử lý            |
|----------------|-------------------------------------------|----------------------------|
| greeting       | xin chào, hello, hi                       | Trả lời ngay (không search) |
| product_detail | thông tin, chi tiết, cấu hình             | Fuzzy match → Product API → LLM |
| price_query    | giá, bao nhiêu                            | Fuzzy match → trả giá      |
| recommendation | gợi ý, tư vấn, nên mua                   | FAISS search → LLM         |
| compare        | so sánh, khác gì, vs                      | FAISS search → LLM compare |
| general        | (fallback)                                | FAISS search → LLM         |

## Bước 2: Build FAISS Vector Index
**Hàm:** `build_index(products)` — Dòng 83–131 (`pipeline_rag.py`) / Dòng 426–521 (`rag_service.py`)

Chạy **1 lần** khi import dữ liệu sản phẩm mới:

1. **Tạo text representation** cho mỗi sản phẩm bằng cách nối:
   - `name | description | Domain: {domain} | Category: {category}`
   - Domain-specific fields: author, publisher (sách), brand, ram, storage, display, processor (điện tử), material, color (thời trang)

2. **Encode** toàn bộ text thành vectors bằng SentenceTransformer:
   - Model: `paraphrase-multilingual-MiniLM-L12-v2` (hỗ trợ tiếng Việt)
   - Output: vector 384 chiều, đã normalize (L2 norm = 1)

3. **Tạo FAISS index** (`IndexFlatIP` — Inner Product):
   - Với vectors đã normalize, Inner Product ≡ Cosine Similarity
   - Exact search (không approximate) → đảm bảo chính xác 100%

4. **Lưu artifacts** ra disk:
   - `ai_models/faiss_products.index` — FAISS binary index
   - `ai_models/product_metadata.json` — Metadata kèm theo (id, name, price, ...)

## Bước 3: Semantic Retrieval
**Hàm:** `search(query, top_k=5)` — Dòng 150–190 (`pipeline_rag.py`) / Dòng 523–609 (`rag_service.py`)

Khi user gửi query, pipeline retrieval chạy qua 5 sub-step:

**3a. Category detection** (`_detect_intent_categories`):
- Nhận diện category từ query: "laptop gaming" → `{'laptops'}`
- Dùng `INTENT_CATEGORY_MAP` với aliases tiếng Việt + Anh

**3b. Price constraint parsing** (`_extract_price_constraints`):
- Parse giá tự nhiên: "dưới 20 triệu" → `{max: 20000000}`
- Hỗ trợ: `dưới/trên/từ...đến`, đơn vị `k/triệu/million`

**3c. Query expansion**:
- Nếu detect category, mở rộng query với aliases:
  `"laptop rẻ"` → `"laptop rẻ laptop macbook máy tính xách tay"`
- Giúp embedding model (English-centric) hiểu tốt hơn tiếng Việt

**3d. FAISS search**:
```python
query_embedding = model.encode([expanded_query], normalize_embeddings=True)
scores, indices = index.search(query_embedding, search_k)  # search_k = top_k × 6 (hoặc ×12 nếu có price filter)
```
- Encode query → vector 384 chiều
- Inner Product search trả về top-K sản phẩm gần nhất

**3e. Filter + Rerank**:
- Loại kết quả score < `MIN_SEMANTIC_SCORE` (0.15)
- Lọc theo price constraints
- Lọc theo category intent
- Trả về `[(product_meta, score), ...]`

### Fallback khi FAISS không khả dụng
Nếu SentenceTransformer không load được, hệ thống tự động chuyển sang **TF-IDF + Cosine Similarity** (`_semantic_search_with_tfidf`) — đảm bảo chatbot vẫn hoạt động.

## Bước 4: Response Generation
**Hàm:** `generate_response(query, search_results, chat_history, intent)` — Dòng 195–240 (`pipeline_rag.py`) / Dòng 655–715 (`rag_service.py`)

Pipeline generation routing theo intent:

### 4a. Greeting
- Trả lời ngay từ template, không cần search results.

### 4b. Product Detail / Price Query
- **Fuzzy match** tên sản phẩm (`_find_product_by_name`):
  - Exact substring matching (tên chứa trong query hoặc ngược lại)
  - Partial word matching (>50% từ trong tên xuất hiện trong query)
- **Gọi Product API**: `GET /api/products/{id}/` lấy full data (giá, mô tả, specs, tác giả, ...)
- **Sinh response**: Đưa full product JSON vào Gemini để sinh mô tả tự nhiên

### 4c. Recommendation / Compare / General
1. **Build context**: Tạo text từ search results:
   ```
   - Samsung Galaxy S24 (22,990,000đ, Smartphones): Flagship 2024...
   - iPhone 15 Pro (27,990,000đ, Smartphones): A17 Pro chip...
   ```
2. **Chọn system prompt** theo intent (recommendation / compare / general)
3. **Gọi Gemini 2.0 Flash** (`_generate_with_gemini`):
   - Truyền system prompt + context + user query
   - Kèm chat history (views.py lấy 10 tin từ DB, Gemini nhận tối đa 6 tin `chat_history[-6:]`)
   - Temperature: 0.7 (cân bằng creativity vs accuracy)

### 4d. Fallback multi-tier (khi LLM unavailable)
```
Gemini API → Dynamic Response Templates → TF-IDF Fallback
```
- **Dynamic templates** (`_fallback_response`): Nhiều biến thể câu trả lời ngẫu nhiên theo intent, tránh lặp lại
- Chatbot **luôn trả lời được** ngay cả khi Gemini down

## Lazy Loading & Thread Safety
**Hàm:** `_ensure_loaded()` — Dòng 134–145 (`pipeline_rag.py`) / Dòng 223–284 (`rag_service.py`)

- FAISS index + embedding model **chỉ được tải khi có request đầu tiên** (không tải lúc startup)
- Sử dụng `threading.Lock()` đảm bảo thread-safe trong Django multi-thread
- Giảm thời gian khởi động service từ ~30s xuống <1s

## Singleton Pattern
```python
rag_service = RAGService()  # Dòng 359 (pipeline_rag.py) / Dòng 890 (rag_service.py)
```
Toàn bộ service dùng chung 1 instance — đảm bảo FAISS index chỉ load 1 lần vào memory.

## Tóm tắt flow hoàn chỉnh
```
User: "Có laptop nào dưới 20 triệu không?"
  │
  ├─ Intent Classification: → "recommendation"
  ├─ Category Detection:    → {'laptops'}
  ├─ Price Parsing:         → {max: 20000000}
  │
  ├─ Query Expansion: "Có laptop nào dưới 20 triệu không? laptop macbook máy tính xách tay"
  ├─ FAISS Search:    → encode query → Inner Product search → top 30 candidates
  ├─ Filter:          → category=laptops + price<20M + score>0.15
  ├─ Top-K:           → 5 sản phẩm phù hợp nhất
  │
  ├─ Gemini LLM:      → system_prompt(recommendation) + context + query + history
  │                    → "Dưới 20 triệu, tôi gợi ý: 1. Acer Aspire..."
  │
  └─ Fallback (nếu Gemini down): → Dynamic template response
```

---

# Phần 2: Lý Thuyết Nền Tảng — Câu Hỏi Vấn Đáp

## 1. RAG (Retrieval-Augmented Generation)

### 1.1 Khái niệm
RAG là kiến trúc kết hợp **truy xuất thông tin** (Retrieval) với **sinh ngôn ngữ tự nhiên** (Generation). Thay vì để LLM (Large Language Model) tự trả lời từ knowledge nội tại (dễ gây hallucination), RAG trước tiên **tìm kiếm dữ liệu thực** từ cơ sở dữ liệu, sau đó đưa dữ liệu này làm **context** cho LLM để sinh câu trả lời chính xác.

### 1.2 Vai trò trong hệ thống
- **Chatbot**: Khi user hỏi "có laptop nào dưới 20 triệu?", RAG tìm sản phẩm thật từ FAISS → đưa vào Gemini → sinh câu trả lời tự nhiên dựa trên dữ liệu thực.
- **Tránh hallucination**: LLM không bịa tên sản phẩm hay giá vì context chứa data thật.
- **Cập nhật real-time**: Khi thêm sản phẩm mới, chỉ cần rebuild FAISS index (không cần retrain LLM).

### 1.3 Luồng RAG trong code
```
[User Query] → detect_intent() → search() [FAISS Retrieval]
                                      ↓
                              generate_response() [Gemini Generation]
                                      ↓
                              [Natural Language Response]
```

### 1.4 So sánh RAG vs Fine-tuning
| Tiêu chí | RAG | Fine-tuning |
|----------|-----|-------------|
| Cập nhật data | Rebuild index (vài giây) | Retrain model (giờ/ngày) |
| Chi phí | Thấp (dùng LLM API) | Cao (GPU training) |
| Hallucination | Thấp (context-grounded) | Cao hơn |
| Độ phức tạp | Trung bình | Cao |

---

## 2. FAISS (Facebook AI Similarity Search)

### 2.1 Khái niệm
FAISS là thư viện mã nguồn mở của Meta AI, chuyên **tìm kiếm vector tương tự** (similarity search) trên tập dữ liệu lớn. FAISS cho phép encode đối tượng (text, image) thành vector số và tìm nhanh top-K vector gần nhất.

### 2.2 Vai trò trong hệ thống
- **Vector Database** cho chatbot: Mỗi sản phẩm được encode thành vector 384 chiều, lưu trong FAISS index.
- **Semantic search**: Tìm sản phẩm theo **ý nghĩa ngữ nghĩa**, không chỉ keyword matching.
  - Ví dụ: Query "máy tính xách tay" → tìm được "Acer Aspire Laptop" dù không chứa từ khóa trùng.

### 2.3 Cách sử dụng trong code
```python
# Build index (chạy 1 lần khi train)
embeddings = model.encode(texts, normalize_embeddings=True)  # [N, 384]
index = faiss.IndexFlatIP(384)   # Inner Product index
index.add(embeddings)            # Thêm N vectors
faiss.write_index(index, path)   # Lưu ra file

# Search (mỗi lần user hỏi)
query_vec = model.encode([query], normalize_embeddings=True)  # [1, 384]
scores, indices = index.search(query_vec, top_k)  # Top-K kết quả
```

### 2.4 IndexFlatIP vs IndexFlatL2
| Loại Index | Metric | Khi nào dùng |
|------------|--------|-------------|
| `IndexFlatIP` | Inner Product (dot product) | Vectors đã normalize (L2=1) → IP ≡ Cosine Similarity |
| `IndexFlatL2` | Euclidean Distance | Vectors chưa normalize |

Hệ thống dùng `IndexFlatIP` vì vectors được normalize (`normalize_embeddings=True`), nên Inner Product tương đương Cosine Similarity.

### 2.5 Tại sao dùng Exact Search?
Với ~30–100 sản phẩm, **IndexFlatIP (exact search)** đủ nhanh (<1ms). Approximate search (IVF, HNSW) chỉ cần khi dataset >100K vectors.

---

## 3. Sentence Transformers & Embedding

### 3.1 Khái niệm
Sentence Transformers là framework tạo **sentence embeddings** — biểu diễn câu/đoạn văn thành vector số sao cho câu có ý nghĩa tương tự nằm gần nhau trong không gian vector.

### 3.2 Model sử dụng
- **Model**: `paraphrase-multilingual-MiniLM-L12-v2`
- **Đặc điểm**:
  - Hỗ trợ **50+ ngôn ngữ** (bao gồm tiếng Việt)
  - Output: vector **384 chiều**
  - Kích thước: ~120MB (nhẹ, phù hợp deploy Docker)
  - Kiến trúc: 12 Transformer layers, MiniLM distillation

### 3.3 Vai trò trong hệ thống
- **Build index**: Encode mỗi sản phẩm thành vector → lưu FAISS.
- **Search**: Encode câu hỏi user thành vector → tìm trong FAISS.
- **Multilingual**: User hỏi tiếng Việt, sản phẩm mô tả tiếng Anh → vẫn match được nhờ multilingual embedding.

### 3.4 Query Expansion — Giải quyết hạn chế multilingual
Dù model hỗ trợ tiếng Việt, chất lượng embedding tiếng Anh vẫn tốt hơn. Hệ thống dùng **Query Expansion**:
```python
# User: "laptop rẻ"
# → expanded: "laptop rẻ laptop macbook máy tính xách tay notebook ultrabook"
```
Thêm aliases tiếng Anh + Việt vào query giúp embedding model hiểu chính xác hơn.

---

## 4. Google Gemini (LLM)

### 4.1 Khái niệm
Gemini là Large Language Model của Google DeepMind. Hệ thống dùng **Gemini 2.0 Flash** — phiên bản nhẹ, nhanh, miễn phí (free tier).

### 4.2 Vai trò trong hệ thống
- **Generation** trong RAG: Nhận context (sản phẩm từ FAISS) + user query → sinh câu trả lời tự nhiên bằng tiếng Việt.
- **Multi-turn chat**: Duy trì lịch sử hội thoại (6 tin nhắn gần nhất) để hiểu ngữ cảnh.
- **Intent-aware prompting**: System prompt thay đổi theo intent (recommendation / detail / compare).

### 4.3 Cấu hình trong code
```python
response = client.models.generate_content(
    model='gemini-2.5-flash',
    contents=contents,             # user prompt + chat history
    config=GenerateContentConfig(
        system_instruction=system_prompt,  # role-based prompt
        temperature=0.7,                   # creativity vs accuracy
    ),
)
```

### 4.4 Fallback khi Gemini không khả dụng
```
Gemini API → Dynamic Response Templates → TF-IDF Search Fallback
```
Chatbot **luôn trả lời được** ngay cả khi Gemini API down — dùng template response với dữ liệu từ FAISS search.

---

## 5. Neo4j Knowledge Graph

### 5.1 Khái niệm
Neo4j là cơ sở dữ liệu **đồ thị** (Graph Database), lưu trữ dữ liệu dưới dạng **nodes** (đỉnh) và **edges** (cạnh/quan hệ). Khác SQL (bảng, dòng, cột), Neo4j tối ưu cho **traversal** (duyệt quan hệ).

### 5.2 Graph Schema trong hệ thống
```
Nodes:
  • User     {id}
  • Product  {id, name, price, category}
  • Category {id, name}

Edges:
  • (User)-[:VIEWED {weight, count}]→(Product)
  • (User)-[:PURCHASED {weight, count}]→(Product)
  • (User)-[:ADDED_TO_CART {weight, count}]→(Product)
  • (Product)-[:BELONGS_TO]→(Category)
  • (Product)-[:SIMILAR {score, reason}]→(Product)
```

### 5.3 Weighted Edges — Trọng số hành vi
```
weight = α × views + β × add_to_cart + γ × purchases
α = 1, β = 3, γ = 5
```
Purchase có trọng số cao nhất (5) vì thể hiện intent mua mạnh nhất. View chỉ có 1 vì nhiều user view mà không mua.

### 5.4 SIMILAR Edges — Xây dựng quan hệ tương tự
**Cách 1 — Same Category:**
```cypher
MATCH (p1:Product)-[:BELONGS_TO]->(c:Category)<-[:BELONGS_TO]-(p2:Product)
WHERE p1.id < p2.id
CREATE (p1)-[:SIMILAR {score: 1.0, reason: 'same_category'}]->(p2)
```

**Cách 2 — Co-purchase Pattern:**
```cypher
MATCH (u:User)-[:PURCHASED]->(p1:Product), (u)-[:PURCHASED]->(p2:Product)
WHERE p1.id < p2.id
WITH p1, p2, COUNT(u) AS co_buyers
MERGE (p1)-[s:SIMILAR]->(p2)
  ON CREATE SET s.score = co_buyers * 0.5, s.reason = 'co_purchase'
```
Nếu 3 users cùng mua sản phẩm A và B → A-B có SIMILAR score = 1.5.

### 5.5 Chức năng sử dụng Neo4j

| Chức năng | Cypher Query | Mô tả |
|-----------|-------------|--------|
| Gợi ý cho user | `User→PURCHASED→Product→SIMILAR→rec` | Duyệt graph: sản phẩm user đã mua → sản phẩm tương tự |
| Sản phẩm tương tự | `Product→SIMILAR→rec` | Tìm SP cùng category hoặc co-purchase |
| SP cùng category | `Product→BELONGS_TO→Category←BELONGS_TO←rec` | Traversal qua Category node |

### 5.6 Ví dụ Graph Traversal — User Recommendation
```cypher
MATCH (u:User {id: 1})-[r:PURCHASED|VIEWED|ADDED_TO_CART]->(p:Product)
      -[s:SIMILAR]->(rec:Product)
WHERE NOT EXISTS { MATCH (u)-[:PURCHASED]->(rec) }
WITH rec, SUM(r.weight * s.score) AS total_score
RETURN rec ORDER BY total_score DESC LIMIT 10
```
Ý nghĩa: Từ user → qua sản phẩm đã tương tác → qua cạnh SIMILAR → đến sản phẩm mới. Score = tổng trọng số hành vi × score tương tự. Loại bỏ SP đã mua.

### 5.7 Tại sao dùng Neo4j thay vì SQL JOIN?
| Tiêu chí | SQL JOIN | Neo4j Traversal |
|----------|----------|------------------|
| Truy vấn quan hệ sâu (3+ bước) | JOIN lồng nhau, chậm | Traversal tự nhiên, nhanh |
| Schema linh hoạt | Cần ALTER TABLE | Thêm edge/node tự do |
| Biểu diễn co-purchase | Bảng trung gian phức tạp | Edge trực tiếp |
| Visualization | Không có | Neo4j Browser trực quan |

---

## 6. LSTM (Long Short-Term Memory)

### 6.1 Khái niệm
LSTM là kiến trúc **Recurrent Neural Network** (RNN) có khả năng nhớ thông tin dài hạn nhờ cơ chế **gate** (cổng): Forget Gate, Input Gate, Output Gate. Giải quyết vấn đề **vanishing gradient** của RNN truyền thống.

### 6.2 Vai trò trong hệ thống
- **Sequence Prediction**: Dự đoán sản phẩm tiếp theo user sẽ quan tâm dựa trên chuỗi hành vi.
  - Input: Chuỗi `[product_1, product_2, ..., product_10]` + `[action_1, ..., action_10]`
  - Output: Xác suất cho mỗi sản phẩm trong catalog

### 6.3 Kiến trúc model
```python
class LSTMRecommender(nn.Module):
    product_emb:  Embedding(num_products, 32)   # Product embedding
    action_emb:   Embedding(6, 8)               # Action embedding (view/click/cart/purchase)
    lstm:         LSTM(input=40, hidden=64, layers=2, dropout=0.3)
    fc:           Linear(64 → num_products)     # Output layer
```

### 6.4 Training Pipeline
```
UserBehavior DB → Build sequences (seq_len=10) → Train/Val split
                → Train LSTM + GRU + Transformer
                → So sánh metrics → Chọn best model → Save .pth
```

### 6.5 Dual Embedding — Product + Action
Khác biệt so với LSTM thông thường: mỗi timestep nhận **2 embeddings**:
- `product_emb[product_id]` → vector 32 chiều
- `action_emb[action_type]` → vector 8 chiều
- Concatenate → 40 chiều → đưa vào LSTM

Điều này giúp model phân biệt: user **view** sản phẩm A (quan tâm nhẹ) vs **purchase** sản phẩm A (quan tâm mạnh).

### 6.6 Evaluation Metrics
- **HitRate@K**: Tỷ lệ ground-truth nằm trong top-K predictions
- **NDCG@K**: Normalized Discounted Cumulative Gain — đánh giá thứ hạng
- **Confusion Matrix**: Visualize bằng seaborn heatmap

---

## 7. Hybrid Recommendation Engine

### 7.1 Khái niệm
Hybrid Recommendation kết hợp **nhiều nguồn tín hiệu** để tạo gợi ý chính xác hơn bất kỳ model đơn lẻ nào.

### 7.2 Công thức
```
final_score = w1 × lstm_score + w2 × graph_score + w3 × rag_score

w1 = 0.40  (LSTM — sequence prediction)
w2 = 0.35  (Neo4j — graph traversal)
w3 = 0.25  (RAG — semantic similarity)
```

### 7.3 Tại sao cần Hybrid?
| Model đơn lẻ | Hạn chế |
|--------------|---------|
| LSTM only | Cần nhiều data, cold-start problem |
| Graph only | Chỉ dựa trên quan hệ đã có, không hiểu ngữ nghĩa |
| RAG only | Không biết hành vi cá nhân user |
| **Hybrid** | **Bù trừ lẫn nhau, robust hơn** |

### 7.4 Luồng Hybrid trong code
```
User Request (user_id=1, limit=10)
    │
    ├─ LSTM:  predict(sequence=[5,3,12,7]) → scores cho mỗi product
    ├─ Graph: get_user_recommendations(user_id=1) → traversal Neo4j
    ├─ RAG:   search(query) → FAISS semantic search
    │
    ├─ Normalize: Đưa tất cả scores về [0, 1]
    ├─ Combine:   0.4×LSTM + 0.35×Graph + 0.25×RAG
    ├─ Sort:       Sắp xếp theo final_score DESC
    └─ Return:     Top-10 recommendations
```

---

## 8. Chatbot vs Recommend — So sánh 2 chức năng AI

| Tiêu chí | Chatbot (`/api/ai/chatbot/`) | Recommend (`/api/ai/recommend/`) |
|----------|------------------------------|----------------------------------|
| Input | Text query (ngôn ngữ tự nhiên) | user_id + product sequence |
| AI Engine | RAG (FAISS + Gemini) | Hybrid (LSTM + Neo4j + RAG) |
| Output | Câu trả lời text + sản phẩm liên quan | Danh sách sản phẩm + scores |
| Khi nào dùng | User hỏi chatbot | Trang chủ hiển thị gợi ý |
| Personalization | Dựa vào ViewEvent + user_profile boost | Dựa vào behavior sequence |
| Neo4j | Không dùng trực tiếp | Dùng (graph traversal) |
| LSTM | Không dùng | Dùng (sequence prediction) |
| FAISS | Dùng (semantic search) | Dùng (semantic search) |
| Gemini LLM | Dùng (sinh câu trả lời) | Không dùng |

---

## 9. Personalization trong Chatbot

Khi user đã đăng nhập (`user_id` có giá trị) và intent là `recommendation`, chatbot **không chỉ dùng FAISS** mà còn kết hợp **user profile**:

```python
# 1. Lấy lịch sử hành vi user
viewed_pids = ViewEvent.filter(customer_id=user_id)
purchased_pids = PurchaseEvent.filter(customer_id=user_id)

# 2. Build user profile (domain/category preferences)
user_profile = Counter({"domain:electronics": 5, "category:laptops": 3, ...})

# 3. FAISS search → boost theo profile
for product, score in faiss_results:
    boost = 1.0 + (profile_match * 0.15)   # Boost SP cùng domain/category
    if product in purchased:  boost *= 0.3  # Giảm SP đã mua
    final_score = score * boost
```

Điều này giúp chatbot trả lời **cá nhân hóa** — 2 users hỏi cùng câu nhưng nhận gợi ý khác nhau.

---

## 10. TF-IDF Fallback

### 10.1 Khái niệm
TF-IDF (Term Frequency - Inverse Document Frequency) là phương pháp biểu diễn text thành vector dựa trên **tần suất từ**. Đơn giản hơn Sentence Transformers nhưng không hiểu ngữ nghĩa.

### 10.2 Khi nào kích hoạt?
Khi **SentenceTransformer không load được** (thiếu RAM, dependency lỗi), hệ thống tự động chuyển sang TF-IDF:
```python
try:
    model = SentenceTransformer('paraphrase-multilingual-MiniLM-L12-v2')
except Exception:
    # Fallback to TF-IDF
    vectorizer = TfidfVectorizer(ngram_range=(1,2))
    tfidf_matrix = vectorizer.fit_transform(product_texts)
```
Đảm bảo chatbot **luôn hoạt động** bất kể điều kiện hệ thống.

---

## 11. Chat Session & Memory

### 11.1 Lưu trữ hội thoại
```python
class ChatSession(Model):    # Phiên chat
    session_id = CharField(max_length=64, unique=True)  # UUID ngắn
    user_id = IntegerField(null=True, blank=True)       # Liên kết user (nếu đăng nhập)

class ChatMessage(Model):    # Tin nhắn trong phiên
    session = ForeignKey(ChatSession)
    role = CharField()        # 'user' hoặc 'assistant'
    content = TextField()     # Nội dung tin nhắn
```

### 11.2 Multi-turn Context
`views.py` lấy **10 tin nhắn gần nhất** từ DB (`session.messages.order_by('-created_at')[:10]`), sau đó đảo ngược thứ tự. Gemini nhận **tối đa 6 tin** (`chat_history[-6:]`) → hiểu ngữ cảnh hội thoại:
```
User: "Tôi muốn mua laptop"
Bot:  "Đây là các laptop phù hợp: ..."
User: "Cái nào rẻ nhất?"        ← Gemini hiểu "cái nào" = laptop từ tin nhắn trước
```

---

## 12. Sơ đồ kiến trúc tổng thể AI

```
┌─────────────────────────────────────────────────────────────────┐
│                    RECOMMENDER SERVICE                         │
│                                                                │
│  ┌──────────────┐  ┌──────────────┐  ┌───────────────────────┐ │
│  │  LSTM Model  │  │  Neo4j Graph │  │  RAG (FAISS + Gemini) │ │
│  │  (.pth file) │  │  (bolt:7687) │  │  (.index + .json)     │ │
│  └──────┬───────┘  └──────┬───────┘  └───────────┬───────────┘ │
│         │                 │                      │             │
│         └────────┬────────┘                      │             │
│                  │                               │             │
│          ┌───────▼────────┐              ┌───────▼───────┐     │
│          │ Hybrid Engine  │              │   Chatbot     │     │
│          │ w1×LSTM+w2×Neo │              │ Intent→Search │     │
│          │ +w3×RAG        │              │ →Gemini→Reply │     │
│          └───────┬────────┘              └───────┬───────┘     │
│                  │                               │             │
│          GET /ai/recommend/              POST /ai/chatbot/     │
└──────────────────┴───────────────────────────────┴─────────────┘
```

---

## 13. Phân tích 3 bảng hành vi: ViewEvent, PurchaseEvent, UserBehavior

### 13.1 Schema so sánh

| Cột | ViewEvent | PurchaseEvent | UserBehavior |
|-----|-----------|---------------|-------------|
| `customer_id` / `user_id` | ✅ (nullable) | ✅ (required) | ✅ (required) |
| `product_id` | ✅ | ✅ | ✅ |
| `order_id` | ❌ | ✅ | ❌ |
| `action` (view/click/cart/purchase) | ❌ (luôn = view) | ❌ (luôn = purchase) | ✅ (5 loại) |
| `timestamp` / `created_at` | ✅ | ✅ | ✅ |

### 13.2 Vai trò riêng biệt

**ViewEvent** — Bảng legacy, phục vụ **Original Recommendations** (không dùng AI):
- Tính **trending** (sản phẩm xem nhiều trong 7 ngày): `ViewEvent.filter(created_at__gte=cutoff).values('product_id').annotate(count=Count(...))`
- Chatbot **personalization**: lấy `viewed_pids` để build user profile
- `customer_id` **nullable** → track cả user chưa đăng nhập

**PurchaseEvent** — Bảng legacy, phục vụ **Collaborative Filtering**:
- **Co-purchase detection**: tìm SP thường mua cùng nhau dựa trên `order_id`
  ```python
  order_ids = PurchaseEvent.filter(customer_id=uid).values('order_id')
  co = PurchaseEvent.filter(order_id__in=order_ids).exclude(product_id=pid)
  ```
- **Exclude đã mua**: loại SP user đã purchase khỏi gợi ý
- Có `order_id` → biết SP nào mua cùng đơn hàng (UserBehavior không có)

**UserBehavior** — Bảng mới, phục vụ **AI training** (LSTM + Neo4j):
- **5 loại action**: view, click, search, add_to_cart, purchase
- **LSTM input**: chuỗi `(product_id, action)` theo thời gian → predict sản phẩm tiếp theo
- **Neo4j edges**: action → weighted edges (view=1, cart=3, purchase=5)
- **Hybrid recommend**: lấy `product_sequence` gần đây cho LSTM

### 13.3 Có bảng nào thừa không?

**Về lý thuyết**: UserBehavior có thể thay thế cả ViewEvent và PurchaseEvent vì nó ghi nhận tất cả loại hành vi. Tuy nhiên:

| Lý do giữ cả 3 | Giải thích |
|----------------|------------|
| **Backward compatibility** | ViewEvent/PurchaseEvent là bảng cũ, API endpoints `/record-view/` và `/record-purchase/` vẫn được frontend gọi |
| **PurchaseEvent có `order_id`** | UserBehavior không có — cần cho co-purchase detection (SP mua cùng đơn) |
| **ViewEvent cho phép `customer_id=null`** | Track anonymous views cho trending — UserBehavior yêu cầu `user_id` bắt buộc |
| **Tách biệt concern** | Legacy endpoints dùng bảng riêng, AI training dùng UserBehavior — không ảnh hưởng lẫn nhau |

### 13.4 Cách ghi dữ liệu đồng bộ

Khi frontend gọi API, hệ thống ghi **cả 2 bảng**:
```python
# POST /api/recommendations/record-purchase/
PurchaseEvent.objects.create(customer_id=uid, product_id=pid, order_id=oid)
UserBehavior.objects.create(user_id=uid, product_id=pid, action='purchase')

# POST /api/recommendations/record-view/
ViewEvent.objects.create(customer_id=uid, product_id=pid)
UserBehavior.objects.create(user_id=uid, product_id=pid, action='view')
```

### 13.5 Tóm tắt: Ai dùng bảng nào?

| Chức năng | ViewEvent | PurchaseEvent | UserBehavior |
|-----------|:---------:|:------------:|:-----------:|
| Trending (SP xem nhiều) | ✅ | ✅ | ❌ |
| Collaborative Filtering (co-purchase) | ❌ | ✅ | ❌ |
| Chatbot Personalization (user profile) | ✅ | ✅ | ✅ |
| LSTM Training (sequence) | ❌ | ❌ | ✅ |
| Neo4j Graph (weighted edges) | ❌ | ❌ | ✅ |
| Hybrid Recommend (sequence input) | ❌ | ✅ (exclude) | ✅ |

---

## 14. Trả lời nhanh — Câu hỏi vấn đáp (30 giây)

**Q1: RAG là gì? Tại sao dùng RAG thay vì fine-tune LLM?**
→ RAG = Retrieval-Augmented Generation. Tìm dữ liệu thật từ FAISS trước, đưa làm context cho LLM sinh câu trả lời. Không cần fine-tune vì: cập nhật data chỉ cần rebuild index (vài giây), tránh hallucination, chi phí thấp.

**Q2: FAISS dùng index gì? Tại sao chọn IndexFlatIP?**
→ Dùng `IndexFlatIP` (Inner Product). Vì vectors đã normalize (L2=1), Inner Product ≡ Cosine Similarity. Dataset nhỏ (~30-100 SP) nên exact search đủ nhanh (<1ms), không cần approximate (IVF/HNSW).

**Q3: Embedding model nào? Output bao nhiêu chiều?**
→ `paraphrase-multilingual-MiniLM-L12-v2` — 384 chiều, hỗ trợ 50+ ngôn ngữ (tiếng Việt), ~120MB, 12 Transformer layers.

**Q4: Query Expansion là gì? Tại sao cần?**
→ Thêm aliases (Việt + Anh) vào query trước khi encode. VD: "laptop rẻ" → "laptop rẻ laptop macbook máy tính xách tay". Vì embedding model thiên tiếng Anh, expansion giúp match chính xác hơn.

**Q5: Chatbot detect intent bằng cách nào?**
→ Rule-based keyword matching: normalize query (lowercase, bỏ dấu) → so khớp với từ điển `CONVERSATION_INTENTS`. Trả về 1 trong 6 intent: greeting, product_detail, price_query, recommendation, compare, general.

**Q6: Khi Gemini API down thì chatbot có chết không?**
→ Không. Fallback 3 tier: Gemini API → Dynamic Response Templates (random text kèm data FAISS) → TF-IDF Search. Chatbot **luôn trả lời được**.

**Q7: TF-IDF fallback kích hoạt khi nào?**
→ Khi SentenceTransformer không load được (thiếu RAM, dependency lỗi). Hệ thống tự chuyển sang `TfidfVectorizer(ngram_range=(1,2))` + cosine similarity. Không hiểu ngữ nghĩa nhưng đảm bảo hoạt động.

**Q8: Chatbot có cá nhân hóa không? Cơ chế?**
→ Có. Khi user đăng nhập + intent=recommendation: lấy ViewEvent + PurchaseEvent → build user profile (domain/category) → boost score SP cùng domain +15%, giảm SP đã mua ×0.3.

**Q9: Chat history hoạt động thế nào?**
→ views.py lấy 10 tin nhắn gần nhất từ DB (ChatMessage), đảo ngược thứ tự. Gemini nhận tối đa 6 tin (`chat_history[-6:]`). Giúp Gemini hiểu ngữ cảnh multi-turn.

**Q10: Lazy loading là gì? Tại sao cần?**
→ FAISS index + embedding model chỉ tải khi có request đầu tiên (không tải lúc startup). Dùng `threading.Lock()` thread-safe. Giảm thời gian khởi động service từ ~30s xuống <1s.

**Q11: Hybrid Recommendation công thức là gì?**
→ `final_score = 0.4 × LSTM + 0.35 × Graph + 0.25 × RAG`. LSTM dùng sequence prediction, Graph dùng Neo4j traversal, RAG dùng semantic search. Normalize scores về [0,1] trước khi combine.

**Q12: Neo4j dùng weight gì cho behavior edges?**
→ `weight = 1×view + 3×add_to_cart + 5×purchase`. Purchase trọng số cao nhất (5) vì thể hiện intent mua mạnh nhất.

**Q13: SIMILAR edges trong Neo4j xây dựng bằng cách nào?**
→ 2 cách: (1) Same category — 2 SP cùng Category node → score=1.0; (2) Co-purchase — users cùng mua 2 SP → score=co_buyers×0.5. Dùng MERGE để tránh duplicate.

**Q14: Tại sao giữ cả 3 bảng ViewEvent, PurchaseEvent, UserBehavior?**
→ Backward compatibility (API cũ vẫn dùng), PurchaseEvent có `order_id` cho co-purchase detection (UserBehavior không có), ViewEvent cho phép `customer_id=null` track anonymous, tách biệt concern.

**Q15: LSTM model kiến trúc gì? Có gì đặc biệt?**
→ 2-layer LSTM, dual embedding: product_emb(32) + action_emb(8) = 40 chiều input. Phân biệt view (quan tâm nhẹ) vs purchase (quan tâm mạnh). Early stopping theo HitRate@5, weighted CrossEntropy + label smoothing 0.1.

