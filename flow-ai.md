# AI System Flow — So sánh Recommendation vs Chatbot

## 1. Tổng quan hai chức năng

Hệ thống AI bao gồm 2 chức năng chính, **cùng nằm trong recommender-service** nhưng phục vụ mục đích và kích hoạt khác nhau:

| Tiêu chí              | Recommendation (Trang chủ)                     | Chatbot (Chat widget)                           |
|------------------------|-------------------------------------------------|--------------------------------------------------|
| **Trigger**            | Tự động khi load trang chủ                      | User gõ câu hỏi                                 |
| **Input**              | `user_id` (từ JWT session)                      | `query` text + `user_id` (optional)              |
| **Output**             | Danh sách sản phẩm cards                        | Phản hồi text tự nhiên + sản phẩm liên quan     |
| **API Endpoint**       | `GET /api/recommendations/customer/{id}/`       | `POST /api/ai/chatbot`                           |
| **AI Engine**          | Hybrid: LSTM + Neo4j + RAG                      | RAG: FAISS + Gemini LLM                         |
| **Cần training?**      | Có (LSTM train, Neo4j build graph)              | Chỉ cần build FAISS index                       |
| **Phản hồi**           | JSON danh sách products                         | Text tiếng Việt + products                       |
| **Personalization**    | Tag-based user profiling + AI scoring           | Real-time behavior boost + semantic search       |

## 2. Kiến trúc chung & Thành phần chia sẻ

Cả hai chức năng đều dùng chung:
- **Dữ liệu hành vi**: `ViewEvent`, `PurchaseEvent`, `UserBehavior` (PostgreSQL)
- **FAISS Vector Index**: `faiss_products.index` + `product_metadata.json`
- **RAG Service** (`rag_service.py`): Semantic search bằng FAISS
- **Product Service API**: Lấy thông tin sản phẩm chi tiết
- **User Profile Builder**: `_build_user_profile()` + `_personalization_boost()`

```
┌──────────────────────────────────────────────────────────────┐
│                    RECOMMENDER SERVICE                        │
│                                                              │
│  ┌─────────────────────┐    ┌──────────────────────────────┐ │
│  │   RECOMMENDATION    │    │         CHATBOT              │ │
│  │   (Trang chủ)       │    │       (Chat widget)          │ │
│  │                     │    │                              │ │
│  │  CustomerRecView    │    │     ChatbotView              │ │
│  │       │             │    │         │                    │ │
│  │       ▼             │    │         ▼                    │ │
│  │  hybrid_recommend() │    │   detect_intent()            │ │
│  │   ┌────┬────┐       │    │         │                    │ │
│  │   │    │    │       │    │    ┌────┴────┐               │ │
│  │  LSTM Graph RAG     │    │  search() generate_response()│ │
│  │   │    │    │       │    │    │         │               │ │
│  │   └────┴────┘       │    │  FAISS   Gemini LLM         │ │
│  │       │             │    │         │                    │ │
│  │  personalization    │    │  personalization (nếu có     │ │
│  │  boost + rerank     │    │  user_id) + rerank           │ │
│  └──────────┬──────────┘    └──────────┬───────────────────┘ │
│             │                          │                     │
│             ▼                          ▼                     │
│  ┌─────────────────────────────────────────────────────────┐ │
│  │              SHARED COMPONENTS                          │ │
│  │  ViewEvent │ PurchaseEvent │ UserBehavior │ FAISS Index │ │
│  │  Product Service API │ User Profile Builder             │ │
│  └─────────────────────────────────────────────────────────┘ │
└──────────────────────────────────────────────────────────────┘
```

## 3. Flow chi tiết: Recommendation (Trang chủ)

### Trigger
Frontend `Home.jsx` → khi `authLoading = false` → gọi `recommendationAPI.customer(customerId)`.

### Flow xử lý (`CustomerRecommendationsView.get`)

