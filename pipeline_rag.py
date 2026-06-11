"""
RAG Pipeline Core — Phiên bản rút gọn cho báo cáo.
File gốc: recommender-service/app/ai/rag_service.py (~891 dòng)

Pipeline:  User Query → Intent Classification → Retrieval (FAISS) → Generation (Gemini LLM)
Vector DB: FAISS + sentence-transformer (paraphrase-multilingual-MiniLM-L12-v2)
LLM:       Google Gemini 2.0 Flash
Fallback:  TF-IDF cosine similarity → Dynamic response templates
"""
import os, json, re, random, unicodedata, threading, logging
import numpy as np, requests
from pathlib import Path

logger = logging.getLogger(__name__)

# ═══════════════════════════════════════════════════════════════════════════════
# CẤU HÌNH
# ═══════════════════════════════════════════════════════════════════════════════

INDEX_DIR = Path(__file__).resolve().parent.parent.parent / 'ai_models'
FAISS_INDEX_PATH = INDEX_DIR / 'faiss_products.index'       # Vector index lưu trên disk
PRODUCT_META_PATH = INDEX_DIR / 'product_metadata.json'     # Metadata sản phẩm kèm theo

GEMINI_API_KEY = os.environ.get('GEMINI_API_KEY', '')
GEMINI_MODEL = os.environ.get('GEMINI_MODEL', 'gemini-2.5-flash-lite')
MIN_SEMANTIC_SCORE = float(os.environ.get('RAG_MIN_SCORE', '0.15'))

# ═══════════════════════════════════════════════════════════════════════════════
# BƯỚC 1: INTENT CLASSIFICATION (Rule-based keyword matching)
# ═══════════════════════════════════════════════════════════════════════════════

# Mapping intent → danh sách từ khóa tiếng Việt + tiếng Anh
CONVERSATION_INTENTS = {
    'product_detail': ['thông tin', 'chi tiết', 'mô tả', 'cấu hình', 'thông số', 'review'],
    'price_query':    ['giá', 'bao nhiêu', 'price', 'mắc không', 'rẻ không'],
    'recommendation': ['gợi ý', 'recommend', 'tư vấn', 'nên mua', 'phù hợp', 'suggest'],
    'compare':        ['so sánh', 'compare', 'khác gì', 'tốt hơn', 'vs'],
    'greeting':       ['xin chào', 'hello', 'hi', 'chào', 'hey'],
}

# Mapping category → aliases để lọc kết quả theo ngành hàng
INTENT_CATEGORY_MAP = {
    'smartphones': ['điện thoại', 'smartphone', 'iphone', 'galaxy'],
    'laptops':     ['laptop', 'macbook', 'máy tính xách tay'],
    'books':       ['sách', 'book', 'novel', 'textbook'],
    'fashion':     ['thời trang', 'fashion', 'quần áo'],
    'electronics': ['điện tử', 'electronics', 'gadget'],
}


def _normalize_text(text):
    """Chuẩn hóa: lowercase → bỏ dấu tiếng Việt → bỏ ký tự đặc biệt."""
    text = str(text or '').strip().lower()
    text = ''.join(ch for ch in unicodedata.normalize('NFD', text)
                   if unicodedata.category(ch) != 'Mn')
    return re.sub(r'\s+', ' ', text)


def detect_intent(query):
    """Phân loại intent dựa trên keyword matching sau khi normalize."""
    q = _normalize_text(query)
    for intent, keywords in CONVERSATION_INTENTS.items():
        for kw in keywords:
            if _normalize_text(kw) in q:
                return intent
    return 'general'  # Fallback → semantic search thông thường


# ═══════════════════════════════════════════════════════════════════════════════
# BƯỚC 2: VECTOR DATABASE — FAISS Index + Embedding
# ═══════════════════════════════════════════════════════════════════════════════

