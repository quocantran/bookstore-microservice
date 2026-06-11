"""
RAG (Retrieval-Augmented Generation) Service for Chatbot.

Pipeline:
  1. Retrieve: Find relevant products from FAISS vector DB using semantic search
  2. Generate: Use LLM (Google Gemini) to produce natural language response

Vector Database: FAISS with sentence-transformer embeddings
LLM: Google Gemini (free tier)
"""
import os
import json
import logging
import random
import re
import threading
import unicodedata
import numpy as np
import requests
from pathlib import Path

logger = logging.getLogger(__name__)

# Force Transformers/Sentence-Transformers to use PyTorch only.
# This avoids expensive TensorFlow initialization on first chatbot request.
os.environ.setdefault('TRANSFORMERS_NO_TF', '1')
os.environ.setdefault('USE_TF', '0')
os.environ.setdefault('USE_TORCH', '1')

INDEX_DIR = Path(__file__).resolve().parent.parent.parent / 'ai_models'
FAISS_INDEX_PATH = INDEX_DIR / 'faiss_products.index'
PRODUCT_META_PATH = INDEX_DIR / 'product_metadata.json'

GEMINI_API_KEY = os.environ.get('GEMINI_API_KEY', '')
GEMINI_MODEL = os.environ.get('GEMINI_MODEL', 'gemini-2.5-flash-lite')
GEMINI_TIMEOUT_SECONDS = float(os.environ.get('GEMINI_TIMEOUT_SECONDS', '8'))
MIN_SEMANTIC_SCORE = float(os.environ.get('RAG_MIN_SCORE', '0.15'))

# Category intent map (vi + en aliases) to avoid cross-category noise.
INTENT_CATEGORY_MAP = {
    'smartphones': [
        'dien thoai', 'điện thoại', 'smartphone', 'phone', 'mobile',
        'iphone', 'android', 'galaxy', 'xiaomi'
    ],
    'laptops': [
        'laptop', 'notebook', 'macbook', 'ultrabook', 'máy tính xách tay', 'may tinh xach tay'
    ],
    'audio': [
        'tai nghe', 'loa', 'headphone', 'earbuds', 'airpods', 'speaker', 'am thanh', 'âm thanh'
    ],
    'technology': [
        'cong nghe', 'công nghệ', 'lap trinh', 'lập trình', 'code', 'coding', 'software'
    ],
    'fiction': [
        'tieu thuyet', 'tiểu thuyết', 'fiction', 'novel', 'truyen', 'truyện'
    ],
    'science': [
        'khoa hoc', 'khoa học', 'science'
    ],
    'fashion': [
        'fashion', 'thoi trang', 'thời trang', 'apparel'
    ],
    'clothing': [
        'quan ao', 'quần áo', 'clothing', "men's clothing", "women's clothing", 'outfit'
    ],
    'books': [
        'book', 'books', 'sach', 'sách', 'novel', 'textbook'
    ],
    'electronics': [
        'electronics', 'electronic', 'điện tử', 'dien tu', 'tech gadgets',
        'gadget', 'devices', 'device'
    ],
}

CONVERSATION_INTENTS = {
    'product_detail': [
        'thông tin', 'thong tin', 'chi tiết', 'chi tiet', 'mô tả', 'mo ta',
        'detail', 'info', 'giới thiệu', 'gioi thieu', 'thông số', 'thong so',
        'specs', 'cấu hình', 'cau hinh', 'review', 'đánh giá', 'danh gia',
    ],
    'price_query': [
        'giá', 'gia', 'bao nhiêu', 'bao nhieu', 'price', 'cost', 'how much',
        'mắc không', 'mac khong', 'rẻ không', 're khong',
    ],
    'recommendation': [
        'gợi ý', 'goi y', 'recommend', 'đề xuất', 'de xuat', 'tư vấn', 'tu van',
        'nên mua', 'nen mua', 'hay mua gì', 'phù hợp', 'phu hop', 'suggest',
        'có gì hay', 'co gi hay', 'sản phẩm nào', 'san pham nao', 'mua gì',
    ],
    'compare': [
        'so sánh', 'so sanh', 'compare', 'khác gì', 'khac gi', 'vs',
        'hay hơn', 'hay hon', 'tốt hơn', 'tot hon', 'nên chọn',
    ],
    'greeting': [
        'xin chào', 'xin chao', 'hello', 'hi', 'chào', 'chao', 'hey',
        'alo', 'bot ơi', 'bot oi',
    ],
}

