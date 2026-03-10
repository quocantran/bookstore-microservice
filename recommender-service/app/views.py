"""
Recommender Service Views
Gợi ý sách dựa trên:
- Collaborative filtering (purchase history)
- Rating-based (top rated)
- Content-based (same category/author)
- Trending (recent purchases/views)

Giao tiếp với book-service, order-service, comment-rate-service qua HTTP.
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
import requests
import logging

from .models import PurchaseEvent, ViewEvent
from .serializers import RecordPurchaseSerializer, RecordViewSerializer

logger = logging.getLogger(__name__)

TIMEOUT = 10


def _get(url, params=None):
    """Helper to GET from other services."""
    try:
        resp = requests.get(url, params=params, timeout=TIMEOUT)
        if resp.status_code == 200:
            return resp.json()
    except requests.RequestException as e:
        logger.warning(f"GET {url} failed: {e}")
    return None


def _fetch_books_by_ids(book_ids):
    """Fetch book details from book-service for a list of IDs."""
    if not book_ids:
        return []
    books = []
    for bid in book_ids:
        data = _get(f"{settings.BOOK_SERVICE_URL}/api/books/{bid}/")
        if data:
            books.append(data)
    return books


class SimilarBooksView(APIView):
    """
    GET /api/recommendations/book/{book_id}/similar/?limit=4
    Sách tương tự: cùng category hoặc cùng tác giả + collaborative filtering.
    """

    @swagger_auto_schema(
        operation_description="Get similar books based on category, author, and purchase patterns",
        manual_parameters=[
            openapi.Parameter('limit', openapi.IN_QUERY, type=openapi.TYPE_INTEGER, default=4),
        ],
        responses={200: 'List of similar books'}
    )
    def get(self, request, book_id):
        limit = int(request.query_params.get('limit', 4))

        # 1. Fetch the target book
        book = _get(f"{settings.BOOK_SERVICE_URL}/api/books/{book_id}/")
        if not book:
            return Response({'similar_books': []})

        # 2. Collaborative filtering: "customers who bought this also bought…"
        collab_ids = self._collaborative_filter(book_id, limit * 2)

        # 3. Content-based: same category or same author
        content_ids = self._content_based(book, book_id, limit * 2)

        # Merge, prioritize collaborative results
        seen = set()
        merged_ids = []
        for bid in collab_ids + content_ids:
            if bid not in seen and bid != book_id:
                seen.add(bid)
                merged_ids.append(bid)
            if len(merged_ids) >= limit:
                break

        # 4. Fallback: if not enough, grab top-rated
        if len(merged_ids) < limit:
            top = self._top_rated_ids(limit - len(merged_ids), exclude=seen | {book_id})
            merged_ids.extend(top)

        books = _fetch_books_by_ids(merged_ids[:limit])
        return Response({'similar_books': books})

    def _collaborative_filter(self, book_id, limit):
        """Find books co-purchased with book_id."""
        # Orders containing this book
        events = PurchaseEvent.objects.filter(book_id=book_id)
        order_ids = list(events.values_list('order_id', flat=True).distinct())
        if not order_ids:
            return []

        # Other books in those orders
        co_purchased = (
            PurchaseEvent.objects
            .filter(order_id__in=order_ids)
            .exclude(book_id=book_id)
            .values('book_id')
            .annotate(freq=Count('id'))
            .order_by('-freq')[:limit]
        )
        return [item['book_id'] for item in co_purchased]

    def _content_based(self, book, book_id, limit):
        """Find books with same category or author."""
        all_books = _get(f"{settings.BOOK_SERVICE_URL}/api/books/")
        if not all_books:
            return []
        if isinstance(all_books, dict) and 'results' in all_books:
            all_books = all_books['results']

        scored = []
        for b in all_books:
            if b.get('id') == book_id:
                continue
            score = 0
            if b.get('category') and b['category'] == book.get('category'):
                score += 2
            if b.get('author') and b['author'] == book.get('author'):
                score += 1
            if score > 0:
                scored.append((score, b['id']))

        scored.sort(key=lambda x: -x[0])
        return [bid for _, bid in scored[:limit]]

    def _top_rated_ids(self, limit, exclude=None):
        """Fallback: top-rated book IDs from comment-rate service."""
        exclude = exclude or set()
        all_books = _get(f"{settings.BOOK_SERVICE_URL}/api/books/")
        if not all_books:
            return []
        if isinstance(all_books, dict) and 'results' in all_books:
            all_books = all_books['results']

        rated = []
        for b in all_books:
            bid = b.get('id')
            if bid in exclude:
                continue
            summary = _get(f"{settings.COMMENT_RATE_SERVICE_URL}/api/books/{bid}/rating-summary/")
            avg = summary.get('average_rating', 0) if summary else 0
            count = summary.get('total_ratings', 0) if summary else 0
            rated.append((avg, count, bid))

        rated.sort(key=lambda x: (-x[0], -x[1]))
        return [bid for _, _, bid in rated[:limit]]


class PopularBooksView(APIView):
    """
    GET /api/recommendations/popular/?limit=6
    Sách phổ biến: recently purchased + viewed.
    """

    @swagger_auto_schema(
        operation_description="Get popular/trending books",
        manual_parameters=[
            openapi.Parameter('limit', openapi.IN_QUERY, type=openapi.TYPE_INTEGER, default=6),
            openapi.Parameter('days', openapi.IN_QUERY, type=openapi.TYPE_INTEGER, default=30),
        ],
        responses={200: 'List of popular books'}
    )
    def get(self, request):
        limit = int(request.query_params.get('limit', 6))
        days = int(request.query_params.get('days', 30))
        cutoff = timezone.now() - timedelta(days=days)

        # Count purchases in recent period
        purchase_counts = (
            PurchaseEvent.objects
            .filter(created_at__gte=cutoff)
            .values('book_id')
            .annotate(freq=Count('id'))
            .order_by('-freq')[:limit * 2]
        )

        # Count views in recent period
        view_counts = (
            ViewEvent.objects
            .filter(created_at__gte=cutoff)
            .values('book_id')
            .annotate(freq=Count('id'))
            .order_by('-freq')[:limit * 2]
        )

        # Weighted score: purchase * 3 + view * 1
        scores = Counter()
        for item in purchase_counts:
            scores[item['book_id']] += item['freq'] * 3
        for item in view_counts:
            scores[item['book_id']] += item['freq']

        top_ids = [bid for bid, _ in scores.most_common(limit)]

        # Fallback: if no events, return all books sorted by id desc (newest)
        if not top_ids:
            all_books = _get(f"{settings.BOOK_SERVICE_URL}/api/books/")
            if all_books:
                if isinstance(all_books, dict) and 'results' in all_books:
                    all_books = all_books['results']
                return Response({'popular_books': all_books[:limit]})
            return Response({'popular_books': []})

        books = _fetch_books_by_ids(top_ids)
        return Response({'popular_books': books})


class CustomerRecommendationsView(APIView):
    """
    GET /api/recommendations/customer/{customer_id}/?limit=6
    Gợi ý cá nhân hóa dựa trên:
    1. Lịch sử mua hàng → collaborative filtering
    2. Rating cao → cùng category
    """

    @swagger_auto_schema(
        operation_description="Get personalized recommendations for a customer",
        manual_parameters=[
            openapi.Parameter('limit', openapi.IN_QUERY, type=openapi.TYPE_INTEGER, default=6),
        ],
        responses={200: 'List of recommended books'}
    )
    def get(self, request, customer_id):
        limit = int(request.query_params.get('limit', 6))

        # 1. Books this customer already purchased
        purchased = PurchaseEvent.objects.filter(customer_id=customer_id)
        purchased_book_ids = set(purchased.values_list('book_id', flat=True).distinct())

        # 2. Collaborative: find orders containing those books → other books
        if purchased_book_ids:
            order_ids = list(purchased.values_list('order_id', flat=True).distinct())
            co_purchased = (
                PurchaseEvent.objects
                .filter(order_id__in=order_ids)
                .exclude(book_id__in=purchased_book_ids)
                .values('book_id')
                .annotate(freq=Count('id'))
                .order_by('-freq')[:limit * 2]
            )
            collab_ids = [item['book_id'] for item in co_purchased]
        else:
            collab_ids = []

        # 3. Content-based: find categories of purchased books, recommend same category
        content_ids = []
        if purchased_book_ids:
            categories = set()
            for bid in list(purchased_book_ids)[:10]:
                b = _get(f"{settings.BOOK_SERVICE_URL}/api/books/{bid}/")
                if b and b.get('category'):
                    categories.add(b['category'])

            if categories:
                all_books = _get(f"{settings.BOOK_SERVICE_URL}/api/books/")
                if all_books:
                    if isinstance(all_books, dict) and 'results' in all_books:
                        all_books = all_books['results']
                    for b in all_books:
                        if b.get('id') not in purchased_book_ids and b.get('category') in categories:
                            content_ids.append(b['id'])

        # Merge
        seen = set()
        merged = []
        for bid in collab_ids + content_ids:
            if bid not in seen and bid not in purchased_book_ids:
                seen.add(bid)
                merged.append(bid)
            if len(merged) >= limit:
                break

        # Fallback: popular books
        if len(merged) < limit:
            all_books = _get(f"{settings.BOOK_SERVICE_URL}/api/books/")
            if all_books:
                if isinstance(all_books, dict) and 'results' in all_books:
                    all_books = all_books['results']
                for b in all_books:
                    bid = b.get('id')
                    if bid not in seen and bid not in purchased_book_ids:
                        seen.add(bid)
                        merged.append(bid)
                    if len(merged) >= limit:
                        break

        books = _fetch_books_by_ids(merged[:limit])
        return Response({'recommendations': books})


class RecordPurchaseView(APIView):
    """
    POST /api/recommendations/record-purchase/
    Ghi nhận mua hàng để phục vụ collaborative filtering.
    """

    @swagger_auto_schema(
        operation_description="Record a purchase event",
        request_body=RecordPurchaseSerializer,
        responses={201: 'Event recorded'}
    )
    def post(self, request):
        serializer = RecordPurchaseSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        PurchaseEvent.objects.create(**serializer.validated_data)
        return Response({'success': True}, status=status.HTTP_201_CREATED)


class RecordView(APIView):
    """
    POST /api/recommendations/record-view/
    Ghi nhận lượt xem sách.
    """

    @swagger_auto_schema(
        operation_description="Record a book view event",
        request_body=RecordViewSerializer,
        responses={201: 'Event recorded'}
    )
    def post(self, request):
        serializer = RecordViewSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        ViewEvent.objects.create(**serializer.validated_data)
        return Response({'success': True}, status=status.HTTP_201_CREATED)
