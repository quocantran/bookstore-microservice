"""
Recommender Service Views — AI-Powered Edition
Combines: LSTM (sequence), Neo4j (graph), RAG (semantic) → Hybrid recommendations + Chatbot
"""
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.conf import settings
from django.db.models import Count
from django.utils import timezone
from drf_yasg.utils import swagger_auto_schema
from drf_yasg import openapi
from datetime import timedelta
from collections import Counter
import requests, logging, uuid

from .models import PurchaseEvent, ViewEvent, UserBehavior, ChatSession, ChatMessage
from .serializers import (
    RecordPurchaseSerializer, RecordViewSerializer, RecordBehaviorSerializer,
    ChatRequestSerializer, HybridRecommendRequestSerializer,
)

logger = logging.getLogger(__name__)
TIMEOUT = 3   # fast-fail so the service stays responsive when product-service is down


def _get(url, params=None):
    try:
        resp = requests.get(url, params=params, timeout=TIMEOUT)
        if resp.status_code == 200:
            return resp.json()
    except requests.RequestException as e:
        logger.warning(f"GET {url} failed: {e}")
    return None


def _fetch_products_by_ids(product_ids):
    if not product_ids:
        return []
    products = []
    for pid in product_ids:
        data = _get(f"{settings.PRODUCT_SERVICE_URL}/api/products/{pid}/")
        if data:
            products.append(data)
    return products


def _get_all_products():
    all_products = _get(f"{settings.PRODUCT_SERVICE_URL}/api/products/")
    if not all_products:
        return []
    if isinstance(all_products, dict) and 'results' in all_products:
        return all_products['results']
    return all_products if isinstance(all_products, list) else []


def _normalize_tag(value):
    return str(value or '').strip().lower()


def _product_tags(product):
    tags = set()
    domain = _normalize_tag(product.get('domain'))
    category_name = _normalize_tag(product.get('category_name'))
    category = _normalize_tag(product.get('category'))
    if domain:
        tags.add(f"domain:{domain}")
    if category_name:
        tags.add(f"category:{category_name}")
    if category and not category.isdigit():
        tags.add(f"category:{category}")
    return tags


def _build_user_profile(product_ids, product_map):
    profile = Counter()
    for pid in product_ids:
        p = product_map.get(pid)
        if not p:
            continue
        for tag in _product_tags(p):
            profile[tag] += 1
    return profile


def _personalization_boost(product, user_profile):
    if not user_profile:
        return 0.0
    tags = _product_tags(product)
    return sum(user_profile.get(tag, 0) for tag in tags)


# ═══════════════════════════════════════════════════════════════════
#  ORIGINAL ENDPOINTS (backward-compatible)
# ═══════════════════════════════════════════════════════════════════

class SimilarProductsView(APIView):
    """GET /api/recommendations/products/{product_id}/similar/?limit=4"""
    @swagger_auto_schema(
        operation_description="Get similar products (hybrid: graph + content + collaborative)",
        manual_parameters=[openapi.Parameter('limit', openapi.IN_QUERY, type=openapi.TYPE_INTEGER, default=4)],
    )
    def get(self, request, product_id):
        limit = int(request.query_params.get('limit', 4))
        product = _get(f"{settings.PRODUCT_SERVICE_URL}/api/products/{product_id}/")
        if not product:
            return Response({'similar_products': []})

        # Try hybrid similar (Graph + RAG)
        try:
            from .ai.hybrid import hybrid_similar
            hybrid = hybrid_similar(product_id, query=product.get('name', ''), limit=limit)
            if hybrid:
                pids = [h['product_id'] for h in hybrid]
                products = _fetch_products_by_ids(pids)
                return Response({'similar_products': products, 'ai_scores': hybrid})
        except Exception as e:
            logger.warning(f"Hybrid similar failed, falling back: {e}")

        # Fallback: collaborative + content-based
        collab_ids = self._collaborative_filter(product_id, limit * 2)
        content_ids = self._content_based(product, product_id, limit * 2)
        seen, merged_ids = set(), []
        for pid in collab_ids + content_ids:
            if pid not in seen and pid != product_id:
                seen.add(pid); merged_ids.append(pid)
            if len(merged_ids) >= limit:
                break
        if len(merged_ids) < limit:
            for p in _get_all_products():
                pid = p.get('id')
                if pid not in seen and pid != product_id:
                    seen.add(pid); merged_ids.append(pid)
                if len(merged_ids) >= limit:
                    break
        products = _fetch_products_by_ids(merged_ids[:limit])
        return Response({'similar_products': products})

    def _collaborative_filter(self, product_id, limit):
        events = PurchaseEvent.objects.filter(product_id=product_id)
        order_ids = list(events.values_list('order_id', flat=True).distinct())
        if not order_ids:
            return []
        co = (PurchaseEvent.objects.filter(order_id__in=order_ids)
              .exclude(product_id=product_id).values('product_id')
              .annotate(freq=Count('id')).order_by('-freq')[:limit])
        return [i['product_id'] for i in co]

    def _content_based(self, product, product_id, limit):
        all_products = _get_all_products()
        scored = []
        base_author = (product.get('book_detail') or {}).get('author')
        for p in all_products:
            if p.get('id') == product_id:
                continue
            score = 0
            if p.get('category') and p['category'] == product.get('category'):
                score += 2
            cur_author = (p.get('book_detail') or {}).get('author')
            if base_author and cur_author and cur_author == base_author:
                score += 1
            if score > 0:
                scored.append((score, p['id']))
        scored.sort(key=lambda x: -x[0])
        return [pid for _, pid in scored[:limit]]