```
Step 1: Thu thập dữ liệu hành vi
  ├── PurchaseEvent.filter(customer_id) → purchased_ids (loại trừ)
  ├── ViewEvent.filter(customer_id)     → viewed_ids
  └── UserBehavior.filter(user_id).order_by('-timestamp')[:20] → recent sequence

Step 2: Build user profile
  └── _build_user_profile(viewed + purchased + recent)
      → Counter({'domain:book': 12, 'category:fiction': 8, ...})

Step 3: Hybrid AI Engine (hybrid_recommend)
  ├── LSTM Predict (weight 0.4):
  │   Input: recent product sequence (20 items gần nhất)
  │   Model: LSTM/GRU/Transformer (best model sau benchmark)
  │   Output: [(product_id, probability), ...] — next-product prediction
  │
  ├── Neo4j Graph Traversal (weight 0.35):
  │   Query: User→PURCHASED|VIEWED→Product→SIMILAR→Recommendation
  │   Exclude: Sản phẩm đã mua
  │   Output: [(product_id, total_score), ...]
  │
  └── RAG Semantic Search (weight 0.25):
      Chỉ khi có query text (thường không có trong homepage flow)
      Output: [(product_id, cosine_score), ...]

Step 4: Combine scores
  final = 0.4 × lstm_norm + 0.35 × graph_norm + 0.25 × rag_norm

Step 5: Personalization rerank
  ├── personalization_boost = sum(user_profile[tag] for tag in product_tags)
  ├── final_score = ai_score + personalization × 0.2 − rank × 0.001
  └── Loại sản phẩm đã mua

Step 6: Response → top 6-8 products
```

### Fallback chain
```
Hybrid AI → Profile-first (sort by boost) → Collaborative filter → Popular products
```

## 4. Flow chi tiết: Chatbot (RAG Pipeline)

### Trigger
User gõ tin nhắn trong chat widget → `POST /api/ai/chatbot` với `{query, session_id, user_id}`.

### Flow xử lý (`ChatbotView.post`)

```
Step 1: Session management
  └── ChatSession.get_or_create(session_id)
      Load 10 tin nhắn gần nhất → chat_history

Step 2: Intent Classification (detect_intent)
  ├── Normalize query: lowercase → bỏ dấu → bỏ ký tự đặc biệt
  └── Keyword matching → greeting | product_detail | price_query |
                          recommendation | compare | general

Step 3: Retrieval (tuỳ intent)
  ┌─ greeting → Không search, trả lời ngay template
  │
  ├─ recommendation + user_id → _get_personalized_results():
  │   ├── Load ViewEvent + PurchaseEvent + UserBehavior
  │   ├── Build user_profile (tag frequency)
  │   ├── RAG search(query, top_k=15) — FAISS semantic search
  │   ├── Boost score theo user_profile (×0.15)
  │   ├── Giảm điểm sản phẩm đã mua (×0.3)
  │   └── Return top 5
  │
  ├─ product_detail → Fuzzy match tên → Product API → full detail
  ├─ price_query → Fuzzy match tên → trả giá
  ├─ compare → FAISS search top 4 → so sánh
  └─ general → FAISS search top 5

Step 4: Generation (generate_response)
  ├── Build context text từ search results
  ├── Chọn system prompt theo intent
  ├── Gọi Gemini 2.0 Flash:
  │   ├── System instruction (intent-specific)
  │   ├── Context (sản phẩm tìm được)
  │   ├── User query
  │   └── Chat history (6 tin nhắn gần nhất)
  └── Fallback: Dynamic response templates (nếu Gemini down)

Step 5: Save messages
  └── ChatMessage.create(user) + ChatMessage.create(assistant)

Step 6: Response → {response_text, session_id, products[]}
```

### Fallback chain
```
Gemini LLM → Dynamic Templates → TF-IDF search (nếu FAISS fail)
```

## 5. So sánh chi tiết logic Personalization

### Recommendation (trang chủ)
```python
# hybrid.py → CustomerRecommendationsView
hybrid_score = 0.4 × lstm + 0.35 × graph + 0.25 × rag   # AI score
final_score = hybrid_score + boost × 0.2 − rank × 0.001  # Personalization
```
- **3 nguồn AI** kết hợp: LSTM (chuỗi hành vi) + Graph (quan hệ) + RAG (ngữ nghĩa)
- Personalization boost dựa trên **toàn bộ lịch sử** tương tác
- **Cần training**: LSTM phải được train trước, Neo4j phải build graph

### Chatbot (RAG)
```python
# views.py → _get_personalized_results
rag_score = FAISS_cosine_similarity(query, product)
boosted = rag_score × (1.0 + profile_boost × 0.15)       # Profile boost
if purchased: boosted *= 0.3                               # Penalize purchased
```
- **1 nguồn AI**: Chỉ dùng RAG/FAISS (semantic search)
- Personalization boost **nhẹ hơn** (×0.15 vs ×0.2)
- **Không cần training**: Chỉ cần FAISS index (build 1 lần)

## 6. So sánh RAG trong 2 chức năng

| Aspect                 | Recommendation                          | Chatbot                                   |
|------------------------|-----------------------------------------|-------------------------------------------|
| Vai trò RAG            | 1/3 thành phần hybrid (weight 25%)      | Thành phần **chính** (100%)               |
| Input cho FAISS        | Không có query text (thường skip)       | User query text                           |
| Top-K                  | Hybrid tự quyết                         | 3-5 tuỳ intent                            |
| Post-processing        | Normalize + combine score               | Intent routing + filter + boost           |
| Output format          | Product ID list                         | Natural language text                     |
| LLM Generation         | **Không** — chỉ trả product list        | **Có** — Gemini sinh text                 |

