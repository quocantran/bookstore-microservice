import requests
from django.conf import settings
from rest_framework import status
from rest_framework.views import APIView
from rest_framework.response import Response
from drf_yasg.utils import swagger_auto_schema
from drf_yasg import openapi

from .models import Staff
from .serializers import StaffSerializer, StaffCreateSerializer, LoginSerializer


class StaffListCreate(APIView):
    """API view for listing and creating staff."""
    
    @swagger_auto_schema(
        operation_description="Get list of all staff",
        responses={200: StaffSerializer(many=True)}
    )
    def get(self, request):
        """Get all staff."""
        staff = Staff.objects.all()
        serializer = StaffSerializer(staff, many=True)
        return Response(serializer.data)
    
    @swagger_auto_schema(
        operation_description="Create a new staff member",
        request_body=StaffCreateSerializer,
        responses={201: StaffSerializer}
    )
    def post(self, request):
        """Create a new staff member."""
        serializer = StaffCreateSerializer(data=request.data)
        if serializer.is_valid():
            staff = serializer.save()
            return Response(StaffSerializer(staff).data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class StaffDetail(APIView):
    """API view for staff detail operations."""
    
    def get_object(self, pk):
        """Get staff by primary key."""
        try:
            return Staff.objects.get(pk=pk)
        except Staff.DoesNotExist:
            return None
    
    @swagger_auto_schema(
        operation_description="Get staff by ID",
        responses={200: StaffSerializer, 404: 'Not found'}
    )
    def get(self, request, pk):
        """Get staff by ID."""
        staff = self.get_object(pk)
        if not staff:
            return Response({'error': 'Staff not found'}, status=status.HTTP_404_NOT_FOUND)
        serializer = StaffSerializer(staff)
        return Response(serializer.data)
    
    @swagger_auto_schema(
        operation_description="Update staff by ID",
        request_body=StaffCreateSerializer,
        responses={200: StaffSerializer, 404: 'Not found'}
    )
    def put(self, request, pk):
        """Update staff by ID."""
        staff = self.get_object(pk)
        if not staff:
            return Response({'error': 'Staff not found'}, status=status.HTTP_404_NOT_FOUND)
        serializer = StaffCreateSerializer(staff, data=request.data, partial=True)
        if serializer.is_valid():
            staff = serializer.save()
            return Response(StaffSerializer(staff).data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    
    @swagger_auto_schema(
        operation_description="Delete staff by ID",
        responses={204: 'No content', 404: 'Not found'}
    )
    def delete(self, request, pk):
        """Delete staff by ID."""
        staff = self.get_object(pk)
        if not staff:
            return Response({'error': 'Staff not found'}, status=status.HTTP_404_NOT_FOUND)
        staff.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class StaffLogin(APIView):
    """API view for staff login."""
    
    @swagger_auto_schema(
        operation_description="Staff login",
        request_body=LoginSerializer,
        responses={200: StaffSerializer, 400: 'Bad request'}
    )
    def post(self, request):
        """Authenticate staff."""
        serializer = LoginSerializer(data=request.data)
        if serializer.is_valid():
            staff = serializer.validated_data['staff']
            return Response({
                'message': 'Login successful',
                'staff': StaffSerializer(staff).data
            })
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class StaffValidate(APIView):
    """API view to validate if staff exists and is active."""
    
    @swagger_auto_schema(
        operation_description="Validate staff exists and is active",
        responses={200: openapi.Response('Staff is valid'), 404: 'Staff not found or inactive'}
    )
    def get(self, request, pk):
        """Validate staff by ID."""
        try:
            staff = Staff.objects.get(pk=pk)
            if not staff.is_active:
                return Response(
                    {'valid': False, 'error': 'Staff is inactive'},
                    status=status.HTTP_404_NOT_FOUND
                )
            return Response({
                'valid': True,
                'staff': StaffSerializer(staff).data
            })
        except Staff.DoesNotExist:
            return Response(
                {'valid': False, 'error': 'Staff not found'},
                status=status.HTTP_404_NOT_FOUND
            )


class StaffManageBook(APIView):
    """API view for staff to manage books via book-service."""
    
    def get_book_service_url(self, book_id=None):
        """Get the book service URL."""
        base_url = settings.BOOK_SERVICE_URL.rstrip('/')
        if book_id:
            return f"{base_url}/api/books/{book_id}/"
        return f"{base_url}/api/books/"
    
    @swagger_auto_schema(
        operation_description="Create a new book via book-service",
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                'staff_id': openapi.Schema(type=openapi.TYPE_INTEGER, description='Staff ID'),
                'title': openapi.Schema(type=openapi.TYPE_STRING, description='Book title'),
                'author': openapi.Schema(type=openapi.TYPE_STRING, description='Book author'),
                'isbn': openapi.Schema(type=openapi.TYPE_STRING, description='Book ISBN'),
                'price': openapi.Schema(type=openapi.TYPE_NUMBER, description='Book price'),
                'quantity': openapi.Schema(type=openapi.TYPE_INTEGER, description='Book quantity'),
            },
            required=['staff_id', 'title', 'author']
        ),
        responses={201: 'Book created', 400: 'Bad request', 403: 'Forbidden', 500: 'Service error'}
    )
    def post(self, request):
        """Create a new book via book-service."""
        staff_id = request.data.get('staff_id')
        
        # Validate staff
        try:
            staff = Staff.objects.get(pk=staff_id)
            if not staff.is_active:
                return Response(
                    {'error': 'Staff is inactive'},
                    status=status.HTTP_403_FORBIDDEN
                )
        except Staff.DoesNotExist:
            return Response(
                {'error': 'Staff not found'},
                status=status.HTTP_403_FORBIDDEN
            )
        
        # Prepare book data (exclude staff_id)
        book_data = {k: v for k, v in request.data.items() if k != 'staff_id'}
        
        try:
            response = requests.post(
                self.get_book_service_url(),
                json=book_data,
                headers={'Content-Type': 'application/json', 'X-User-Is-Staff': 'true'},
                timeout=30
            )
            return Response(response.json(), status=response.status_code)
        except requests.RequestException as e:
            return Response(
                {'error': f'Book service error: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
    
    @swagger_auto_schema(
        operation_description="Update a book via book-service",
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                'staff_id': openapi.Schema(type=openapi.TYPE_INTEGER, description='Staff ID'),
                'title': openapi.Schema(type=openapi.TYPE_STRING, description='Book title'),
                'author': openapi.Schema(type=openapi.TYPE_STRING, description='Book author'),
                'isbn': openapi.Schema(type=openapi.TYPE_STRING, description='Book ISBN'),
                'price': openapi.Schema(type=openapi.TYPE_NUMBER, description='Book price'),
                'quantity': openapi.Schema(type=openapi.TYPE_INTEGER, description='Book quantity'),
            },
            required=['staff_id']
        ),
        responses={200: 'Book updated', 400: 'Bad request', 403: 'Forbidden', 404: 'Not found', 500: 'Service error'}
    )
    def put(self, request, book_id):
        """Update a book via book-service."""
        staff_id = request.data.get('staff_id')
        
        # Validate staff
        try:
            staff = Staff.objects.get(pk=staff_id)
            if not staff.is_active:
                return Response(
                    {'error': 'Staff is inactive'},
                    status=status.HTTP_403_FORBIDDEN
                )
        except Staff.DoesNotExist:
            return Response(
                {'error': 'Staff not found'},
                status=status.HTTP_403_FORBIDDEN
            )
        
        # Prepare book data (exclude staff_id)
        book_data = {k: v for k, v in request.data.items() if k != 'staff_id'}
        
        try:
            response = requests.put(
                self.get_book_service_url(book_id),
                json=book_data,
                headers={'Content-Type': 'application/json', 'X-User-Is-Staff': 'true'},
                timeout=30
            )
            return Response(response.json(), status=response.status_code)
        except requests.RequestException as e:
            return Response(
                {'error': f'Book service error: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
    
    @swagger_auto_schema(
        operation_description="Delete a book via book-service",
        manual_parameters=[
            openapi.Parameter('staff_id', openapi.IN_QUERY, type=openapi.TYPE_INTEGER, description='Staff ID', required=True)
        ],
        responses={204: 'Book deleted', 403: 'Forbidden', 404: 'Not found', 500: 'Service error'}
    )
    def delete(self, request, book_id):
        """Delete a book via book-service."""
        staff_id = request.query_params.get('staff_id')
        
        if not staff_id:
            return Response(
                {'error': 'staff_id is required'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Validate staff
        try:
            staff = Staff.objects.get(pk=staff_id)
            if not staff.is_active:
                return Response(
                    {'error': 'Staff is inactive'},
                    status=status.HTTP_403_FORBIDDEN
                )
        except Staff.DoesNotExist:
            return Response(
                {'error': 'Staff not found'},
                status=status.HTTP_403_FORBIDDEN
            )
        
        try:
            response = requests.delete(
                self.get_book_service_url(book_id),
                headers={'X-User-Is-Staff': 'true'},
                timeout=30
            )
            if response.status_code == 204:
                return Response(status=status.HTTP_204_NO_CONTENT)
            return Response(response.json(), status=response.status_code)
        except requests.RequestException as e:
            return Response(
                {'error': f'Book service error: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
