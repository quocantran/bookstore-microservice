from rest_framework import status
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.generics import get_object_or_404
from django.db import transaction
from django.db.models import Q

from .models import Category, Product, Book, Electronics, Fashion
from .serializers import (
    CategorySerializer, CategoryCreateSerializer,
    ProductSerializer, ProductCreateSerializer,
    ProductStockSerializer, ProductDecreaseStockSerializer,
    BookDetailSerializer, ElectronicsDetailSerializer, FashionDetailSerializer,
)


# ─── Category APIs ───────────────────────────────────────────

class CategoryListCreate(APIView):
    """
    GET: List all categories (optionally filter by domain).
    POST: Create a new category.
    """

    def get(self, request):
        queryset = Category.objects.filter(is_active=True)
        domain = request.query_params.get('domain')
        if domain:
            queryset = queryset.filter(domain=domain.upper())
        # Only root categories
        root_only = request.query_params.get('root_only', 'false').lower() == 'true'
        if root_only:
            queryset = queryset.filter(parent__isnull=True)
        serializer = CategorySerializer(queryset, many=True)
        return Response({'success': True, 'categories': serializer.data})

    def post(self, request):
        serializer = CategoryCreateSerializer(data=request.data)
        if serializer.is_valid():
            category = serializer.save()
            return Response(
                {'success': True, 'category': CategorySerializer(category).data},
                status=status.HTTP_201_CREATED
            )
        return Response({'success': False, 'errors': serializer.errors}, status=status.HTTP_400_BAD_REQUEST)