class PopularProductsView(APIView):
    """GET /api/recommendations/popular/?limit=6"""
    @swagger_auto_schema(
        operation_description="Get popular/trending products",
        manual_parameters=[
            openapi.Parameter('limit', openapi.IN_QUERY, type=openapi.TYPE_INTEGER, default=6),
            openapi.Parameter('days', openapi.IN_QUERY, type=openapi.TYPE_INTEGER, default=30),
        ],
    )
    def get(self, request):
        limit = int(request.query_params.get('limit', 6))
        days = int(request.query_params.get('days', 30))
        cutoff = timezone.now() - timedelta(days=days)
        purchase_counts = (PurchaseEvent.objects.filter(created_at__gte=cutoff)
                           .values('product_id').annotate(freq=Count('id')).order_by('-freq')[:limit*2])
        view_counts = (ViewEvent.objects.filter(created_at__gte=cutoff)
                       .values('product_id').annotate(freq=Count('id')).order_by('-freq')[:limit*2])
        scores = Counter()
        for i in purchase_counts: scores[i['product_id']] += i['freq'] * 3
        for i in view_counts: scores[i['product_id']] += i['freq']
        top_ids = [pid for pid, _ in scores.most_common(limit)]
        if not top_ids:
            return Response({'popular_products': _get_all_products()[:limit]})
        return Response({'popular_products': _fetch_products_by_ids(top_ids)})