## 7. Data Flow tổng hợp

```
 ┌───────────────────────────────────────────────────────────────────┐
 │                        USER INTERACTION                           │
 │                                                                   │
 │   Browse/Purchase/View                    Chat message             │
 │         │                                      │                  │
 │         ▼                                      ▼                  │
 │   Record Events                          POST /ai/chatbot         │
 │   (view, purchase, add_to_cart)                │                  │
 │         │                                      │                  │
 │         ▼                                      │                  │
 │   ┌──────────────┐                             │                  │
 │   │ ViewEvent    │──┐                          │                  │
 │   │ PurchaseEvent│──┼── Build user_profile     │                  │
 │   │ UserBehavior │──┘       │                  │                  │
 │   └──────────────┘          │                  │                  │
 │                             ▼                  ▼                  │
 │              ┌──────────────────────────────────────┐             │
 │              │        AI PROCESSING LAYER           │             │
 │              │                                      │             │
 │              │  RECOMMENDATION        CHATBOT       │             │
 │              │  ┌────────────┐    ┌──────────────┐  │             │
 │              │  │ LSTM       │    │ Intent Class │  │             │
 │              │  │ Neo4j Graph│    │ FAISS Search │  │             │
 │              │  │ RAG/FAISS  │    │ Gemini LLM   │  │             │
 │              │  └─────┬──────┘    └──────┬───────┘  │             │
 │              │        │                  │          │             │
 │              │     Hybrid           Generate        │             │
 │              │     Score            Response         │             │
 │              │        │                  │          │             │
 │              └────────┼──────────────────┼──────────┘             │
 │                       ▼                  ▼                        │
 │              Product Cards          Chat Response                 │
 │              (Homepage)             (Text + Products)             │
 └───────────────────────────────────────────────────────────────────┘
```

## 8. Khi nào mỗi chức năng được sử dụng

| Tình huống                              | Recommendation | Chatbot |
|------------------------------------------|:--------------:|:-------:|
| User mở trang chủ (đã đăng nhập)        | ✅              |         |
| User mở trang chủ (chưa đăng nhập)      | ✅ (popular)    |         |
| User hỏi "có laptop nào dưới 20tr?"     |                | ✅       |
| User hỏi "giá iPhone bao nhiêu?"        |                | ✅       |
| User hỏi "gợi ý cho tôi"               |                | ✅ (+profile) |
| Xem sản phẩm tương tự                   | ✅ (similar)    |         |
| User hỏi "so sánh iPhone vs Samsung"    |                | ✅       |
| User chào "xin chào"                    |                | ✅       |

## 9. Source Files Reference

| File                            | Chức năng                                      |
|---------------------------------|------------------------------------------------|
| `views.py`                      | API views cho cả Recommendation + Chatbot      |
| `ai/hybrid.py`                  | Hybrid Engine (LSTM + Graph + RAG combine)     |
| `ai/train_ai.py`               | LSTM/GRU/Transformer training + prediction     |
| `ai/graph_service.py`          | Neo4j Knowledge Graph build + query            |
| `ai/rag_service.py`            | FAISS index + Semantic search + Gemini LLM     |
| `models.py`                     | ViewEvent, PurchaseEvent, UserBehavior, Chat*  |
| `frontend/src/pages/Home.jsx`  | Frontend gọi recommendation API                |
| `frontend/src/components/Chat*` | Frontend chat widget gọi chatbot API           |

## 10. Tóm tắt

**Giống nhau:**
- Cùng sử dụng FAISS vector index để tìm sản phẩm liên quan
- Cùng dùng user behavior data (ViewEvent, PurchaseEvent, UserBehavior) để cá nhân hóa
- Cùng dùng `_build_user_profile()` + `_personalization_boost()` để rerank
- Cùng loại trừ sản phẩm đã mua khỏi kết quả

**Khác nhau:**
- **Recommendation** dùng **3 AI engines** (LSTM + Graph + RAG) kết hợp weighted, cần training trước
- **Chatbot** chỉ dùng **RAG** (FAISS + Gemini), không cần training, chỉ cần build index
- **Recommendation** trả về product list thuần tuý, **Chatbot** trả về text tự nhiên (Gemini LLM)
- **Chatbot** có thêm Intent Classification + Chat history + Fallback templates
- **Chatbot** personalization nhẹ hơn (boost ×0.15 vs ×0.2) vì ưu tiên ngữ nghĩa query