class CategoryDetail(APIView):
    """GET / PUT / DELETE a single category."""

    def get(self, request, pk):
        category = get_object_or_404(Category, pk=pk)
        return Response({'success': True, 'category': CategorySerializer(category).data})

    def put(self, request, pk):
        category = get_object_or_404(Category, pk=pk)
        serializer = CategoryCreateSerializer(category, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response({'success': True, 'category': CategorySerializer(category).data})
        return Response({'success': False, 'errors': serializer.errors}, status=status.HTTP_400_BAD_REQUEST)

    def delete(self, request, pk):
        category = get_object_or_404(Category, pk=pk)
        category.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


# ─── Product APIs ────────────────────────────────────────────

class ProductListCreate(APIView):
    """
    GET: List products with filtering (category, domain, search).
    POST: Create a new product with domain-specific details.
    """

    def get(self, request):
        queryset = Product.objects.select_related(
            'category', 'book_detail', 'electronics_detail', 'fashion_detail'
        ).filter(is_active=True)

        # Filter by category
        category = request.query_params.get('category')
        if category:
            queryset = queryset.filter(
                Q(category__name__icontains=category) | Q(category__id=category if category.isdigit() else 0)
            )

        # Filter by domain
        domain = request.query_params.get('domain')
        if domain:
            queryset = queryset.filter(category__domain=domain.upper())

        # Search in name and description
        search = request.query_params.get('search')
        if search:
            queryset = queryset.filter(
                Q(name__icontains=search) | Q(description__icontains=search)
            )

        # Price range
        min_price = request.query_params.get('min_price')
        max_price = request.query_params.get('max_price')
        if min_price:
            queryset = queryset.filter(price__gte=float(min_price))
        if max_price:
            queryset = queryset.filter(price__lte=float(max_price))

        serializer = ProductSerializer(queryset, many=True)
        return Response(serializer.data)

    def post(self, request):
        serializer = ProductCreateSerializer(data=request.data)
        if serializer.is_valid():
            product = serializer.save()
            return Response(
                ProductSerializer(product).data,
                status=status.HTTP_201_CREATED
            )
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class ProductDetail(APIView):
    """GET / PUT / DELETE a single product."""

    def get(self, request, pk):
        product = get_object_or_404(
            Product.objects.select_related('category', 'book_detail', 'electronics_detail', 'fashion_detail'),
            pk=pk
        )
        serializer = ProductSerializer(product)
        return Response(serializer.data)

    def put(self, request, pk):
        product = get_object_or_404(Product, pk=pk)
        data = request.data

        # Update base product fields
        for field in ['name', 'description', 'price', 'stock', 'image_url', 'is_active']:
            if field in data:
                setattr(product, field, data[field])
        if 'category_id' in data:
            product.category_id = data['category_id']
        product.save()

        # Update domain-specific details
        domain = product.category.domain
        if domain == 'BOOK' and hasattr(product, 'book_detail'):
            for field in ['author', 'publisher', 'isbn', 'pages', 'language']:
                if field in data:
                    setattr(product.book_detail, field, data[field])
            product.book_detail.save()
        elif domain == 'ELECTRONICS' and hasattr(product, 'electronics_detail'):
            for field in ['brand', 'warranty', 'model_number', 'specs']:
                if field in data:
                    setattr(product.electronics_detail, field, data[field])
            product.electronics_detail.save()
        elif domain == 'FASHION' and hasattr(product, 'fashion_detail'):
            for field in ['size', 'color', 'material', 'gender']:
                if field in data:
                    setattr(product.fashion_detail, field, data[field])
            product.fashion_detail.save()

        return Response(ProductSerializer(product).data)

    def delete(self, request, pk):
        product = get_object_or_404(Product, pk=pk)
        product.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


# ─── Stock APIs ──────────────────────────────────────────────

class ProductStock(APIView):
    """GET / PUT stock for a product."""

    def get(self, request, pk):
        product = get_object_or_404(Product, pk=pk)
        return Response({
            'id': product.id,
            'name': product.name,
            'stock': product.stock,
        })

    def put(self, request, pk):
        product = get_object_or_404(Product, pk=pk)
        serializer = ProductStockSerializer(data=request.data)
        if serializer.is_valid():
            product.stock = serializer.validated_data['stock']
            product.save()
            return Response({
                'id': product.id,
                'name': product.name,
                'stock': product.stock,
            })
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class ProductValidate(APIView):
    """GET: Validate if a product exists and has sufficient stock."""

    def get(self, request, pk):
        product = get_object_or_404(Product, pk=pk)
        try:
            quantity = int(request.query_params.get('quantity', 1))
        except (TypeError, ValueError):
            quantity = 1
        return Response({
            'valid': product.stock >= quantity,
            'product_id': product.id,
            'name': product.name,
            'price': product.price,
            'available_stock': product.stock,
            'requested_quantity': quantity,
        })


class ProductDecreaseStock(APIView):
    """POST: Decrease stock of a product (for checkout)."""

    @transaction.atomic
    def post(self, request, pk):
        product = get_object_or_404(Product, pk=pk)
        serializer = ProductDecreaseStockSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        quantity = serializer.validated_data['quantity']
        product = Product.objects.select_for_update().get(pk=pk)

        if product.stock < quantity:
            return Response({
                'success': False,
                'error': 'Insufficient stock',
                'available_stock': product.stock,
                'requested_quantity': quantity,
            }, status=status.HTTP_400_BAD_REQUEST)

        previous_stock = product.stock
        product.stock -= quantity
        product.save()

        return Response({
            'success': True,
            'product_id': product.id,
            'name': product.name,
            'previous_stock': previous_stock,
            'new_stock': product.stock,
            'decreased_by': quantity,
        })


class ProductIncreaseStock(APIView):
    """POST: Increase stock of a product (for cancellation)."""

    @transaction.atomic
    def post(self, request, pk):
        product = get_object_or_404(Product, pk=pk)
        serializer = ProductDecreaseStockSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        quantity = serializer.validated_data['quantity']
        product = Product.objects.select_for_update().get(pk=pk)
        previous_stock = product.stock
        product.stock += quantity
        product.save()

        return Response({
            'success': True,
            'product_id': product.id,
            'name': product.name,
            'previous_stock': previous_stock,
            'new_stock': product.stock,
            'increased_by': quantity,
        })


# ─── Backward compatibility aliases ─────────────────────────
# These keep the old /api/products/ endpoints working for other services

class BookListCompat(APIView):
    """Backward-compatible: list products in BOOK domain."""

    def get(self, request):
        queryset = Product.objects.select_related(
            'category', 'book_detail'
        ).filter(is_active=True, category__domain='BOOK')

        search = request.query_params.get('search')
        if search:
            queryset = queryset.filter(
                Q(name__icontains=search) | Q(description__icontains=search)
            )
        category = request.query_params.get('category')
        if category:
            queryset = queryset.filter(category__name__icontains=category)

        serializer = ProductSerializer(queryset, many=True)
        # Map to old format for backward compat
        results = []
        for item in serializer.data:
            book = item.get('book_detail') or {}
            results.append({
                'id': item['id'],
                'title': item['name'],
                'author': book.get('author', ''),
                'description': item.get('description', ''),
                'price': item['price'],
                'stock': item['stock'],
                'category': item.get('category_name', ''),
                'isbn': book.get('isbn', ''),
                'created_at': item.get('created_at'),
                'updated_at': item.get('updated_at'),
            })
        return Response(results)