class CustomerRecommendationsView(APIView):
    """GET /api/recommendations/customer/{customer_id}/?limit=6"""
    @swagger_auto_schema(
        operation_description="Personalized recommendations (hybrid AI)",
        manual_parameters=[openapi.Parameter('limit', openapi.IN_QUERY, type=openapi.TYPE_INTEGER, default=6)],
    )
    def get(self, request, customer_id):
        limit = int(request.query_params.get('limit', 6))
        purchased_ids = set(PurchaseEvent.objects.filter(customer_id=customer_id)
                            .values_list('product_id', flat=True).distinct())
        viewed_ids = set(ViewEvent.objects.filter(customer_id=customer_id)
                         .values_list('product_id', flat=True).distinct())
        # Get recent behavior sequence for LSTM
        recent = list(UserBehavior.objects.filter(user_id=customer_id)
                      .order_by('-timestamp').values_list('product_id', flat=True)[:20])
        recent.reverse()
        all_products = _get_all_products()
        product_map = {p['id']: p for p in all_products}
        user_profile = _build_user_profile(list(viewed_ids) + list(purchased_ids) + recent, product_map)

        # Try hybrid recommendation ONLY if user has real behavior data
        has_behavior = len(recent) > 0 or len(purchased_ids) > 0 or len(viewed_ids) > 0
        if has_behavior:
            try:
                from .ai.hybrid import hybrid_recommend
                hybrid = hybrid_recommend(
                    user_id=customer_id, product_sequence=recent if recent else None,
                    limit=limit, exclude_ids=purchased_ids,
                )
                if hybrid:
                    scored_candidates = []
                    for rank, item in enumerate(hybrid):
                        pid = item['product_id']
                        if pid in purchased_ids:
                            continue
                        product = product_map.get(pid)
                        if not product:
                            continue
                        ai_score = float(item.get('score', 0.0))
                        # Keep AI ranking signal, but strongly boost user's preferred domain/category.
                        personalization = _personalization_boost(product, user_profile)
                        final_score = ai_score + personalization * 0.2 - rank * 1e-3
                        scored_candidates.append((final_score, pid, item))

                    if scored_candidates:
                        scored_candidates.sort(key=lambda x: -x[0])
                        top = scored_candidates[:limit]
                        pids = [pid for _, pid, _ in top]
                        products = _fetch_products_by_ids(pids)
                        ai_scores = [item for _, _, item in top]
                        return Response({'recommendations': products, 'ai_scores': ai_scores})
                    pids = [h['product_id'] for h in hybrid if h['product_id'] not in purchased_ids][:limit]
                    if pids:
                        products = _fetch_products_by_ids(pids)
                        return Response({'recommendations': products, 'ai_scores': hybrid[:limit]})
                    products = _fetch_products_by_ids(pids)
                    return Response({'recommendations': products, 'ai_scores': hybrid})
            except Exception as e:
                logger.warning(f"Hybrid recommend failed, falling back: {e}")

        # Fallback: profile-first recommendations based on user's real behavior.
        collab_ids = []
        if purchased_ids:
            order_ids = list(PurchaseEvent.objects.filter(customer_id=customer_id)
                             .values_list('order_id', flat=True).distinct())
            co = (PurchaseEvent.objects.filter(order_id__in=order_ids)
                  .exclude(product_id__in=purchased_ids).values('product_id')
                  .annotate(freq=Count('id')).order_by('-freq')[:limit*2])
            collab_ids = [i['product_id'] for i in co]

        seen, merged = set(), []

        if user_profile:
            preferred_products = []
            for p in all_products:
                pid = p.get('id')
                if not pid or pid in seen or pid in purchased_ids:
                    continue
                boost = _personalization_boost(p, user_profile)
                if boost > 0:
                    preferred_products.append((boost, pid))
            preferred_products.sort(key=lambda x: (-x[0], x[1]))
            for _, pid in preferred_products:
                seen.add(pid)
                merged.append(pid)
                if len(merged) >= limit:
                    break

        if len(merged) < limit:
            for pid in collab_ids:
                if pid not in seen and pid not in purchased_ids:
                    seen.add(pid); merged.append(pid)
                if len(merged) >= limit:
                    break

        if len(merged) < limit:
            for p in all_products:
                pid = p.get('id')
                if pid not in seen and pid not in purchased_ids:
                    seen.add(pid); merged.append(pid)
                if len(merged) >= limit: break
        return Response({'recommendations': _fetch_products_by_ids(merged[:limit])})


class RecordPurchaseView(APIView):
    """POST /api/recommendations/record-purchase/"""
    @swagger_auto_schema(request_body=RecordPurchaseSerializer, responses={201: 'Event recorded'})
    def post(self, request):
        s = RecordPurchaseSerializer(data=request.data)
        if not s.is_valid():
            return Response(s.errors, status=status.HTTP_400_BAD_REQUEST)
        PurchaseEvent.objects.create(**s.validated_data)
        # Also record as UserBehavior
        UserBehavior.objects.create(
            user_id=s.validated_data['customer_id'],
            product_id=s.validated_data['product_id'],
            action='purchase',
        )
        return Response({'success': True}, status=status.HTTP_201_CREATED)


class RecordView(APIView):
    """POST /api/recommendations/record-view/"""
    @swagger_auto_schema(request_body=RecordViewSerializer, responses={201: 'Event recorded'})
    def post(self, request):
        s = RecordViewSerializer(data=request.data)
        if not s.is_valid():
            return Response(s.errors, status=status.HTTP_400_BAD_REQUEST)
        ViewEvent.objects.create(**s.validated_data)
        if s.validated_data.get('customer_id'):
            UserBehavior.objects.create(
                user_id=s.validated_data['customer_id'],
                product_id=s.validated_data['product_id'],
                action='view',
            )
        return Response({'success': True}, status=status.HTTP_201_CREATED)


# ═══════════════════════════════════════════════════════════════════
#  NEW AI ENDPOINTS
# ═══════════════════════════════════════════════════════════════════

