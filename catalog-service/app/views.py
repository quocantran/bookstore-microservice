import requests
from django.conf import settings
from rest_framework import status
from rest_framework.views import APIView
from rest_framework.response import Response
from drf_yasg.utils import swagger_auto_schema
from drf_yasg import openapi

from .models import Category, Publisher
from .serializers import (
    CategorySerializer, CategoryCreateSerializer,
    PublisherSerializer, PublisherCreateSerializer
)


class CategoryListCreate(APIView):
    """API view for listing and creating categories."""
    
    @swagger_auto_schema(
        operation_description="Get all categories",
        responses={200: CategorySerializer(many=True)}
    )
    def get(self, request):
        # Only get root categories (no parent)
        categories = Category.objects.filter(parent__isnull=True, is_active=True)
        serializer = CategorySerializer(categories, many=True)
        return Response({'success': True, 'categories': serializer.data})
    
    @swagger_auto_schema(
        operation_description="Create a new category",
        request_body=CategoryCreateSerializer,
        responses={201: CategorySerializer}
    )
    def post(self, request):
        serializer = CategoryCreateSerializer(data=request.data)
        if serializer.is_valid():
            category = serializer.save()
            return Response({
                'success': True,
                'category': CategorySerializer(category).data
            }, status=status.HTTP_201_CREATED)
        return Response({'success': False, 'errors': serializer.errors}, status=status.HTTP_400_BAD_REQUEST)


class CategoryDetail(APIView):
    """API view for category detail operations."""
    
    def get_object(self, pk):
        try:
            return Category.objects.get(pk=pk)
        except Category.DoesNotExist:
            return None
    
    @swagger_auto_schema(
        operation_description="Get category by ID",
        responses={200: CategorySerializer}
    )
    def get(self, request, pk):
        category = self.get_object(pk)
        if not category:
            return Response({'success': False, 'message': 'Category not found'}, status=status.HTTP_404_NOT_FOUND)
        return Response({'success': True, 'category': CategorySerializer(category).data})
    
    @swagger_auto_schema(
        operation_description="Update category",
        request_body=CategoryCreateSerializer,
        responses={200: CategorySerializer}
    )
    def put(self, request, pk):
        category = self.get_object(pk)
        if not category:
            return Response({'success': False, 'message': 'Category not found'}, status=status.HTTP_404_NOT_FOUND)
        serializer = CategoryCreateSerializer(category, data=request.data, partial=True)
        if serializer.is_valid():
            category = serializer.save()
            return Response({'success': True, 'category': CategorySerializer(category).data})
        return Response({'success': False, 'errors': serializer.errors}, status=status.HTTP_400_BAD_REQUEST)
    
    @swagger_auto_schema(operation_description="Delete category")
    def delete(self, request, pk):
        category = self.get_object(pk)
        if not category:
            return Response({'success': False, 'message': 'Category not found'}, status=status.HTTP_404_NOT_FOUND)
        category.delete()
        return Response({'success': True, 'message': 'Category deleted'}, status=status.HTTP_204_NO_CONTENT)


