from rest_framework import status
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.generics import get_object_or_404
from django.db import transaction
from drf_yasg.utils import swagger_auto_schema
from drf_yasg import openapi

from .models import Book
from .serializers import (
    BookSerializer,
    BookCreateSerializer,
    BookStockSerializer,
    BookDecreaseStockSerializer,
)


def is_staff_user(request):
    """Check if request is from a staff user via headers."""
    is_staff = request.headers.get('X-User-Is-Staff', 'false').lower()
    return is_staff in ('true', '1', 'yes')


class BookListCreate(APIView):
    """
    GET: List all books with optional filtering.
    POST: Create a new book (staff only).
    """

    @swagger_auto_schema(
        operation_description="List all books with optional filtering",
        manual_parameters=[
            openapi.Parameter(
                'category', openapi.IN_QUERY,
                description="Filter by category",
                type=openapi.TYPE_STRING
            ),
            openapi.Parameter(
                'author', openapi.IN_QUERY,
                description="Filter by author",
                type=openapi.TYPE_STRING
            ),
            openapi.Parameter(
                'search', openapi.IN_QUERY,
                description="Search in title and description",
                type=openapi.TYPE_STRING
            ),
        ],
        responses={200: BookSerializer(many=True)}
    )
    def get(self, request):
        """List all books with optional filtering."""
        queryset = Book.objects.all()

        # Filter by category
        category = request.query_params.get('category')
        if category:
            queryset = queryset.filter(category__icontains=category)

        # Filter by author
        author = request.query_params.get('author')
        if author:
            queryset = queryset.filter(author__icontains=author)

        # Search in title and description
        search = request.query_params.get('search')
        if search:
            from django.db.models import Q
            queryset = queryset.filter(
                Q(title__icontains=search) | Q(description__icontains=search)
            )

        serializer = BookSerializer(queryset, many=True)
        return Response(serializer.data)

    @swagger_auto_schema(
        operation_description="Create a new book (staff only)",
        request_body=BookCreateSerializer,
        responses={
            201: BookSerializer,
            403: "Permission denied - staff only",
        }
    )
    def post(self, request):
        """Create a new book (staff only)."""
        if not is_staff_user(request):
            return Response(
                {"detail": "Permission denied. Staff access required."},
                status=status.HTTP_403_FORBIDDEN
            )

        serializer = BookCreateSerializer(data=request.data)
        if serializer.is_valid():
            book = serializer.save()
            return Response(
                BookSerializer(book).data,
                status=status.HTTP_201_CREATED
            )
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class BookDetail(APIView):
    """
    GET: Retrieve a single book.
    PUT: Update a book (staff only).
    DELETE: Delete a book (staff only).
    """

    @swagger_auto_schema(
        operation_description="Retrieve a single book by ID",
        responses={
            200: BookSerializer,
            404: "Book not found",
        }
    )
    def get(self, request, pk):
        """Retrieve a single book."""
        book = get_object_or_404(Book, pk=pk)
        serializer = BookSerializer(book)
        return Response(serializer.data)

    @swagger_auto_schema(
        operation_description="Update a book (staff only)",
        request_body=BookSerializer,
        responses={
            200: BookSerializer,
            403: "Permission denied - staff only",
            404: "Book not found",
        }
    )
    def put(self, request, pk):
        """Update a book (staff only)."""
        if not is_staff_user(request):
            return Response(
                {"detail": "Permission denied. Staff access required."},
                status=status.HTTP_403_FORBIDDEN
            )

        book = get_object_or_404(Book, pk=pk)
        serializer = BookSerializer(book, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    @swagger_auto_schema(
        operation_description="Delete a book (staff only)",
        responses={
            204: "Book deleted successfully",
            403: "Permission denied - staff only",
            404: "Book not found",
        }
    )
    def delete(self, request, pk):
        """Delete a book (staff only)."""
        if not is_staff_user(request):
            return Response(
                {"detail": "Permission denied. Staff access required."},
                status=status.HTTP_403_FORBIDDEN
            )

        book = get_object_or_404(Book, pk=pk)
        book.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class BookStock(APIView):
    """
    GET: Get current stock of a book.
    PUT: Update stock of a book (staff only).
    """

    @swagger_auto_schema(
        operation_description="Get current stock of a book",
        responses={
            200: openapi.Response(
                description="Current stock",
                schema=openapi.Schema(
                    type=openapi.TYPE_OBJECT,
                    properties={
                        'id': openapi.Schema(type=openapi.TYPE_INTEGER),
                        'title': openapi.Schema(type=openapi.TYPE_STRING),
                        'stock': openapi.Schema(type=openapi.TYPE_INTEGER),
                    }
                )
            ),
            404: "Book not found",
        }
    )
    def get(self, request, pk):
        """Get current stock of a book."""
        book = get_object_or_404(Book, pk=pk)
        return Response({
            'id': book.id,
            'title': book.title,
            'stock': book.stock,
        })

    @swagger_auto_schema(
        operation_description="Update stock of a book (staff only)",
        request_body=BookStockSerializer,
        responses={
            200: openapi.Response(
                description="Updated stock",
                schema=openapi.Schema(
                    type=openapi.TYPE_OBJECT,
                    properties={
                        'id': openapi.Schema(type=openapi.TYPE_INTEGER),
                        'title': openapi.Schema(type=openapi.TYPE_STRING),
                        'stock': openapi.Schema(type=openapi.TYPE_INTEGER),
                    }
                )
            ),
            403: "Permission denied - staff only",
            404: "Book not found",
        }
    )
    def put(self, request, pk):
        """Update stock of a book (staff only)."""
        if not is_staff_user(request):
            return Response(
                {"detail": "Permission denied. Staff access required."},
                status=status.HTTP_403_FORBIDDEN
            )

        book = get_object_or_404(Book, pk=pk)
        serializer = BookStockSerializer(data=request.data)
        if serializer.is_valid():
            book.stock = serializer.validated_data['stock']
            book.save()
            return Response({
                'id': book.id,
                'title': book.title,
                'stock': book.stock,
            })
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class BookValidate(APIView):
    """
    GET: Validate if a book exists and has sufficient stock.
    """

    @swagger_auto_schema(
        operation_description="Validate if a book exists and has stock",
        manual_parameters=[
            openapi.Parameter(
                'quantity', openapi.IN_QUERY,
                description="Required quantity to validate",
                type=openapi.TYPE_INTEGER,
                default=1
            ),
        ],
        responses={
            200: openapi.Response(
                description="Validation result",
                schema=openapi.Schema(
                    type=openapi.TYPE_OBJECT,
                    properties={
                        'valid': openapi.Schema(type=openapi.TYPE_BOOLEAN),
                        'book_id': openapi.Schema(type=openapi.TYPE_INTEGER),
                        'title': openapi.Schema(type=openapi.TYPE_STRING),
                        'price': openapi.Schema(type=openapi.TYPE_STRING),
                        'available_stock': openapi.Schema(type=openapi.TYPE_INTEGER),
                        'requested_quantity': openapi.Schema(type=openapi.TYPE_INTEGER),
                    }
                )
            ),
            404: "Book not found",
        }
    )
    def get(self, request, pk):
        """Validate if a book exists and has sufficient stock."""
        book = get_object_or_404(Book, pk=pk)
        
        try:
            quantity = int(request.query_params.get('quantity', 1))
        except (TypeError, ValueError):
            quantity = 1

        has_sufficient_stock = book.stock >= quantity

        return Response({
            'valid': has_sufficient_stock,
            'book_id': book.id,
            'title': book.title,
            'price': str(book.price),
            'available_stock': book.stock,
            'requested_quantity': quantity,
        })


class BookDecreaseStock(APIView):
    """
    POST: Decrease stock of a book (for checkout process).
    """

    @swagger_auto_schema(
        operation_description="Decrease stock of a book for checkout",
        request_body=BookDecreaseStockSerializer,
        responses={
            200: openapi.Response(
                description="Stock decreased successfully",
                schema=openapi.Schema(
                    type=openapi.TYPE_OBJECT,
                    properties={
                        'success': openapi.Schema(type=openapi.TYPE_BOOLEAN),
                        'book_id': openapi.Schema(type=openapi.TYPE_INTEGER),
                        'title': openapi.Schema(type=openapi.TYPE_STRING),
                        'previous_stock': openapi.Schema(type=openapi.TYPE_INTEGER),
                        'new_stock': openapi.Schema(type=openapi.TYPE_INTEGER),
                        'decreased_by': openapi.Schema(type=openapi.TYPE_INTEGER),
                    }
                )
            ),
            400: "Insufficient stock or invalid quantity",
            404: "Book not found",
        }
    )
    @transaction.atomic
    def post(self, request, pk):
        """Decrease stock of a book for checkout."""
        book = get_object_or_404(Book, pk=pk)
        
        serializer = BookDecreaseStockSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        quantity = serializer.validated_data['quantity']

        # Lock the row for update to prevent race conditions
        book = Book.objects.select_for_update().get(pk=pk)

        if book.stock < quantity:
            return Response(
                {
                    'success': False,
                    'error': 'Insufficient stock',
                    'available_stock': book.stock,
                    'requested_quantity': quantity,
                },
                status=status.HTTP_400_BAD_REQUEST
            )

        previous_stock = book.stock
        book.stock -= quantity
        book.save()

        return Response({
            'success': True,
            'book_id': book.id,
            'title': book.title,
            'previous_stock': previous_stock,
            'new_stock': book.stock,
            'decreased_by': quantity,
        })


class BookIncreaseStock(APIView):
    """
    POST: Increase stock of a book (for order cancellation / stock restoration).
    """

    @swagger_auto_schema(
        operation_description="Increase stock of a book (restore stock on order cancel)",
        request_body=BookDecreaseStockSerializer,
        responses={
            200: openapi.Response(
                description="Stock increased successfully",
                schema=openapi.Schema(
                    type=openapi.TYPE_OBJECT,
                    properties={
                        'success': openapi.Schema(type=openapi.TYPE_BOOLEAN),
                        'book_id': openapi.Schema(type=openapi.TYPE_INTEGER),
                        'title': openapi.Schema(type=openapi.TYPE_STRING),
                        'previous_stock': openapi.Schema(type=openapi.TYPE_INTEGER),
                        'new_stock': openapi.Schema(type=openapi.TYPE_INTEGER),
                        'increased_by': openapi.Schema(type=openapi.TYPE_INTEGER),
                    }
                )
            ),
            400: "Invalid quantity",
            404: "Book not found",
        }
    )
    @transaction.atomic
    def post(self, request, pk):
        """Increase stock of a book for order cancellation."""
        book = get_object_or_404(Book, pk=pk)

        serializer = BookDecreaseStockSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        quantity = serializer.validated_data['quantity']

        book = Book.objects.select_for_update().get(pk=pk)
        previous_stock = book.stock
        book.stock += quantity
        book.save()

        return Response({
            'success': True,
            'book_id': book.id,
            'title': book.title,
            'previous_stock': previous_stock,
            'new_stock': book.stock,
            'increased_by': quantity,
        })
