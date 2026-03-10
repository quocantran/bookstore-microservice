import requests
from concurrent.futures import ThreadPoolExecutor, as_completed
from django.conf import settings
from rest_framework import status
from rest_framework.views import APIView
from rest_framework.response import Response
from drf_yasg.utils import swagger_auto_schema
from drf_yasg import openapi

from .models import Cart, CartItem
from .serializers import (
    CartSerializer, CartCreateSerializer,
    CartItemSerializer, CartItemCreateSerializer, CartItemUpdateSerializer
)


def get_book_info(book_id):
    """Get book information from book-service."""
    try:
        response = requests.get(f"{settings.BOOK_SERVICE_URL}/api/books/{book_id}/", timeout=30)
        if response.status_code == 200:
            return response.json()
    except:
        pass
    return None


def get_books_info_parallel(book_ids):
    """Fetch book info for multiple book IDs concurrently."""
    results = {}
    with ThreadPoolExecutor(max_workers=10) as executor:
        future_to_id = {executor.submit(get_book_info, bid): bid for bid in book_ids}
        for future in as_completed(future_to_id):
            bid = future_to_id[future]
            try:
                results[bid] = future.result()
            except:
                results[bid] = None
    return results


def validate_customer(customer_id):
    """Validate customer exists via customer-service."""
    try:
        response = requests.get(f"{settings.CUSTOMER_SERVICE_URL}/api/customers/{customer_id}/validate/", timeout=5)
        return response.status_code == 200 and response.json().get('valid', False)
    except:
        return True  # Allow if service is down


def enrich_cart_items(cart):
    """Add book info to cart items."""
    for item in cart.items.all():
        book_info = get_book_info(item.book_id)
        item.book_info = book_info
    return cart


class CartListCreate(APIView):
    """API view for listing and creating carts."""
    
    @swagger_auto_schema(
        operation_description="Get all carts",
        responses={200: CartSerializer(many=True)}
    )
    def get(self, request):
        carts = Cart.objects.all()
        for cart in carts:
            enrich_cart_items(cart)
        serializer = CartSerializer(carts, many=True)
        return Response({'success': True, 'carts': serializer.data})
    
    @swagger_auto_schema(
        operation_description="Create a new cart (auto-created on customer registration)",
        request_body=CartCreateSerializer,
        responses={201: CartSerializer}
    )
    def post(self, request):
        customer_id = request.data.get('customer_id')
        
        # Check if cart already exists
        existing_cart = Cart.objects.filter(customer_id=customer_id).first()
        if existing_cart:
            enrich_cart_items(existing_cart)
            return Response({
                'success': True,
                'message': 'Cart already exists',
                'cart': CartSerializer(existing_cart).data
            })
        
        serializer = CartCreateSerializer(data=request.data)
        if serializer.is_valid():
            cart = serializer.save()
            return Response({
                'success': True,
                'message': 'Cart created successfully',
                'cart': CartSerializer(cart).data
            }, status=status.HTTP_201_CREATED)
        return Response({'success': False, 'errors': serializer.errors}, status=status.HTTP_400_BAD_REQUEST)


class CartDetail(APIView):
    """API view for cart detail operations by customer ID."""
    
    @swagger_auto_schema(
        operation_description="Get cart by customer ID",
        responses={200: CartSerializer}
    )
    def get(self, request, customer_id):
        try:
            cart = Cart.objects.get(customer_id=customer_id)
            enrich_cart_items(cart)
            return Response({'success': True, 'cart': CartSerializer(cart).data})
        except Cart.DoesNotExist:
            return Response({'success': False, 'message': 'Cart not found'}, status=status.HTTP_404_NOT_FOUND)
    
    @swagger_auto_schema(
        operation_description="Clear cart",
        responses={200: 'Cart cleared'}
    )
    def delete(self, request, customer_id):
        try:
            cart = Cart.objects.get(customer_id=customer_id)
            cart.items.all().delete()
            return Response({'success': True, 'message': 'Cart cleared'})
        except Cart.DoesNotExist:
            return Response({'success': False, 'message': 'Cart not found'}, status=status.HTTP_404_NOT_FOUND)