GREETING_RESPONSES = [
    'Xin chào! 👋 Tôi là trợ lý AI của E-Commerce Store. Bạn cần tìm sản phẩm gì hôm nay?',
    'Chào bạn! 😊 Tôi có thể giúp bạn tìm sách, điện tử, thời trang. Bạn quan tâm gì?',
    'Hello! 🎉 Chào mừng đến E-Commerce Store. Tôi sẵn sàng tư vấn cho bạn!',
    'Chào bạn! Tôi là AI assistant của E-Commerce Store. Hãy hỏi tôi bất cứ điều gì về sản phẩm nhé! 📚',
]

DETAIL_INTROS = [
    'Đây là thông tin chi tiết về **{name}**:',
    'Về sản phẩm **{name}**, đây là những gì bạn cần biết:',
    '**{name}** — thông tin sản phẩm:',
    'Bạn hỏi về **{name}**, đây là chi tiết:',
]

RECOMMEND_INTROS = [
    'Dựa trên yêu cầu của bạn, đây là các sản phẩm phù hợp nhất:',
    'Tôi nghĩ bạn sẽ thích những sản phẩm sau:',
    'Đây là gợi ý dành cho bạn:',
    'Các sản phẩm phù hợp với yêu cầu của bạn:',
]

PRICE_INTROS = [
    '**{name}** hiện có giá **{price}đ**.',
    'Giá của **{name}** là **{price}đ**.',
    'Sản phẩm **{name}** đang được bán với giá **{price}đ**.',
]

COMPARE_INTROS = [
    'Đây là so sánh giữa các sản phẩm bạn quan tâm:',
    'Tôi sẽ so sánh cho bạn:',
]

NO_RESULT_RESPONSES = [
    'Xin lỗi, tôi không tìm thấy sản phẩm phù hợp với "{query}". Bạn thử từ khóa khác nhé!',
    'Hmm, không có kết quả cho "{query}". Bạn có thể mô tả rõ hơn không?',
    'Tôi chưa tìm được sản phẩm nào khớp với "{query}". Thử tìm kiếm khác nhé! 🔍',
]

CLOSING_PHRASES = [
    'Bạn có muốn biết thêm thông tin gì không?',
    'Bạn cần tôi tư vấn thêm không? 😊',
    'Hãy hỏi tôi nếu cần thêm thông tin nhé!',
    'Bạn quan tâm sản phẩm nào, tôi sẵn sàng tư vấn!',
]