class CategoryBooks(APIView):
    """API view to get books in a category."""
    
    @swagger_auto_schema(
        operation_description="Get all books in a category",
        responses={200: 'List of books'}
    )
    def get(self, request, pk):
        category = Category.objects.filter(pk=pk).first()
        if not category:
            return Response({'success': False, 'message': 'Category not found'}, status=status.HTTP_404_NOT_FOUND)
        
        try:
            response = requests.get(
                f"{settings.BOOK_SERVICE_URL}/api/books/",
                params={'category': category.name},
                timeout=5
            )
            books = response.json()
            
            # Get ratings for each book
            book_list = books if isinstance(books, list) else books.get('results', [])
            for book in book_list:
                try:
                    rating_response = requests.get(
                        f"{settings.COMMENT_RATE_SERVICE_URL}/api/books/{book['id']}/rating-summary/",
                        timeout=3
                    )
                    if rating_response.status_code == 200:
                        book['average_rating'] = rating_response.json().get('average_rating', 0)
                except:
                    book['average_rating'] = 0
            
            return Response({
                'success': True,
                'category': CategorySerializer(category).data,
                'books': book_list
            })
        except Exception as e:
            return Response({'success': False, 'message': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class PublisherListCreate(APIView):
    """API view for listing and creating publishers."""
    
    @swagger_auto_schema(
        operation_description="Get all publishers",
        responses={200: PublisherSerializer(many=True)}
    )
    def get(self, request):
        publishers = Publisher.objects.all()
        serializer = PublisherSerializer(publishers, many=True)
        return Response({'success': True, 'publishers': serializer.data})
    
    @swagger_auto_schema(
        operation_description="Create a new publisher",
        request_body=PublisherCreateSerializer,
        responses={201: PublisherSerializer}
    )
    def post(self, request):
        serializer = PublisherCreateSerializer(data=request.data)
        if serializer.is_valid():
            publisher = serializer.save()
            return Response({
                'success': True,
                'publisher': PublisherSerializer(publisher).data
            }, status=status.HTTP_201_CREATED)
        return Response({'success': False, 'errors': serializer.errors}, status=status.HTTP_400_BAD_REQUEST)


class PublisherDetail(APIView):
    """API view for publisher detail operations."""
    
    def get_object(self, pk):
        try:
            return Publisher.objects.get(pk=pk)
        except Publisher.DoesNotExist:
            return None
    
    @swagger_auto_schema(operation_description="Get publisher by ID")
    def get(self, request, pk):
        publisher = self.get_object(pk)
        if not publisher:
            return Response({'success': False, 'message': 'Publisher not found'}, status=status.HTTP_404_NOT_FOUND)
        return Response({'success': True, 'publisher': PublisherSerializer(publisher).data})
    
    @swagger_auto_schema(operation_description="Update publisher")
    def put(self, request, pk):
        publisher = self.get_object(pk)
        if not publisher:
            return Response({'success': False, 'message': 'Publisher not found'}, status=status.HTTP_404_NOT_FOUND)
        serializer = PublisherCreateSerializer(publisher, data=request.data, partial=True)
        if serializer.is_valid():
            publisher = serializer.save()
            return Response({'success': True, 'publisher': PublisherSerializer(publisher).data})
        return Response({'success': False, 'errors': serializer.errors}, status=status.HTTP_400_BAD_REQUEST)
    
    @swagger_auto_schema(operation_description="Delete publisher")
    def delete(self, request, pk):
        publisher = self.get_object(pk)
        if not publisher:
            return Response({'success': False, 'message': 'Publisher not found'}, status=status.HTTP_404_NOT_FOUND)
        publisher.delete()
        return Response({'success': True, 'message': 'Publisher deleted'}, status=status.HTTP_204_NO_CONTENT)


class AllBooks(APIView):
    """API view to get all books with category and rating info."""
    
    @swagger_auto_schema(
        operation_description="Get all books with filters",
        manual_parameters=[
            openapi.Parameter('category', openapi.IN_QUERY, description="Filter by category", type=openapi.TYPE_STRING),
            openapi.Parameter('search', openapi.IN_QUERY, description="Search term", type=openapi.TYPE_STRING),
        ],
        responses={200: 'List of books'}
    )
    def get(self, request):
        try:
            params = {}
            if request.query_params.get('category'):
                params['category'] = request.query_params.get('category')
            if request.query_params.get('search'):
                params['search'] = request.query_params.get('search')
            
            response = requests.get(f"{settings.BOOK_SERVICE_URL}/api/books/", params=params, timeout=5)
            books = response.json()
            
            book_list = books if isinstance(books, list) else books.get('results', [])
            
            # Enrich with ratings
            for book in book_list:
                try:
                    rating_response = requests.get(
                        f"{settings.COMMENT_RATE_SERVICE_URL}/api/books/{book['id']}/rating-summary/",
                        timeout=3
                    )
                    if rating_response.status_code == 200:
                        book['average_rating'] = rating_response.json().get('average_rating', 0)
                except:
                    book['average_rating'] = 0
            
            # Get all categories
            categories = Category.objects.filter(is_active=True, parent__isnull=True)
            
            return Response({
                'success': True,
                'books': book_list,
                'categories': CategorySerializer(categories, many=True).data
            })
        except Exception as e:
            return Response({'success': False, 'message': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
