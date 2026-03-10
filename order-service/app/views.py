import requests
from decimal import Decimal
from concurrent.futures import ThreadPoolExecutor
from django.conf import settings
from django.db import transaction
from rest_framework import status
from rest_framework.views import APIView
from rest_framework.response import Response
from drf_yasg.utils import swagger_auto_schema
from drf_yasg import openapi

from .models import Order, OrderItem
from .serializers import OrderSerializer, CreateOrderSerializer, UpdateOrderStatusSerializer


class OrderListCreate(APIView):
    """API view for listing and creating orders."""
    
    @swagger_auto_schema(
        operation_description="Get all orders or filter by customer",
        manual_parameters=[
            openapi.Parameter('customer_id', openapi.IN_QUERY, type=openapi.TYPE_INTEGER),
        ],
        responses={200: OrderSerializer(many=True)}
    )
    def get(self, request):
        orders = Order.objects.all()
        customer_id = request.query_params.get('customer_id')
        if customer_id:
            orders = orders.filter(customer_id=customer_id)
        serializer = OrderSerializer(orders, many=True)
        return Response({'success': True, 'orders': serializer.data})
    
    @swagger_auto_schema(
        operation_description="Create a new order from cart",
        request_body=CreateOrderSerializer,
        responses={201: OrderSerializer}
    )
    def post(self, request):
        serializer = CreateOrderSerializer(data=request.data)
        if not serializer.is_valid():
            print(f"[order-service] Validation errors: {serializer.errors} | Data: {request.data}")
            return Response({'success': False, 'errors': serializer.errors}, status=status.HTTP_400_BAD_REQUEST)
        
        data = serializer.validated_data
        customer_id = data['customer_id']
        
        # Get cart summary
        try:
            cart_response = requests.get(
                f"{settings.CART_SERVICE_URL}/api/carts/{customer_id}/summary/",
                timeout=30
            )
            if cart_response.status_code != 200:
                return Response({
                    'success': False,
                    'message': 'Cart not found or empty'
                }, status=status.HTTP_400_BAD_REQUEST)
            
            cart_data = cart_response.json()
            if not cart_data.get('items'):
                return Response({
                    'success': False,
                    'message': 'Cart is empty'
                }, status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            return Response({
                'success': False,
                'message': f'Failed to get cart: {str(e)}'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
        
        # Fetch shipping cost from ship-service
        shipping_cost = Decimal('0')
        try:
            ship_methods_resp = requests.get(
                f"{settings.SHIP_SERVICE_URL}/api/shipping-methods/",
                timeout=5
            )
            if ship_methods_resp.status_code == 200:
                for m in ship_methods_resp.json():
                    if m.get('name', '').upper() == data['shipping_method']:
                        shipping_cost = Decimal(str(m['base_cost']))
                        break
        except Exception as e:
            print(f"Failed to fetch shipping methods: {e}")
        
        total_amount = Decimal(str(cart_data['total_amount'])) + shipping_cost
        
        try:
            with transaction.atomic():
                # Create order
                order = Order.objects.create(
                    customer_id=customer_id,
                    total_amount=total_amount,
                    shipping_cost=shipping_cost,
                    shipping_address=data['shipping_address'],
                    shipping_method=data['shipping_method'],
                    payment_method=data['payment_method'],
                    notes=data.get('notes', ''),
                    status='PENDING'
                )
                
                # Create order items
                for item in cart_data['items']:
                    OrderItem.objects.create(
                        order=order,
                        book_id=item['book_id'],
                        book_title=item.get('book_title') or item.get('title', 'Unknown'),
                        book_price=Decimal(str(item.get('book_price') or item.get('price', 0))),
                        quantity=item['quantity']
                    )
                
                # Bank transfer: auto-set status to PAID
                if data['payment_method'] == 'BANK_TRANSFER':
                    order.status = 'PAID'
                    order.save()
                
                # Create shipment and save tracking number
                try:
                    ship_resp = requests.post(
                        f"{settings.SHIP_SERVICE_URL}/api/shipments/",
                        json={
                            'order_id': order.id,
                            'customer_id': customer_id,
                            'shipping_address': data['shipping_address'],
                            'shipping_method_code': data['shipping_method'],
                            'recipient_name': data.get('recipient_name', ''),
                            'recipient_phone': data.get('recipient_phone', ''),
                        },
                        timeout=5
                    )
                    if ship_resp.status_code in [200, 201]:
                        ship_data = ship_resp.json()
                        tracking = ship_data.get('tracking_number', '')
                        if tracking:
                            order.tracking_number = tracking
                            order.save(update_fields=['tracking_number'])
                except Exception as e:
                    print(f"Ship service error: {e}")
                
                # Decrease book stock in parallel
                def _decrease_stock(item):
                    try:
                        requests.post(
                            f"{settings.BOOK_SERVICE_URL}/api/books/{item['book_id']}/decrease-stock/",
                            json={'quantity': item['quantity']},
                            timeout=5
                        )
                    except:
                        pass
                
                with ThreadPoolExecutor(max_workers=10) as executor:
                    executor.map(_decrease_stock, cart_data['items'])
                
                # Clear cart
                try:
                    requests.delete(f"{settings.CART_SERVICE_URL}/api/carts/{customer_id}/", timeout=5)
                except:
                    pass
                
                return Response({
                    'success': True,
                    'message': 'Order created successfully',
                    'order': OrderSerializer(order).data
                }, status=status.HTTP_201_CREATED)
                
        except Exception as e:
            return Response({
                'success': False,
                'message': f'Failed to create order: {str(e)}'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class OrderDetail(APIView):
    """API view for order detail operations."""
    
    @swagger_auto_schema(
        operation_description="Get order by ID",
        responses={200: OrderSerializer}
    )
    def get(self, request, pk):
        try:
            order = Order.objects.get(pk=pk)
            return Response({'success': True, 'order': OrderSerializer(order).data})
        except Order.DoesNotExist:
            return Response({'success': False, 'message': 'Order not found'}, status=status.HTTP_404_NOT_FOUND)
    
    @swagger_auto_schema(
        operation_description="Update order status",
        request_body=UpdateOrderStatusSerializer,
        responses={200: OrderSerializer}
    )
    def put(self, request, pk):
        try:
            order = Order.objects.get(pk=pk)
        except Order.DoesNotExist:
            return Response({'success': False, 'message': 'Order not found'}, status=status.HTTP_404_NOT_FOUND)
        
        serializer = UpdateOrderStatusSerializer(data=request.data)
        if serializer.is_valid():
            order.status = serializer.validated_data['status']
            order.save()
            return Response({'success': True, 'order': OrderSerializer(order).data})
        return Response({'success': False, 'errors': serializer.errors}, status=status.HTTP_400_BAD_REQUEST)
    
    @swagger_auto_schema(
        operation_description="Cancel order",
        responses={200: 'Order cancelled'}
    )
    def delete(self, request, pk):
        try:
            order = Order.objects.get(pk=pk)
            if order.status in ['SHIPPED', 'DELIVERED']:
                return Response({
                    'success': False,
                    'message': 'Cannot cancel shipped/delivered order'
                }, status=status.HTTP_400_BAD_REQUEST)
            
            order.status = 'CANCELLED'
            order.save()
            
            # Restore book stock
            for item in order.items.all():
                try:
                    requests.post(
                        f"{settings.BOOK_SERVICE_URL}/api/books/{item.book_id}/increase-stock/",
                        json={'quantity': item.quantity},
                        timeout=5
                    )
                except:
                    pass
            
            return Response({'success': True, 'message': 'Order cancelled'})
        except Order.DoesNotExist:
            return Response({'success': False, 'message': 'Order not found'}, status=status.HTTP_404_NOT_FOUND)


class OrderByNumber(APIView):
    """API view to get order by order number."""
    
    @swagger_auto_schema(
        operation_description="Get order by order number",
        responses={200: OrderSerializer}
    )
    def get(self, request, order_number):
        try:
            order = Order.objects.get(order_number=order_number)
            return Response({'success': True, 'order': OrderSerializer(order).data})
        except Order.DoesNotExist:
            return Response({'success': False, 'message': 'Order not found'}, status=status.HTTP_404_NOT_FOUND)


class CustomerOrders(APIView):
    """API view to get orders for a customer."""
    
    @swagger_auto_schema(
        operation_description="Get all orders for a customer",
        responses={200: OrderSerializer(many=True)}
    )
    def get(self, request, customer_id):
        orders = Order.objects.filter(customer_id=customer_id)
        serializer = OrderSerializer(orders, many=True)
        return Response({'success': True, 'orders': serializer.data})