class AddCartItem(APIView):
    """API view to add item to cart."""
    
    @swagger_auto_schema(
        operation_description="Add item to cart",
        request_body=CartItemCreateSerializer,
        responses={201: CartItemSerializer}
    )
    def post(self, request, customer_id):
        try:
            cart = Cart.objects.get(customer_id=customer_id)
        except Cart.DoesNotExist:
            # Auto-create cart if not exists
            cart = Cart.objects.create(customer_id=customer_id)
        
        serializer = CartItemCreateSerializer(data=request.data)
        if not serializer.is_valid():
            return Response({'success': False, 'errors': serializer.errors}, status=status.HTTP_400_BAD_REQUEST)
        
        book_id = serializer.validated_data['book_id']
        quantity = serializer.validated_data['quantity']
        
        # Validate book exists
        book_info = get_book_info(book_id)
        if not book_info:
            return Response({'success': False, 'message': 'Book not found'}, status=status.HTTP_404_NOT_FOUND)
        
        # Check stock
        if book_info.get('stock', 0) < quantity:
            return Response({
                'success': False,
                'message': f"Insufficient stock. Only {book_info.get('stock', 0)} available."
            }, status=status.HTTP_400_BAD_REQUEST)
        
        # Check if item already in cart
        cart_item, created = CartItem.objects.get_or_create(
            cart=cart,
            book_id=book_id,
            defaults={'quantity': quantity}
        )
        
        if not created:
            cart_item.quantity += quantity
            cart_item.save()
        
        cart_item.book_info = book_info
        return Response({
            'success': True,
            'message': 'Item added to cart',
            'item': CartItemSerializer(cart_item).data
        }, status=status.HTTP_201_CREATED if created else status.HTTP_200_OK)


class UpdateCartItem(APIView):
    """API view to update/remove cart item."""
    
    @swagger_auto_schema(
        operation_description="Update cart item quantity",
        request_body=CartItemUpdateSerializer,
        responses={200: CartItemSerializer}
    )
    def put(self, request, customer_id, item_id):
        try:
            cart = Cart.objects.get(customer_id=customer_id)
            item = CartItem.objects.get(id=item_id, cart=cart)
        except (Cart.DoesNotExist, CartItem.DoesNotExist):
            return Response({'success': False, 'message': 'Item not found'}, status=status.HTTP_404_NOT_FOUND)
        
        serializer = CartItemUpdateSerializer(data=request.data)
        if not serializer.is_valid():
            return Response({'success': False, 'errors': serializer.errors}, status=status.HTTP_400_BAD_REQUEST)
        
        quantity = serializer.validated_data['quantity']
        
        # Check stock
        book_info = get_book_info(item.book_id)
        if book_info and book_info.get('stock', 0) < quantity:
            return Response({
                'success': False,
                'message': f"Insufficient stock. Only {book_info.get('stock', 0)} available."
            }, status=status.HTTP_400_BAD_REQUEST)
        
        item.quantity = quantity
        item.save()
        item.book_info = book_info
        
        return Response({
            'success': True,
            'message': 'Item updated',
            'item': CartItemSerializer(item).data
        })
    
    @swagger_auto_schema(
        operation_description="Remove item from cart",
        responses={200: 'Item removed'}
    )
    def delete(self, request, customer_id, item_id):
        try:
            cart = Cart.objects.get(customer_id=customer_id)
            item = CartItem.objects.get(id=item_id, cart=cart)
            item.delete()
            return Response({'success': True, 'message': 'Item removed from cart'})
        except (Cart.DoesNotExist, CartItem.DoesNotExist):
            return Response({'success': False, 'message': 'Item not found'}, status=status.HTTP_404_NOT_FOUND)


class CartSummary(APIView):
    """API view to get cart summary for order."""
    
    @swagger_auto_schema(
        operation_description="Get cart summary with all items and total",
        responses={200: 'Cart summary'}
    )
    def get(self, request, customer_id):
        try:
            cart = Cart.objects.get(customer_id=customer_id)
            
            # Fetch book info in parallel (do NOT re-query items.all() after)
            cart_items = list(cart.items.all())
            book_ids = [item.book_id for item in cart_items]
            books_map = get_books_info_parallel(book_ids)
            
            for item in cart_items:
                item.book_info = books_map.get(item.book_id)
            
            items_data = []
            total_amount = 0
            
            for item in cart_items:
                book_info = getattr(item, 'book_info', {}) or {}
                subtotal = float(book_info.get('price', 0)) * item.quantity
                total_amount += subtotal
                
                items_data.append({
                    'id': item.id,
                    'book_id': item.book_id,
                    'book_title': book_info.get('title', 'Unknown'),
                    'book_price': book_info.get('price', 0),
                    'quantity': item.quantity,
                    'subtotal': subtotal
                })
            
            return Response({
                'success': True,
                'customer_id': customer_id,
                'items': items_data,
                'total_items': len(items_data),
                'total_amount': total_amount
            })
        except Cart.DoesNotExist:
            return Response({'success': False, 'message': 'Cart not found'}, status=status.HTTP_404_NOT_FOUND)