class RecordBehaviorView(APIView):
    """POST /api/ai/record-behavior/ — Log any user behavior for AI training."""
    @swagger_auto_schema(request_body=RecordBehaviorSerializer, responses={201: 'Behavior recorded'})
    def post(self, request):
        s = RecordBehaviorSerializer(data=request.data)
        if not s.is_valid():
            return Response(s.errors, status=status.HTTP_400_BAD_REQUEST)
        UserBehavior.objects.create(**s.validated_data)
        return Response({'success': True}, status=status.HTTP_201_CREATED)


class HybridRecommendView(APIView):
    """
    GET /api/ai/recommend?user_id=1  — Hybrid AI recommendation
    POST /api/ai/recommend — with body {user_id, product_ids, query, limit}
    """
    @swagger_auto_schema(
        operation_description="Hybrid AI recommendation: LSTM + Graph + RAG",
        manual_parameters=[
            openapi.Parameter('user_id', openapi.IN_QUERY, type=openapi.TYPE_INTEGER),
            openapi.Parameter('limit', openapi.IN_QUERY, type=openapi.TYPE_INTEGER, default=10),
        ],
    )
    def get(self, request):
        user_id = request.query_params.get('user_id')
        limit = int(request.query_params.get('limit', 10))
        if not user_id:
            return Response({'error': 'user_id required'}, status=400)
        user_id = int(user_id)
        recent = list(UserBehavior.objects.filter(user_id=user_id)
                      .order_by('-timestamp').values_list('product_id', flat=True)[:20])
        recent.reverse()
        purchased_ids = set(PurchaseEvent.objects.filter(customer_id=user_id)
                            .values_list('product_id', flat=True).distinct())
        try:
            from .ai.hybrid import hybrid_recommend
            results = hybrid_recommend(
                user_id=user_id, product_sequence=recent if recent else None,
                limit=limit, exclude_ids=purchased_ids,
            )
            pids = [r['product_id'] for r in results]
            products = _fetch_products_by_ids(pids)
            return Response({'recommendations': products, 'ai_scores': results})
        except Exception as e:
            logger.error(f"Hybrid recommend error: {e}")
            return Response({'recommendations': _get_all_products()[:limit], 'ai_scores': []})

    @swagger_auto_schema(request_body=HybridRecommendRequestSerializer)
    def post(self, request):
        s = HybridRecommendRequestSerializer(data=request.data)
        if not s.is_valid():
            return Response(s.errors, status=400)
        d = s.validated_data
        try:
            from .ai.hybrid import hybrid_recommend
            results = hybrid_recommend(
                user_id=d.get('user_id'), product_sequence=d.get('product_ids'),
                query=d.get('query'), limit=d.get('limit', 10),
            )
            pids = [r['product_id'] for r in results]
            products = _fetch_products_by_ids(pids)
            return Response({'recommendations': products, 'ai_scores': results})
        except Exception as e:
            logger.error(f"Hybrid recommend error: {e}")
            return Response({'recommendations': [], 'error': str(e)}, status=500)


