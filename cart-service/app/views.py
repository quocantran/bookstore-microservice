import requests
from concurrent.futures import ThreadPoolExecutor, as_completed
from django.conf import settings
from rest_framework import status
from rest_framework.views import APIView
from rest_framework.response import Response

from .models import Cart, CartItem
from .serializers import (
    CartSerializer, CartCreateSerializer,
    CartItemSerializer, CartItemCreateSerializer, CartItemUpdateSerializer
)


def get_product_info(product_id):
    """Get product information from product-service."""
    try:
        response = requests.get(f"{settings.PRODUCT_SERVICE_URL}/api/products/{product_id}/", timeout=3)
        if response.status_code == 200:
            return response.json()
    except Exception:
        pass
    return None


def get_products_info_parallel(product_ids):
    """Fetch product info for multiple product IDs concurrently."""
    results = {}
    with ThreadPoolExecutor(max_workers=10) as executor:
        future_to_id = {executor.submit(get_product_info, pid): pid for pid in product_ids}
        for future in as_completed(future_to_id):
            pid = future_to_id[future]
            try:
                results[pid] = future.result()
            except:
                results[pid] = None
    return results


def validate_customer(customer_id):
    """Validate customer exists via customer-service."""
    try:
        response = requests.get(f"{settings.CUSTOMER_SERVICE_URL}/api/customers/{customer_id}/validate/", timeout=5)
        return response.status_code == 200 and response.json().get('valid', False)
    except:
        return True


def enrich_cart_items(cart):
    """Add product info to cart items using parallel fetching."""
    items = list(cart.items.all())
    if not items:
        return cart
    product_ids = [item.product_id for item in items]
    products_map = get_products_info_parallel(product_ids)
    for item in items:
        item.product_info = products_map.get(item.product_id)
    return cart


class CartListCreate(APIView):
    """API view for listing and creating carts."""

    def get(self, request):
        carts = Cart.objects.all()
        for cart in carts:
            enrich_cart_items(cart)
        serializer = CartSerializer(carts, many=True)
        return Response({'success': True, 'carts': serializer.data})

    def post(self, request):
        customer_id = request.data.get('customer_id')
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

    def get(self, request, customer_id):
        try:
            cart = Cart.objects.get(customer_id=customer_id)
            enrich_cart_items(cart)
            return Response({'success': True, 'cart': CartSerializer(cart).data})
        except Cart.DoesNotExist:
            return Response({'success': False, 'message': 'Cart not found'}, status=status.HTTP_404_NOT_FOUND)

    def delete(self, request, customer_id):
        try:
            cart = Cart.objects.get(customer_id=customer_id)
            cart.items.all().delete()
            return Response({'success': True, 'message': 'Cart cleared'})
        except Cart.DoesNotExist:
            return Response({'success': False, 'message': 'Cart not found'}, status=status.HTTP_404_NOT_FOUND)


class AddCartItem(APIView):
    """API view to add item to cart."""

    def post(self, request, customer_id):
        try:
            cart = Cart.objects.get(customer_id=customer_id)
        except Cart.DoesNotExist:
            cart = Cart.objects.create(customer_id=customer_id)

        serializer = CartItemCreateSerializer(data=request.data)
        if not serializer.is_valid():
            return Response({'success': False, 'errors': serializer.errors}, status=status.HTTP_400_BAD_REQUEST)

        product_id = serializer.validated_data['product_id']
        quantity = serializer.validated_data['quantity']

        # Add/update directly — stock validation deferred to order creation
        cart_item, created = CartItem.objects.get_or_create(
            cart=cart,
            product_id=product_id,
            defaults={'quantity': quantity}
        )

        if not created:
            cart_item.quantity += quantity
            cart_item.save()

        return Response({
            'success': True,
            'message': 'Item added to cart',
            'item': CartItemSerializer(cart_item).data
        }, status=status.HTTP_201_CREATED if created else status.HTTP_200_OK)


class UpdateCartItem(APIView):
    """API view to update/remove cart item."""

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

        product_info = get_product_info(item.product_id)
        if product_info and product_info.get('stock', 0) < quantity:
            return Response({
                'success': False,
                'message': f"Insufficient stock. Only {product_info.get('stock', 0)} available."
            }, status=status.HTTP_400_BAD_REQUEST)

        item.quantity = quantity
        item.save()
        item.product_info = product_info

        return Response({
            'success': True,
            'message': 'Item updated',
            'item': CartItemSerializer(item).data
        })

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

    def get(self, request, customer_id):
        try:
            cart = Cart.objects.get(customer_id=customer_id)
            cart_items = list(cart.items.all())
            product_ids = [item.product_id for item in cart_items]
            products_map = get_products_info_parallel(product_ids)

            for item in cart_items:
                item.product_info = products_map.get(item.product_id)

            items_data = []
            total_amount = 0

            for item in cart_items:
                product_info = getattr(item, 'product_info', {}) or {}
                subtotal = float(product_info.get('price', 0)) * item.quantity
                total_amount += subtotal

                items_data.append({
                    'id': item.id,
                    'product_id': item.product_id,
                    'product_name': product_info.get('name', 'Unknown'),
                    'product_price': product_info.get('price', 0),
                    'product_image': product_info.get('image_url', ''),
                    'quantity': item.quantity,
                    'subtotal': subtotal
                })

            total_quantity = sum(item["quantity"] for item in items_data)
            return Response({
                "success": True,
                "items": items_data,
                "total_items": len(items_data),
                "total_quantity": total_quantity,
                "total_amount": total_amount,
            })
        except Cart.DoesNotExist:
            return Response({"success": True, "items": [], "total_items": 0, "total_quantity": 0, "total_amount": 0})