class RAGService:
    """RAG Pipeline: FAISS retrieval + Gemini generation."""

    def __init__(self):
        self._index = None          # FAISS IndexFlatIP (cosine similarity)
        self._model = None          # SentenceTransformer embedding model
        self._products_meta = []    # Metadata sản phẩm (name, price, category, ...)
        self._loaded = False
        self._load_lock = threading.Lock()  # Thread-safe lazy loading

    # ─── Build Index (chạy 1 lần khi có dữ liệu mới) ────────────────────────
    def build_index(self, products):
        """
        Tạo FAISS index từ danh sách sản phẩm.
        Mỗi sản phẩm được embed thành vector 384 chiều từ: name + description + category + metadata.
        """
        import faiss
        from sentence_transformers import SentenceTransformer

        model = SentenceTransformer('paraphrase-multilingual-MiniLM-L12-v2', device='cpu')

        # Tạo text representation cho mỗi sản phẩm
        texts, meta = [], []
        for p in products:
            text_parts = [p.get('name', ''), p.get('description', '')]
            if p.get('domain'):      text_parts.append(f"Domain: {p['domain']}")
            if p.get('category_name'): text_parts.append(f"Category: {p['category_name']}")
            # Thêm domain-specific: author (book), brand (electronics), material (fashion)
            for detail_key in ['book_detail', 'electronics_detail', 'fashion_detail']:
                detail = p.get(detail_key) or {}
                for k, v in detail.items():
                    if v: text_parts.append(f"{k}: {v}")

            text = ' | '.join(t for t in text_parts if t)
            texts.append(text)
            meta.append({
                'id': p['id'], 'name': p.get('name', ''),
                'description': p.get('description', ''), 'price': p.get('price', 0),
                'category': p.get('category', ''), 'category_name': p.get('category_name', ''),
                'domain': p.get('domain', ''), 'text': text,
            })

        # Encode toàn bộ text → vector (normalized cho cosine similarity)
        embeddings = model.encode(texts, normalize_embeddings=True)
        embeddings = np.array(embeddings, dtype='float32')

        # Tạo FAISS IndexFlatIP (Inner Product = Cosine Similarity khi vectors normalized)
        dim = embeddings.shape[1]  # 384
        self._index = faiss.IndexFlatIP(dim)
        self._index.add(embeddings)
        self._products_meta = meta
        self._model = model

        # Lưu artifacts ra disk
        INDEX_DIR.mkdir(parents=True, exist_ok=True)
        faiss.write_index(self._index, str(FAISS_INDEX_PATH))
        with open(PRODUCT_META_PATH, 'w', encoding='utf-8') as f:
            json.dump(meta, f, ensure_ascii=False, indent=2)

        return {'success': True, 'num_products': len(products), 'embedding_dim': dim}

    # ─── Lazy Load (tải index từ disk khi có request đầu tiên) ────────────────
    def _ensure_loaded(self):
        """Thread-safe lazy loading: chỉ tải FAISS + model khi có request đầu tiên."""
        if self._loaded: return True
        with self._load_lock:
            if self._loaded: return True
            import faiss
            self._index = faiss.read_index(str(FAISS_INDEX_PATH))
            with open(PRODUCT_META_PATH, 'r', encoding='utf-8') as f:
                self._products_meta = json.load(f)
            self._model = SentenceTransformer('paraphrase-multilingual-MiniLM-L12-v2', device='cpu')
            self._loaded = True
            return True

    # ═════════════════════════════════════════════════════════════════════════
    # BƯỚC 3: RETRIEVAL — Semantic search + Category filter + Price filter
    # ═════════════════════════════════════════════════════════════════════════
    def search(self, query, top_k=5):
        """
        Tìm kiếm sản phẩm theo ngữ nghĩa.
        Pipeline: Query → Encode → FAISS search → Category filter → Price filter → Rerank
        """
        self._ensure_loaded()

        # 3a. Detect category intent (e.g. "laptop" → chỉ lọc laptops)
        intent_categories = self._detect_intent_categories(query)

        # 3b. Parse price constraints (e.g. "dưới 20 triệu" → max=20000000)
        price_constraints = self._extract_price_constraints(query)

        # 3c. Expand query với category aliases để cải thiện embedding search
        expanded_query = query
        if intent_categories:
            expansions = []
            for cat in intent_categories:
                expansions.extend(INTENT_CATEGORY_MAP.get(cat, []))
            expanded_query = f"{query} {' '.join(expansions)}"

        # 3d. Encode query → vector → FAISS Inner Product search
        query_embedding = self._model.encode([expanded_query], normalize_embeddings=True)
        query_embedding = np.array(query_embedding, dtype='float32')
        search_k = min(top_k * 6, len(self._products_meta))
        scores, indices = self._index.search(query_embedding, search_k)

        # 3e. Filter + Rerank: category match + price match + score threshold
        results = []
        for score, idx in zip(scores[0], indices[0]):
            if idx < 0 or idx >= len(self._products_meta): continue
            meta = self._products_meta[idx]
            if float(score) < MIN_SEMANTIC_SCORE: continue                     # Score threshold
            if not self._matches_price(meta, price_constraints): continue      # Price filter
            if intent_categories:                                               # Category filter
                if not any(self._meta_matches_category(meta, c) for c in intent_categories):
                    continue
            results.append((meta, float(score)))
            if len(results) >= top_k: break

        return results

    # ═════════════════════════════════════════════════════════════════════════
    # BƯỚC 4: GENERATION — Gemini LLM + Fallback templates
    # ═════════════════════════════════════════════════════════════════════════
    def generate_response(self, query, search_results, chat_history=None, intent=None):
        """
        Sinh phản hồi tự nhiên từ kết quả retrieval.
        Flow: Intent routing → Build context → Gemini LLM → Fallback templates
        """
        if intent is None:
            intent = detect_intent(query)

        # 4a. Greeting → trả lời ngay, không cần retrieval
        if intent == 'greeting':
            return random.choice(['Xin chào! 👋 Tôi là trợ lý AI.', 'Chào bạn! 😊'])

        # 4b. Product detail / Price → Fuzzy match tên + gọi Product API
        matched_product = self._find_product_by_name(query)
        if intent == 'product_detail' and matched_product:
            detail = self._fetch_product_detail(matched_product['id'])
            return self._build_detail_response(detail or matched_product, query, chat_history)
        if intent == 'price_query' and matched_product:
            return f"**{matched_product['name']}** có giá **{matched_product['price']:,}đ**."

        # 4c. Build context từ search results
        context_lines = []
        for meta, score in search_results:
            context_lines.append(
                f"- {meta['name']} ({meta['price']:,}đ, {meta['category']}): {meta['description']}"
            )
        context_text = '\n'.join(context_lines) or 'Không tìm thấy sản phẩm phù hợp.'

        # 4d. Chọn system prompt theo intent
        system_prompts = {
            'recommendation': "Bạn là trợ lý AI cửa hàng. Gợi ý sản phẩm phù hợp. Tiếng Việt.",
            'compare':        "Bạn là trợ lý AI. So sánh khách quan, nêu ưu/nhược. Tiếng Việt.",
            'general':        "Bạn là trợ lý AI cửa hàng. Tư vấn cho khách hàng. Tiếng Việt.",
        }
        system_prompt = system_prompts.get(intent, system_prompts['general'])
        user_prompt = f"Sản phẩm liên quan:\n{context_text}\n\nCâu hỏi: {query}"

        # 4e. Gọi Gemini LLM (nếu có API key)
        if GEMINI_API_KEY:
            try:
                return self._generate_with_gemini(system_prompt, user_prompt, chat_history)
            except Exception as e:
                logger.warning(f"Gemini failed: {e}")

        # 4f. Fallback: Dynamic response templates (khi LLM unavailable)
        return self._fallback_response(query, search_results, intent)

    # ─── Gemini LLM call ─────────────────────────────────────────────────────
    def _generate_with_gemini(self, system_prompt, user_prompt, chat_history=None):
        """Gọi Google Gemini 2.0 Flash với conversation history (tối đa 6 tin nhắn)."""
        from google import genai
        client = genai.Client(api_key=GEMINI_API_KEY)

        # Build conversation contents từ chat history
        contents = []
        if chat_history:
            for msg in chat_history[-6:]:  # Giới hạn 6 tin nhắn gần nhất
                role = 'user' if msg['role'] == 'user' else 'model'
                contents.append(genai.types.Content(
                    role=role, parts=[genai.types.Part(text=msg['content'])]
                ))
        contents.append(genai.types.Content(
            role='user', parts=[genai.types.Part(text=user_prompt)]
        ))

        response = client.models.generate_content(
            model=GEMINI_MODEL,
            contents=contents,
            config=genai.types.GenerateContentConfig(
                system_instruction=system_prompt,
                temperature=0.7,
            ),
        )
        return response.text

    # ─── Fallback templates (khi Gemini unavailable) ──────────────────────────
    def _fallback_response(self, query, search_results, intent='general'):
        """Dynamic response templates — nhiều biến thể để tránh lặp."""
        if not search_results:
            return f'Xin lỗi, tôi không tìm thấy sản phẩm phù hợp với "{query}". 🔍'

        parts = ['Đây là gợi ý dành cho bạn:', '']
        for i, (meta, _) in enumerate(search_results[:5], 1):
            parts.append(f"{i}. **{meta['name']}** — {meta['price']:,}đ\n   {meta['description']}")
        parts.append('\nBạn cần tôi tư vấn thêm không? 😊')
        return '\n'.join(parts)

    # ─── Helper methods ──────────────────────────────────────────────────────
    def _detect_intent_categories(self, query):
        """Nhận diện category từ query (e.g. 'laptop gaming' → {'laptops'})."""
        q = _normalize_text(query)
        return {cat for cat, aliases in INTENT_CATEGORY_MAP.items()
                if any(_normalize_text(a) in q for a in aliases)}

    def _extract_price_constraints(self, query):
        """Parse giá từ query (e.g. 'dưới 20 triệu' → {'max': 20000000})."""
        q = _normalize_text(query)
        constraints = {'min': None, 'max': None}
        m = re.search(r'(?:duoi|under|<)\s*(\d[\d.,]*)\s*(trieu|k|million)?', q)
        if m:
            val = int(re.sub(r'[^\d]', '', m.group(1)))
            if m.group(2) and 'trieu' in m.group(2): val *= 1_000_000
            elif m.group(2) and 'k' in m.group(2): val *= 1_000
            constraints['max'] = val
        return constraints

    @staticmethod
    def _matches_price(meta, constraints):
        """Kiểm tra sản phẩm có nằm trong khoảng giá yêu cầu không."""
        if not constraints: return True
        price = meta.get('price', 0) or 0
        if constraints.get('min') and price < constraints['min']: return False
        if constraints.get('max') and price > constraints['max']: return False
        return True

    def _meta_matches_category(self, meta, category):
        """Kiểm tra sản phẩm có thuộc category intent không."""
        cat_name = _normalize_text(meta.get('category_name', ''))
        domain = _normalize_text(meta.get('domain', ''))
        return category in cat_name or category in domain

    def _find_product_by_name(self, query):
        """Fuzzy match tên sản phẩm: exact substring → partial word matching."""
        q = _normalize_text(query)
        best, best_score = None, 0
        for meta in self._products_meta:
            name = _normalize_text(meta.get('name', ''))
            if name in q or q in name:
                if len(name) > best_score: best, best_score = meta, len(name)
            else:
                words = name.split()
                matched = sum(1 for w in words if len(w) > 2 and w in q)
                if matched >= max(1, len(words) // 2) and matched > best_score:
                    best, best_score = meta, matched
        return best

    def _fetch_product_detail(self, product_id):
        """Gọi Product Service API lấy thông tin chi tiết."""
        try:
            from django.conf import settings
            resp = requests.get(f"{settings.PRODUCT_SERVICE_URL}/api/products/{product_id}/", timeout=3)
            return resp.json() if resp.status_code == 200 else None
        except Exception:
            return None

    def _build_detail_response(self, product, query, chat_history=None):
        """Sinh phản hồi chi tiết sản phẩm (LLM hoặc template)."""
        if GEMINI_API_KEY:
            try:
                detail_text = json.dumps(product, ensure_ascii=False, default=str)
                return self._generate_with_gemini(
                    "Trả lời chi tiết về sản phẩm. Tiếng Việt.",
                    f"Sản phẩm:\n{detail_text}\n\nCâu hỏi: {query}",
                    chat_history
                )
            except Exception: pass
        # Template fallback
        name, price = product.get('name', ''), product.get('price', 0)
        return f"**{name}**\n💰 Giá: {price:,}đ\n📝 {product.get('description', '')}"


# ═══════════════════════════════════════════════════════════════════════════════
# SINGLETON — Toàn bộ service dùng chung 1 instance
# ═══════════════════════════════════════════════════════════════════════════════
rag_service = RAGService()
