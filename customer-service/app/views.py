from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.contrib.auth.hashers import check_password
from django.conf import settings
import requests

from .models import Customer, Address
from .serializers import CustomerSerializer, CustomerCreateSerializer, LoginSerializer, AddressSerializer


class CustomerListCreate(APIView):
    """
    GET /api/customers/ - List all customers
    POST /api/customers/ - Register new customer (auto-create cart)
    """
    def get(self, request):
        customers = Customer.objects.all()
        serializer = CustomerSerializer(customers, many=True)
        return Response({'success': True, 'customers': serializer.data})

    def post(self, request):
        serializer = CustomerCreateSerializer(data=request.data)
        if serializer.is_valid():
            customer = serializer.save()
            
            # Call cart-service to create cart for new customer
            try:
                cart_url = f"{settings.CART_SERVICE_URL}/api/carts/"
                requests.post(cart_url, json={'customer_id': customer.id}, timeout=5)
            except Exception as e:
                print(f"Warning: Could not create cart: {e}")
            
            return Response({
                'success': True,
                'message': 'Registration successful!',
                'customer': CustomerSerializer(customer).data
            }, status=status.HTTP_201_CREATED)
        return Response({'success': False, 'errors': serializer.errors}, status=status.HTTP_400_BAD_REQUEST)


class CustomerDetail(APIView):
    """
    GET /api/customers/<id>/ - Get customer detail
    PUT /api/customers/<id>/ - Update customer
    DELETE /api/customers/<id>/ - Delete customer
    """
    def get(self, request, pk):
        try:
            customer = Customer.objects.get(pk=pk)
            return Response({'success': True, 'customer': CustomerSerializer(customer).data})
        except Customer.DoesNotExist:
            return Response({'success': False, 'message': 'Customer not found'}, status=status.HTTP_404_NOT_FOUND)

    def put(self, request, pk):
        try:
            customer = Customer.objects.get(pk=pk)
            serializer = CustomerSerializer(customer, data=request.data, partial=True)
            if serializer.is_valid():
                serializer.save()
                return Response({'success': True, 'customer': serializer.data})
            return Response({'success': False, 'errors': serializer.errors}, status=status.HTTP_400_BAD_REQUEST)
        except Customer.DoesNotExist:
            return Response({'success': False, 'message': 'Customer not found'}, status=status.HTTP_404_NOT_FOUND)

    def delete(self, request, pk):
        try:
            customer = Customer.objects.get(pk=pk)
            customer.delete()
            return Response({'success': True, 'message': 'Customer deleted'})
        except Customer.DoesNotExist:
            return Response({'success': False, 'message': 'Customer not found'}, status=status.HTTP_404_NOT_FOUND)


class CustomerLogin(APIView):
    """POST /api/login/ - Customer login"""
    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        if serializer.is_valid():
            try:
                customer = Customer.objects.get(email=serializer.validated_data['email'])
                if check_password(serializer.validated_data['password'], customer.password):
                    return Response({
                        'success': True,
                        'message': f'Welcome {customer.name}!',
                        'customer': CustomerSerializer(customer).data
                    })
                return Response({'success': False, 'message': 'Invalid password'}, status=status.HTTP_401_UNAUTHORIZED)
            except Customer.DoesNotExist:
                return Response({'success': False, 'message': 'Email not found'}, status=status.HTTP_404_NOT_FOUND)
        return Response({'success': False, 'errors': serializer.errors}, status=status.HTTP_400_BAD_REQUEST)


class CustomerValidate(APIView):
    """GET /api/customers/<id>/validate/ - Validate customer exists"""
    def get(self, request, pk):
        try:
            customer = Customer.objects.get(pk=pk)
            return Response({'valid': True, 'customer': CustomerSerializer(customer).data})
        except Customer.DoesNotExist:
            return Response({'valid': False}, status=status.HTTP_404_NOT_FOUND)


class AddressListCreate(APIView):
    """
    GET /api/customers/<customer_id>/addresses/ - List addresses
    POST /api/customers/<customer_id>/addresses/ - Create address
    """
    def get(self, request, customer_id):
        try:
            customer = Customer.objects.get(pk=customer_id)
        except Customer.DoesNotExist:
            return Response({'success': False, 'message': 'Customer not found'}, status=status.HTTP_404_NOT_FOUND)
        addresses = customer.addresses.all()
        serializer = AddressSerializer(addresses, many=True)
        return Response({'success': True, 'addresses': serializer.data})

    def post(self, request, customer_id):
        try:
            customer = Customer.objects.get(pk=customer_id)
        except Customer.DoesNotExist:
            return Response({'success': False, 'message': 'Customer not found'}, status=status.HTTP_404_NOT_FOUND)

        data = request.data.copy()
        data['customer'] = customer.id
        serializer = AddressSerializer(data=data)
        if serializer.is_valid():
            address = serializer.save()
            # If this is set as default, unset others
            if address.is_default:
                Address.objects.filter(customer=customer).exclude(pk=address.pk).update(is_default=False)
            # If it's the first address, auto-set as default
            if customer.addresses.count() == 1:
                address.is_default = True
                address.save()
            return Response({'success': True, 'address': AddressSerializer(address).data}, status=status.HTTP_201_CREATED)
        return Response({'success': False, 'errors': serializer.errors}, status=status.HTTP_400_BAD_REQUEST)


class AddressDetail(APIView):
    """
    GET /api/customers/<customer_id>/addresses/<pk>/ - Get address
    PUT /api/customers/<customer_id>/addresses/<pk>/ - Update address
    DELETE /api/customers/<customer_id>/addresses/<pk>/ - Delete address
    """
    def get(self, request, customer_id, pk):
        try:
            address = Address.objects.get(pk=pk, customer_id=customer_id)
            return Response({'success': True, 'address': AddressSerializer(address).data})
        except Address.DoesNotExist:
            return Response({'success': False, 'message': 'Address not found'}, status=status.HTTP_404_NOT_FOUND)

    def put(self, request, customer_id, pk):
        try:
            address = Address.objects.get(pk=pk, customer_id=customer_id)
        except Address.DoesNotExist:
            return Response({'success': False, 'message': 'Address not found'}, status=status.HTTP_404_NOT_FOUND)
        serializer = AddressSerializer(address, data=request.data, partial=True)
        if serializer.is_valid():
            address = serializer.save()
            if address.is_default:
                Address.objects.filter(customer_id=customer_id).exclude(pk=address.pk).update(is_default=False)
            return Response({'success': True, 'address': AddressSerializer(address).data})
        return Response({'success': False, 'errors': serializer.errors}, status=status.HTTP_400_BAD_REQUEST)

    def delete(self, request, customer_id, pk):
        try:
            address = Address.objects.get(pk=pk, customer_id=customer_id)
            address.delete()
            return Response({'success': True, 'message': 'Address deleted'})
        except Address.DoesNotExist:
            return Response({'success': False, 'message': 'Address not found'}, status=status.HTTP_404_NOT_FOUND)


class SetDefaultAddress(APIView):
    """POST /api/customers/<customer_id>/addresses/<pk>/set-default/"""
    def post(self, request, customer_id, pk):
        try:
            address = Address.objects.get(pk=pk, customer_id=customer_id)
        except Address.DoesNotExist:
            return Response({'success': False, 'message': 'Address not found'}, status=status.HTTP_404_NOT_FOUND)
        Address.objects.filter(customer_id=customer_id).update(is_default=False)
        address.is_default = True
        address.save()
        return Response({'success': True, 'message': 'Default address updated'})