class RAGService:
    """
    RAG-based chatbot service.
    Uses FAISS for retrieval and Google Gemini for generation.
    """

    def __init__(self):
        self._index = None
        self._model = None
        self._products_meta = []
        self._loaded = False
        self._load_lock = threading.Lock()
        self._tfidf_vectorizer = None
        self._tfidf_matrix = None

    def is_ready(self):
        has_semantic_backend = (
            (self._index is not None and self._model is not None) or
            (self._tfidf_vectorizer is not None and self._tfidf_matrix is not None)
        )
        return has_semantic_backend and len(self._products_meta) > 0

    @staticmethod
    def _create_embedding_model():
        from sentence_transformers import SentenceTransformer
        import torch as _torch
        _torch.set_default_device('cpu')
        model_name = 'paraphrase-multilingual-MiniLM-L12-v2'
        attempts = [
            {'device': 'cpu', 'model_kwargs': {'low_cpu_mem_usage': False}},
            {'device': 'cpu'},
        ]
        last_error = None
        for kwargs in attempts:
            try:
                return SentenceTransformer(model_name, **kwargs)
            except TypeError:
                last_error = None
                continue
            except Exception as e:
                last_error = e
                if 'meta tensor' in str(e).lower():
                    logger.warning("Retrying SentenceTransformer load after meta tensor init failure.")
                    _torch.set_default_device('cpu')
                    continue
                raise
        if last_error is not None:
            raise last_error
        return SentenceTransformer(model_name, device='cpu')

    def _prepare_tfidf_backend(self):
        from sklearn.feature_extraction.text import TfidfVectorizer

        texts = []
        for meta in self._products_meta:
            text = meta.get('text')
            if not text:
                text = f"{meta.get('name', '')} | {meta.get('description', '')} | {meta.get('category', '')}"
            texts.append(self._normalize_text(text))

        self._tfidf_vectorizer = TfidfVectorizer(ngram_range=(1, 2), strip_accents='unicode')
        self._tfidf_matrix = self._tfidf_vectorizer.fit_transform(texts) if texts else None

    def _semantic_search_with_tfidf(self, expanded_query, search_k):
        from sklearn.metrics.pairwise import cosine_similarity

        if self._tfidf_vectorizer is None or self._tfidf_matrix is None:
            return []
        query_vec = self._tfidf_vectorizer.transform([self._normalize_text(expanded_query)])
        if query_vec.shape[1] == 0:
            return []
        scores = cosine_similarity(query_vec, self._tfidf_matrix)[0]
        sorted_idx = np.argsort(-scores)
        pairs = []
        for idx in sorted_idx[:search_k]:
            pairs.append((float(scores[idx]), int(idx)))
        return pairs

    def _ensure_loaded(self):
        """Lazy-load FAISS index and embedding model."""
        if self.is_ready():
            self._loaded = True
            return True

        if not (FAISS_INDEX_PATH.exists() and PRODUCT_META_PATH.exists()):
            logger.info("FAISS index not found — need to build first.")
            self._loaded = False
            return False

        with self._load_lock:
            if self.is_ready():
                self._loaded = True
                return True
            try:
                import faiss

                index = faiss.read_index(str(FAISS_INDEX_PATH))
                with open(PRODUCT_META_PATH, 'r', encoding='utf-8') as f:
                    products_meta = json.load(f)
                model = None
                tfidf_vectorizer = None
                tfidf_matrix = None
                try:
                    model = self._create_embedding_model()
                except Exception as model_error:
                    logger.warning(
                        f"SentenceTransformer unavailable, switching to TF-IDF semantic backend: {model_error}"
                    )
                    self._products_meta = products_meta
                    self._prepare_tfidf_backend()
                    tfidf_vectorizer = self._tfidf_vectorizer
                    tfidf_matrix = self._tfidf_matrix

                self._index = index
                self._products_meta = products_meta
                self._model = model
                self._tfidf_vectorizer = tfidf_vectorizer
                self._tfidf_matrix = tfidf_matrix
                self._loaded = True
                backend = 'faiss+sentence-transformer' if self._model is not None else 'tfidf-fallback'
                logger.info(f"RAG service loaded: {len(self._products_meta)} products indexed ({backend})")
                return True
            except ImportError as e:
                self._index = None
                self._model = None
                self._products_meta = []
                self._tfidf_vectorizer = None
                self._tfidf_matrix = None
                self._loaded = False
                logger.error(f"Missing dependencies for RAG: {e}")
                return False
            except Exception as e:
                self._index = None
                self._model = None
                self._products_meta = []
                self._tfidf_vectorizer = None
                self._tfidf_matrix = None
                self._loaded = False
                logger.error(f"Failed to load RAG service: {e}")
                return False

    @staticmethod
    def _normalize_text(text):
        text = str(text or '').strip().lower()
        text = ''.join(ch for ch in unicodedata.normalize('NFD', text) if unicodedata.category(ch) != 'Mn')
        text = re.sub(r'\s+', ' ', text)
        return text

    def _detect_intent_categories(self, query):
        q = self._normalize_text(query)
        matched = set()
        for category, aliases in INTENT_CATEGORY_MAP.items():
            for alias in aliases:
                a = self._normalize_text(alias)
                if a and a in q:
                    matched.add(category)
                    break
        return matched

    def _meta_matches_category(self, meta, category):
        cat_name = self._normalize_text(
            str(meta.get('category_name', '')) or str(meta.get('category', ''))
        )
        domain = self._normalize_text(str(meta.get('domain', '')))
        full_text = self._normalize_text(
            f"{meta.get('name', '')} {meta.get('description', '')} {meta.get('text', '')}"
        )
        searchable = f"{cat_name} {domain} {full_text}"

        if category == 'electronics':
            return domain == 'electronics' or any(
                token in cat_name for token in [
                    'smartphones', 'laptops', 'audio', 'technology'
                ]
            )
        if category == 'books':
            return domain == 'book' or any(
                token in cat_name for token in ['fiction', 'science', 'technology']
            )
        if category == 'clothing':
            return any(
                token in cat_name for token in [
                    "men's clothing", "mens clothing",
                    "women's clothing", "womens clothing", "clothing"
                ]
            )
        if category == 'fashion':
            return domain == 'fashion' or any(
                token in cat_name for token in [
                    "men's clothing", "mens clothing",
                    "women's clothing", "womens clothing",
                    "accessories", "fashion", "clothing"
                ]
            )
        if category in cat_name or category in domain:
            return True
        for alias in INTENT_CATEGORY_MAP.get(category, []):
            if self._normalize_text(alias) in searchable:
                return True
        return False

    @staticmethod
    def _parse_number_token(token):
        if token is None:
            return None
        t = str(token).strip().lower()
        digits = re.sub(r'[^\d]', '', t)
        if not digits:
            return None
        value = int(digits)
        # Support Vietnamese/English units, e.g. "19 trieu", "500k", "15 million".
        has_million_unit = (
            'trieu' in t or
            'million' in t or
            re.search(r'\b\d+\s*m\b', t) is not None
        )
        if has_million_unit:
            if value < 1_000_000:
                value *= 1_000_000
        elif any(unit in t for unit in ['k', 'nghin', 'ngan', 'thousand']):
            if value < 100_000:
                value *= 1_000
        return value

    def _extract_price_constraints(self, query):
        """
        Return dict like {'min': x, 'max': y} from natural language query.
        Supports forms: '< 500000', 'less than 500000', 'duoi 500000', 'between 100k and 500k'.
        """
        q = self._normalize_text(query)
        constraints = {'min': None, 'max': None}

        # between X and Y / tu X den Y (supports units like k/trieu/million)
        m_between = re.search(r'(?:between|tu)\s*([a-z0-9\.,\s]+?)\s*(?:and|to|den)\s*([a-z0-9\.,\s]+)', q)
        if m_between:
            a = self._parse_number_token(m_between.group(1))
            b = self._parse_number_token(m_between.group(2))
            if a is not None and b is not None:
                constraints['min'] = min(a, b)
                constraints['max'] = max(a, b)
                return constraints

        m_lt = re.search(r'(?:<|<=|less than|lower than|under|below|duoi|nho hon)\s*([a-z0-9\.,\s]+)', q)
        if m_lt:
            constraints['max'] = self._parse_number_token(m_lt.group(1))

        m_gt = re.search(r'(?:>|>=|more than|greater than|over|above|tren|lon hon)\s*([a-z0-9\.,\s]+)', q)
        if m_gt:
            constraints['min'] = self._parse_number_token(m_gt.group(1))

        return constraints

    def _detect_price_sort_intent(self, query):
        q = self._normalize_text(query)
        high_signals = [
            'cao nhat', 'dat nhat', 'gia cao nhat', 'gia dat nhat',
            'highest', 'most expensive', 'max price', 'gia max'
        ]
        low_signals = [
            'thap nhat', 're nhat', 'gia thap nhat', 'gia re nhat',
            'lowest', 'cheapest', 'min price', 'gia min'
        ]
        if any(sig in q for sig in high_signals):
            return 'desc'
        if any(sig in q for sig in low_signals):
            return 'asc'
        return None

    @staticmethod
    def _matches_price(meta, constraints):
        if not constraints:
            return True
        price = meta.get('price', 0) or 0
        min_v = constraints.get('min')
        max_v = constraints.get('max')
        if min_v is not None and price < min_v:
            return False
        if max_v is not None and price > max_v:
            return False
        return True

    def build_index(self, products):
        """
        Build FAISS index from product data.
        Each product is embedded using its name + description + category.

        Args:
            products: list of dicts with keys: id, name, description, price, category, etc.
        Returns: summary dict
        """
        try:
            import faiss
            from sentence_transformers import SentenceTransformer
        except ImportError as e:
            return {'error': f'Missing dependency: {e}'}

        if not products:
            return {'error': 'No products to index'}

        self._model = self._create_embedding_model()
        self._tfidf_vectorizer = None
        self._tfidf_matrix = None

        # Build text representations for embedding
        texts = []
        meta = []
        for p in products:
            cat_name = p.get('category_name', '') or ''
            domain = p.get('domain', '') or ''
            text_parts = [
                p.get('name', ''),
                p.get('description', ''),
            ]
            if domain:
                text_parts.append(f"Domain: {domain}")
            if cat_name:
                text_parts.append(f"Category: {cat_name}")

            # Add book-specific details
            book_detail = p.get('book_detail') or {}
            if book_detail.get('author'):
                text_parts.append(f"Author: {book_detail['author']}")
            if book_detail.get('publisher'):
                text_parts.append(f"Publisher: {book_detail['publisher']}")

            # Add electronics-specific details
            elec_detail = p.get('electronics_detail') or {}
            if elec_detail.get('brand'):
                text_parts.append(f"Brand: {elec_detail['brand']}")
            for spec_key in ['ram', 'storage', 'display', 'processor']:
                if elec_detail.get(spec_key):
                    text_parts.append(f"{spec_key}: {elec_detail[spec_key]}")

            # Add fashion-specific details
            fashion_detail = p.get('fashion_detail') or {}
            if fashion_detail.get('material'):
                text_parts.append(f"Material: {fashion_detail['material']}")
            if fashion_detail.get('color'):
                text_parts.append(f"Color: {fashion_detail['color']}")

            text = ' | '.join([t for t in text_parts if t])
            texts.append(text)
            meta.append({
                'id': p['id'],
                'name': p.get('name', ''),
                'description': p.get('description', ''),
                'price': p.get('price', 0),
                'category': p.get('category', ''),
                'category_name': cat_name,
                'domain': domain,
                'image_url': p.get('image_url', ''),
                'text': text,
            })

        # Generate embeddings
        embeddings = self._model.encode(texts, show_progress_bar=False, normalize_embeddings=True)
        embeddings = np.array(embeddings, dtype='float32')

        # Build FAISS index (Inner Product for cosine similarity with normalized vectors)
        dim = embeddings.shape[1]
        self._index = faiss.IndexFlatIP(dim)
        self._index.add(embeddings)
        self._products_meta = meta

        # Save to disk
        INDEX_DIR.mkdir(parents=True, exist_ok=True)
        faiss.write_index(self._index, str(FAISS_INDEX_PATH))
        with open(PRODUCT_META_PATH, 'w', encoding='utf-8') as f:
            json.dump(meta, f, ensure_ascii=False, indent=2)

        self._loaded = True
        logger.info(f"FAISS index built: {len(products)} products, dim={dim}")

        return {
            'success': True,
            'num_products': len(products),
            'embedding_dim': dim,
        }

    def search(self, query, top_k=5, allow_lazy_load=True):
        """
        Semantic search: find products most relevant to the query.
        Returns list of (product_meta, score) tuples.
        """
        if allow_lazy_load:
            if not self._ensure_loaded():
                return []
        elif not self.is_ready():
            return []

        intent_categories = self._detect_intent_categories(query)
        price_constraints = self._extract_price_constraints(query)
        price_sort_intent = self._detect_price_sort_intent(query)

        if price_sort_intent:
            candidates = []
            for meta in self._products_meta:
                if intent_categories and not any(self._meta_matches_category(meta, c) for c in intent_categories):
                    continue
                if not self._matches_price(meta, price_constraints):
                    continue
                candidates.append(meta)
            candidates.sort(
                key=lambda m: (m.get('price', 0), m.get('id', 0)),
                reverse=(price_sort_intent == 'desc')
            )
            return [(m, 0.0) for m in candidates[:top_k]]

        # Expand query to help English embedding model understand Vietnamese intent.
        expanded_query = query
        if intent_categories:
            expansions = []
            for cat in intent_categories:
                expansions.extend(INTENT_CATEGORY_MAP.get(cat, []))
            expanded_query = f"{query} {' '.join(expansions)}"

        multiplier = 12 if price_constraints.get('min') is not None or price_constraints.get('max') is not None else 6
        search_k = min(max(top_k * multiplier, top_k), len(self._products_meta))
        scored_indices = []
        if self._model is not None and self._index is not None:
            query_embedding = self._model.encode([expanded_query], normalize_embeddings=True)
            query_embedding = np.array(query_embedding, dtype='float32')
            scores, indices = self._index.search(query_embedding, search_k)
            scored_indices = list(zip(scores[0], indices[0]))
        else:
            scored_indices = self._semantic_search_with_tfidf(expanded_query, search_k)

        results = []
        fallback_unfiltered = []
        for score, idx in scored_indices:
            if idx < len(self._products_meta) and idx >= 0:
                meta = self._products_meta[idx]
                s = float(score)
                # If user asks mainly by price, do not over-filter by semantic threshold.
                if (price_constraints.get('min') is None and price_constraints.get('max') is None) and s < MIN_SEMANTIC_SCORE:
                    continue
                if self._matches_price(meta, price_constraints):
                    fallback_unfiltered.append((meta, s))
                if intent_categories and not any(self._meta_matches_category(meta, c) for c in intent_categories):
                    continue
                if not self._matches_price(meta, price_constraints):
                    continue
                results.append((meta, s))
            if len(results) >= top_k:
                break

        # If strict intent-category filtering removes everything, relax the filter
        # so generic terms like "book/sach" still return useful items.
        if not results and intent_categories and fallback_unfiltered:
            results = fallback_unfiltered[:top_k]

        # Fallback: if query is price-driven and semantic retrieval found nothing,
        # return top affordable products directly from metadata.
        has_price_filter = price_constraints.get('min') is not None or price_constraints.get('max') is not None
        if not results and has_price_filter:
            fallback = []
            for meta in self._products_meta:
                if intent_categories and not any(self._meta_matches_category(meta, c) for c in intent_categories):
                    continue
                if not self._matches_price(meta, price_constraints):
                    continue
                fallback.append(meta)
            fallback.sort(key=lambda m: (m.get('price', 0), m.get('id', 0)))
            results = [(m, 0.0) for m in fallback[:top_k]]

        return results[:top_k]

    def detect_intent(self, query):
        """Detect conversational intent from user query."""
        q = self._normalize_text(query)
        for intent, keywords in CONVERSATION_INTENTS.items():
            for kw in keywords:
                if self._normalize_text(kw) in q:
                    return intent
        return 'general'

    def _find_product_by_name(self, query):
        """Fuzzy match a product name from query against metadata."""
        if not self._products_meta:
            return None
        q = self._normalize_text(query)
        best_match, best_score = None, 0
        for meta in self._products_meta:
            name_norm = self._normalize_text(meta.get('name', ''))
            if not name_norm:
                continue
            if name_norm in q or q in name_norm:
                score = len(name_norm)
                if score > best_score:
                    best_score = score
                    best_match = meta
            else:
                words = name_norm.split()
                matched = sum(1 for w in words if len(w) > 2 and w in q)
                if matched >= max(1, len(words) // 2) and matched > best_score:
                    best_score = matched
                    best_match = meta
        return best_match

    def _fetch_product_detail(self, product_id):
        """Fetch full product detail from product-service."""
        from django.conf import settings as django_settings
        try:
            url = f"{django_settings.PRODUCT_SERVICE_URL}/api/products/{product_id}/"
            resp = requests.get(url, timeout=3)
            if resp.status_code == 200:
                return resp.json()
        except Exception as e:
            logger.warning(f"Product detail fetch failed: {e}")
        return None

    def generate_response(self, query, search_results, chat_history=None, intent=None):
        """
        Generate a chatbot response with intent-aware routing.
        """
        if intent is None:
            intent = self.detect_intent(query)

        if intent == 'greeting':
            return random.choice(GREETING_RESPONSES)

        matched_product = self._find_product_by_name(query)

        if intent == 'product_detail' and matched_product:
            detail = self._fetch_product_detail(matched_product['id'])
            return self._build_detail_response(detail or matched_product, query, chat_history)

        if intent == 'price_query' and matched_product:
            return self._build_price_response(matched_product)

        if intent == 'compare':
            return self._build_compare_response(search_results, query, chat_history)

        product_context = []
        for meta, score in search_results:
            product_context.append(
                f"- {meta['name']} (ID: {meta['id']}, Price: {meta['price']:,}đ, "
                f"Category: {meta['category']}): {meta['description']}"
            )
        context_text = '\n'.join(product_context) if product_context else 'Không tìm thấy sản phẩm phù hợp.'

        system_prompts = {
            'recommendation': (
                "Bạn là trợ lý tư vấn sản phẩm thân thiện của E-Commerce Store.\n"
                "Nhiệm vụ: Gợi ý sản phẩm phù hợp cho khách hàng dựa trên danh sách sản phẩm liên quan.\n"
                "Quy tắc:\n"
                "- Trả lời súc tích nhưng hữu ích, mang tính chất tư vấn và trò chuyện (độ dài khoảng 80-150 từ).\n"
                "- Chỉ gợi ý tối đa 3 sản phẩm phù hợp nhất.\n"
                "- Mỗi sản phẩm mô tả cực kỳ ngắn gọn trong 1-2 câu.\n"
                "- Luôn luôn đưa ra khuyến nghị cụ thể, có thứ tự ưu tiên hoặc có mục riêng 'Mình khuyên bạn chọn [Tên sản phẩm] vì...' ở cuối để giúp người dùng đưa ra quyết định mua hàng rõ ràng.\n"
                "- Tuyệt đối KHÔNG sử dụng bảng markdown (markdown table).\n"
                "- Trả lời bằng tiếng Việt."
            ),
            'product_detail': (
                "Bạn là trợ lý tư vấn sản phẩm của E-Commerce Store.\n"
                "Nhiệm vụ: Tư vấn chi tiết về sản phẩm khách hàng hỏi.\n"
                "Quy tắc:\n"
                "- Trả lời súc tích nhưng hữu ích, độ dài khoảng 100-200 từ.\n"
                "- Cung cấp tóm tắt ngắn về sản phẩm.\n"
                "- Liệt kê đúng 3 ưu điểm nổi bật nhất của sản phẩm.\n"
                "- Chỉ rõ đối tượng khách hàng nào nên mua sản phẩm này.\n"
                "- KHÔNG gợi ý sản phẩm khác.\n"
                "- Tuyệt đối KHÔNG sử dụng bảng markdown (markdown table).\n"
                "- Trả lời bằng tiếng Việt."
            ),
            'general': (
                "Bạn là trợ lý tư vấn sản phẩm của E-Commerce Store.\n"
                "Nhiệm vụ: Dựa trên thông tin sản phẩm, tư vấn cho khách hàng.\n"
                "Quy tắc:\n"
                "- Trả lời súc tích nhưng hữu ích (dưới 200 từ).\n"
                "- Ưu tiên đưa ra khuyến nghị cụ thể thay vì chỉ liệt kê.\n"
                "- Nêu tối đa 3 lựa chọn phù hợp nhất.\n"
                "- Mỗi lựa chọn mô tả trong 1-2 câu ngắn.\n"
                "- Luôn có phần kết luận hoặc đề xuất cuối cùng để hướng dẫn người dùng.\n"
                "- Tuyệt đối KHÔNG sử dụng bảng markdown (markdown table).\n"
                "- Trả lời bằng tiếng Việt."
            ),
        }
        system_prompt = system_prompts.get(intent, system_prompts['general'])

        user_prompt = f"""Danh sách sản phẩm liên quan:
{context_text}

Câu hỏi khách hàng: {query}"""

        if GEMINI_API_KEY:
            try:
                return self._generate_with_gemini(system_prompt, user_prompt, chat_history)
            except Exception as e:
                logger.warning(f"Gemini API failed: {e}")

        return self._fallback_response(query, search_results, intent=intent)

    def _build_detail_response(self, product, query, chat_history=None):
        """Build a detailed product response."""
        name = product.get('name', 'Sản phẩm')
        price = product.get('price', 0)
        desc = product.get('description', '')

        if GEMINI_API_KEY:
            prompt = (
                "Bạn là trợ lý tư vấn sản phẩm của E-Commerce Store.\n"
                "Nhiệm vụ: Tư vấn chi tiết về sản phẩm khách hàng hỏi.\n"
                "Quy tắc:\n"
                "- Trả lời súc tích nhưng hữu ích, độ dài khoảng 100-200 từ.\n"
                "- Cung cấp tóm tắt ngắn về sản phẩm.\n"
                "- Liệt kê đúng 3 ưu điểm nổi bật nhất của sản phẩm dưới dạng gạch đầu dòng.\n"
                "- Chỉ rõ đối tượng khách hàng nào nên mua sản phẩm này.\n"
                "- KHÔNG gợi ý sản phẩm khác.\n"
                "- Tuyệt đối KHÔNG sử dụng bảng markdown (markdown table).\n"
                "- Trả lời bằng tiếng Việt."
            )
            detail_text = json.dumps(product, ensure_ascii=False, default=str)
            user_prompt = f"Thông tin sản phẩm:\n{detail_text}\n\nCâu hỏi: {query}"
            try:
                return self._generate_with_gemini(prompt, user_prompt, chat_history)
            except Exception as e:
                logger.warning(f"Gemini detail failed: {e}")

        parts = [random.choice(DETAIL_INTROS).format(name=name)]
        parts.append(f"\n💰 **Giá:** {price:,}đ")
        if desc:
            parts.append(f"📝 **Mô tả:** {desc}")

        book = product.get('book_detail') or {}
        if book:
            if book.get('author'):
                parts.append(f"✍️ **Tác giả:** {book['author']}")
            if book.get('publisher'):
                parts.append(f"🏢 **NXB:** {book['publisher']}")
            if book.get('pages'):
                parts.append(f"📄 **Số trang:** {book['pages']}")

        elec = product.get('electronic_detail') or product.get('electronics_detail') or {}
        if elec:
            if elec.get('brand'):
                parts.append(f"🏷️ **Thương hiệu:** {elec['brand']}")
            specs = elec.get('specs') or {}
            if specs:
                spec_lines = [f"  - {k}: {v}" for k, v in specs.items()]
                parts.append(f"⚙️ **Thông số:**\n" + '\n'.join(spec_lines))

        fashion = product.get('fashion_detail') or {}
        if fashion:
            if fashion.get('material'):
                parts.append(f"🧵 **Chất liệu:** {fashion['material']}")
            if fashion.get('color'):
                parts.append(f"🎨 **Màu sắc:** {fashion['color']}")

        parts.append(f"\n{random.choice(CLOSING_PHRASES)}")
        return '\n'.join(parts)

    def _build_price_response(self, product):
        """Build a price-focused response."""
        name = product.get('name', 'Sản phẩm')
        price = product.get('price', 0)
        resp = random.choice(PRICE_INTROS).format(name=name, price=f"{price:,}")
        cat = product.get('category', '')
        if cat:
            resp += f" (Danh mục: {cat})"
        resp += f"\n\n{random.choice(CLOSING_PHRASES)}"
        return resp

    def _build_compare_response(self, search_results, query, chat_history=None):
        """Build a comparison response."""
        if len(search_results) < 2:
            return self._fallback_response(query, search_results, intent='compare')

        if GEMINI_API_KEY:
            context = []
            for meta, _ in search_results[:4]:
                context.append(f"- {meta['name']}: {meta['price']:,}đ — {meta['description']}")
            prompt = (
                "Bạn là trợ lý tư vấn sản phẩm của E-Commerce Store.\n"
                "Nhiệm vụ: So sánh các sản phẩm một cách khách quan, giúp người dùng lựa chọn.\n"
                "Quy tắc:\n"
                "- Trả lời súc tích nhưng hữu ích (độ dài khoảng 150-250 từ).\n"
                "- So sánh dựa trên 3-5 tiêu chí quan trọng nhất (ví dụ: giá cả, cấu hình/tính năng, mục đích sử dụng) dưới dạng gạch đầu dòng ngắn gọn.\n"
                "- Kết luận rõ ràng sản phẩm nào phù hợp với đối tượng/nhu cầu nào.\n"
                "- Tuyệt đối KHÔNG sử dụng bảng markdown (markdown table).\n"
                "- Trả lời bằng tiếng Việt."
            )
            user_prompt = f"Sản phẩm:\n" + '\n'.join(context) + f"\n\nYêu cầu: {query}"
            try:
                return self._generate_with_gemini(prompt, user_prompt, chat_history)
            except Exception as e:
                logger.warning(f"Gemini compare failed: {e}")

        parts = [random.choice(COMPARE_INTROS), '']
        for i, (meta, _) in enumerate(search_results[:4], 1):
            parts.append(
                f"{i}. **{meta['name']}** — {meta['price']:,}đ\n"
                f"   {meta['description']}"
            )
        parts.append(f"\n{random.choice(CLOSING_PHRASES)}")
        return '\n'.join(parts)

    def _generate_with_gemini(self, system_prompt, user_prompt, chat_history=None):
        """Use Google Gemini API for generation."""
        try:
            from google import genai
        except ImportError:
            import google.generativeai as genai_old
            return self._generate_with_gemini_legacy(genai_old, system_prompt, user_prompt, chat_history)

        client = genai.Client(api_key=GEMINI_API_KEY)
        contents = []
        if chat_history:
            for msg in chat_history[-6:]:
                role = 'user' if msg['role'] == 'user' else 'model'
                contents.append(genai.types.Content(role=role, parts=[genai.types.Part(text=msg['content'])]))
        contents.append(genai.types.Content(role='user', parts=[genai.types.Part(text=user_prompt)]))

        response = client.models.generate_content(
            model=GEMINI_MODEL,
            contents=contents,
            config=genai.types.GenerateContentConfig(
                system_instruction=system_prompt,
                temperature=0.7,
            ),
        )
        return response.text

    def _generate_with_gemini_legacy(self, genai, system_prompt, user_prompt, chat_history=None):
        """Legacy fallback using deprecated google.generativeai."""
        genai.configure(api_key=GEMINI_API_KEY)
        model = genai.GenerativeModel(
            model_name=GEMINI_MODEL,
            system_instruction=system_prompt
        )
        history = []
        if chat_history:
            for msg in chat_history[-6:]:
                role = 'user' if msg['role'] == 'user' else 'model'
                history.append({'role': role, 'parts': [msg['content']]})
        chat = model.start_chat(history=history)
        response = chat.send_message(
            user_prompt,
            request_options={'timeout': GEMINI_TIMEOUT_SECONDS}
        )
        return response.text

    def _fallback_response(self, query, search_results, intent='general'):
        """Intent-aware dynamic fallback when LLM is not available."""
        if not search_results:
            return random.choice(NO_RESULT_RESPONSES).format(query=query)

        if intent == 'recommendation' or intent == 'general':
            parts = [random.choice(RECOMMEND_INTROS), '']
            for i, (meta, score) in enumerate(search_results[:5], 1):
                parts.append(
                    f"{i}. **{meta['name']}** — {meta['price']:,}đ\n"
                    f"   {meta['description']}"
                )
            parts.append(f"\n{random.choice(CLOSING_PHRASES)}")
            return '\n'.join(parts)

        if intent == 'product_detail':
            meta = search_results[0][0]
            parts = [random.choice(DETAIL_INTROS).format(name=meta['name'])]
            parts.append(f"\n💰 **Giá:** {meta['price']:,}đ")
            parts.append(f"📝 **Mô tả:** {meta['description']}")
            parts.append(f"📂 **Danh mục:** {meta.get('category', '')}")
            parts.append(f"\n{random.choice(CLOSING_PHRASES)}")
            return '\n'.join(parts)

        if intent == 'compare':
            return self._build_compare_response(search_results, query)

        parts = [random.choice(RECOMMEND_INTROS), '']
        for i, (meta, score) in enumerate(search_results[:5], 1):
            parts.append(
                f"{i}. **{meta['name']}** — {meta['price']:,}đ\n"
                f"   {meta['description']}"
            )
        parts.append(f"\n{random.choice(CLOSING_PHRASES)}")
        return '\n'.join(parts)


# Singleton
rag_service = RAGService()