class ChatbotView(APIView):
    """
    POST /api/ai/chatbot — RAG-based chatbot
    Body: {query, session_id?, user_id?}
    """
    @swagger_auto_schema(request_body=ChatRequestSerializer)
    def post(self, request):
        s = ChatRequestSerializer(data=request.data)
        if not s.is_valid():
            return Response(s.errors, status=400)
        query = s.validated_data['query']
        session_id = s.validated_data.get('session_id') or str(uuid.uuid4())[:16]
        user_id = s.validated_data.get('user_id')

        # Get or create session
        session, created = ChatSession.objects.get_or_create(
            session_id=session_id, defaults={'user_id': user_id}
        )
        if not created and user_id and not session.user_id:
            session.user_id = user_id
            session.save()
        # Load latest 10 messages then restore chronological order
        # (Django queryset does not support negative indexing like [-10:])
        history_qs = session.messages.order_by('-created_at').values('role', 'content')[:10]
        history = list(reversed(list(history_qs)))

        try:
            from .ai.rag_service import rag_service, FAISS_INDEX_PATH, PRODUCT_META_PATH

            ready = rag_service.is_ready() or (
                FAISS_INDEX_PATH.exists() and PRODUCT_META_PATH.exists() and rag_service._ensure_loaded()
            )
            if ready:
                intent = rag_service.detect_intent(query)

                if intent == 'greeting':
                    search_results = []
                elif intent == 'recommendation' and user_id:
                    search_results = self._get_personalized_results(
                        user_id, query, rag_service, limit=5)
                else:
                    search_top_k = 5 if intent in ('recommendation', 'general', 'compare') else 3
                    search_results = rag_service.search(query, top_k=search_top_k, allow_lazy_load=False)

                response_text = rag_service.generate_response(
                    query, search_results, chat_history=history, intent=intent)

                product_limit = 5 if intent in ('recommendation', 'general') else 3
                top_results = search_results[:product_limit]
                top_pids = [m['id'] for m, _ in top_results]
                
                # Fetch full product details dynamically to get latest image_url & domain without retraining index
                fetched_products = _fetch_products_by_ids(top_pids)
                fetched_map = {p['id']: p for p in fetched_products}
                
                related_products = []
                for m, sc in top_results:
                    p_detail = fetched_map.get(m['id'])
                    if p_detail:
                        related_products.append({
                            'id': m['id'],
                            'name': m['name'],
                            'price': m['price'],
                            'domain': p_detail.get('domain', ''),
                            'image_url': p_detail.get('image_url', ''),
                            'score': round(sc, 3)
                        })
                    else:
                        related_products.append({
                            'id': m['id'],
                            'name': m['name'],
                            'price': m['price'],
                            'domain': m.get('domain', ''),
                            'image_url': m.get('image_url', ''),
                            'score': round(sc, 3)
                        })
            else:
                if not (FAISS_INDEX_PATH.exists() and PRODUCT_META_PATH.exists()):
                    response_text = (
                        "AI chatbot chưa sẵn sàng vì chưa có FAISS index. "
                        "Vui lòng chạy train trước (POST /api/ai/train/ hoặc python manage.py train_ai)."
                    )
                else:
                    response_text = "AI chatbot đang khởi động model, vui lòng thử lại sau vài giây."
                related_products = []
        except Exception as e:
            logger.error(f"RAG chatbot error: {e}")
            response_text = f"Xin lỗi, hệ thống AI đang bảo trì. Bạn có thể tìm kiếm sản phẩm trực tiếp."
            related_products = []

        # Save messages
        ChatMessage.objects.create(session=session, role='user', content=query)
        ChatMessage.objects.create(session=session, role='assistant', content=response_text)

        return Response({
            'response': response_text,
            'session_id': session_id,
            'products': related_products,
        })

    def _get_personalized_results(self, user_id, query, rag_service, limit=5):
        """
        Combine user's real-time behavior with semantic search for personalized results.
        No retraining needed — uses live ViewEvent/PurchaseEvent data.
        """
        viewed_pids = list(ViewEvent.objects.filter(customer_id=user_id)
                           .values_list('product_id', flat=True).distinct())
        purchased_pids = list(PurchaseEvent.objects.filter(customer_id=user_id)
                              .values_list('product_id', flat=True).distinct())
        recent_pids = list(UserBehavior.objects.filter(user_id=user_id)
                           .order_by('-timestamp').values_list('product_id', flat=True)[:30])

        all_products = _get_all_products()
        product_map = {p['id']: p for p in all_products}
        user_profile = _build_user_profile(viewed_pids + purchased_pids + recent_pids, product_map)

        all_results = rag_service.search(query, top_k=limit * 3, allow_lazy_load=False)

        if not user_profile:
            return all_results[:limit]

        boosted = []
        for meta, score in all_results:
            boost = 1.0 + (_personalization_boost(meta, user_profile) * 0.15)
            pid = meta['id']
            if pid in purchased_pids:
                boost *= 0.3
            boosted.append((meta, score * boost))

        boosted.sort(key=lambda x: -x[1])
        return boosted[:limit]


class ChatHistoryView(APIView):
    """GET /api/ai/chatbot/history/<session_id>/ — Load chat history for a session."""
    def get(self, request, session_id):
        try:
            session = ChatSession.objects.get(session_id=session_id)
        except ChatSession.DoesNotExist:
            return Response({'messages': []})

        messages = session.messages.order_by('created_at').values('role', 'content', 'created_at')
        return Response({
            'session_id': session_id,
            'messages': [
                {'role': m['role'], 'content': m['content']}
                for m in messages
            ],
        })


class UserChatSessionView(APIView):
    """GET /api/ai/chatbot/session/user/<user_id>/ — Get the latest chat session for a user."""
    def get(self, request, user_id):
        session = ChatSession.objects.filter(user_id=user_id).order_by('-created_at').first()
        if session:
            return Response({'session_id': session.session_id})
        return Response({'session_id': None})



