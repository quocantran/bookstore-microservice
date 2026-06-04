# RAG Pipeline — Mô tả chi tiết luồng xử lý code

## Tổng quan
File `pipeline_rag.py` (~300 dòng) là phiên bản rút gọn của `rag_service.py` (~891 dòng), giữ nguyên toàn bộ core logic của RAG Pipeline. Pipeline xử lý chatbot theo 4 bước chính:

```
User Query → Intent Classification → Retrieval (FAISS) → Generation (Gemini LLM)
```

## Bước 1: Intent Classification (Rule-based)
**Hàm:** `detect_intent(query)` — Dòng 61–67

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
**Hàm:** `build_index(products)` — Dòng 83–119

Chạy **1 lần** khi import dữ liệu sản phẩm mới:

1. **Tạo text representation** cho mỗi sản phẩm bằng cách nối:
   - `name | description | Domain: {domain} | Category: {category}`
   - Domain-specific fields: author (sách), brand (điện tử), material (thời trang)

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
**Hàm:** `search(query, top_k=5)` — Dòng 134–175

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
scores, indices = index.search(query_embedding, search_k)  # search_k = top_k × 6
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
**Hàm:** `generate_response(query, search_results, chat_history, intent)` — Dòng 180–224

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
   - Kèm chat history (tối đa 6 tin nhắn gần nhất)
   - Temperature: 0.7 (cân bằng creativity vs accuracy)

### 4d. Fallback multi-tier (khi LLM unavailable)
```
Gemini API → Dynamic Response Templates → TF-IDF Fallback
```
- **Dynamic templates** (`_fallback_response`): Nhiều biến thể câu trả lời ngẫu nhiên theo intent, tránh lặp lại
- Chatbot **luôn trả lời được** ngay cả khi Gemini down

## Lazy Loading & Thread Safety
**Hàm:** `_ensure_loaded()` — Dòng 122–130

- FAISS index + embedding model **chỉ được tải khi có request đầu tiên** (không tải lúc startup)
- Sử dụng `threading.Lock()` đảm bảo thread-safe trong Django multi-thread
- Giảm thời gian khởi động service từ ~30s xuống <1s

## Singleton Pattern
```python
rag_service = RAGService()  # Dòng 306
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