class TrainModelView(APIView):
    """POST /api/ai/train/ — Train LSTM model + Build Neo4j graph + Build FAISS index."""
    def post(self, request):
        results = {}

        # 1. Train LSTM
        try:
            from .ai.train_ai import lstm_service
            behaviors = list(UserBehavior.objects.all().values('user_id', 'product_id', 'action', 'timestamp'))
            if behaviors:
                lstm_result = lstm_service.train(behaviors, epochs=50, seq_len=10, batch_size=32, patience=7)
                results['lstm'] = lstm_result
            else:
                results['lstm'] = {'skipped': True, 'reason': 'No behavior data'}
        except Exception as e:
            results['lstm'] = {'error': str(e)}
            logger.error(f"LSTM training error: {e}")

        # 2. Build Neo4j graph
        try:
            from .ai.graph_service import neo4j_service
            products = _get_all_products()
            categories_data = _get(f"{settings.PRODUCT_SERVICE_URL}/api/categories/")
            categories = []
            if categories_data:
                cats = categories_data.get('categories', categories_data) if isinstance(categories_data, dict) else categories_data
                categories = cats if isinstance(cats, list) else []
            behaviors = list(UserBehavior.objects.all().values('user_id', 'product_id', 'action'))
            graph_result = neo4j_service.build_graph(products, categories, behaviors)
            results['graph'] = graph_result
        except Exception as e:
            results['graph'] = {'error': str(e)}
            logger.error(f"Neo4j graph error: {e}")

        # 3. Build FAISS index
        try:
            from .ai.rag_service import rag_service
            products = _get_all_products()
            if products:
                faiss_result = rag_service.build_index(products)
                results['faiss'] = faiss_result
            else:
                results['faiss'] = {'skipped': True, 'reason': 'No products'}
        except Exception as e:
            results['faiss'] = {'error': str(e)}
            logger.error(f"FAISS build error: {e}")

        return Response({'train_results': results})


class SeedBehaviorView(APIView):
    """POST /api/ai/seed-behavior/ — Generate synthetic user behavior data for training."""
    def post(self, request):
        import random
        products = _get_all_products()
        if not products:
            return Response({'error': 'No products found'}, status=400)

        product_ids = [p['id'] for p in products]
        num_users = int(request.data.get('num_users', 10))
        actions_per_user = int(request.data.get('actions_per_user', 20))
        actions = ['view', 'view', 'view', 'click', 'click', 'add_to_cart', 'purchase']

        created = 0
        for user_id in range(1, num_users + 1):
            # Each user has preferred categories (realistic behavior)
            preferred = random.sample(product_ids, min(5, len(product_ids)))
            for _ in range(actions_per_user):
                pid = random.choice(preferred) if random.random() < 0.7 else random.choice(product_ids)
                action = random.choice(actions)
                UserBehavior.objects.create(user_id=user_id, product_id=pid, action=action)
                created += 1
                # Also create legacy events
                if action == 'view':
                    ViewEvent.objects.create(customer_id=user_id, product_id=pid)
                elif action == 'purchase':
                    PurchaseEvent.objects.create(customer_id=user_id, product_id=pid,
                                                 order_id=random.randint(1000, 9999))

        return Response({'success': True, 'behaviors_created': created, 'users': num_users})


class AIStatusView(APIView):
    """GET /api/ai/status/ — Check AI system status."""
    def get(self, request):
        result = {'behavior_count': UserBehavior.objects.count()}
        try:
            from .ai.train_ai import lstm_service, METADATA_PATH
            import json
            if METADATA_PATH.exists():
                with open(METADATA_PATH) as f:
                    result['lstm'] = json.load(f)
                result['lstm']['status'] = 'trained'
            else:
                result['lstm'] = {'status': 'not_trained'}
        except Exception as e:
            result['lstm'] = {'status': 'error', 'detail': str(e)}
        try:
            from .ai.graph_service import neo4j_service
            result['graph'] = neo4j_service.get_graph_stats()
        except Exception as e:
            result['graph'] = {'status': 'error', 'detail': str(e)}
        try:
            from .ai.rag_service import FAISS_INDEX_PATH, PRODUCT_META_PATH
            result['faiss'] = {'index_exists': FAISS_INDEX_PATH.exists(),
                               'metadata_exists': PRODUCT_META_PATH.exists()}
        except Exception as e:
            result['faiss'] = {'status': 'error', 'detail': str(e)}
        return Response(result)
