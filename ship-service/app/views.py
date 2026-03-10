from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.shortcuts import get_object_or_404
from django.utils import timezone
from datetime import timedelta
from drf_yasg.utils import swagger_auto_schema
from drf_yasg import openapi

from .models import ShippingMethod, Shipment, ShipmentHistory
from .serializers import (
    ShippingMethodSerializer,
    ShipmentSerializer,
    CreateShipmentSerializer,
    UpdateShipmentStatusSerializer,
    ShipmentHistorySerializer
)


class ShippingMethodListCreate(APIView):
    """List all shipping methods or create a new one"""
    
    @swagger_auto_schema(
        operation_description="List all active shipping methods",
        responses={200: ShippingMethodSerializer(many=True)}
    )
    def get(self, request):
        methods = ShippingMethod.objects.filter(is_active=True)
        serializer = ShippingMethodSerializer(methods, many=True)
        return Response(serializer.data)

    @swagger_auto_schema(
        operation_description="Create a new shipping method",
        request_body=ShippingMethodSerializer,
        responses={201: ShippingMethodSerializer}
    )
    def post(self, request):
        serializer = ShippingMethodSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class ShippingMethodDetail(APIView):
    """Retrieve, update or delete a shipping method"""
    
    @swagger_auto_schema(
        operation_description="Get shipping method details",
        responses={200: ShippingMethodSerializer}
    )
    def get(self, request, pk):
        method = get_object_or_404(ShippingMethod, pk=pk)
        serializer = ShippingMethodSerializer(method)
        return Response(serializer.data)

    @swagger_auto_schema(
        operation_description="Update shipping method",
        request_body=ShippingMethodSerializer,
        responses={200: ShippingMethodSerializer}
    )
    def put(self, request, pk):
        method = get_object_or_404(ShippingMethod, pk=pk)
        serializer = ShippingMethodSerializer(method, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    @swagger_auto_schema(
        operation_description="Delete shipping method",
        responses={204: 'No Content'}
    )
    def delete(self, request, pk):
        method = get_object_or_404(ShippingMethod, pk=pk)
        method.is_active = False
        method.save()
        return Response(status=status.HTTP_204_NO_CONTENT)


class ShipmentListCreate(APIView):
    """List all shipments or create a new one"""
    
    @swagger_auto_schema(
        operation_description="List all shipments",
        manual_parameters=[
            openapi.Parameter('customer_id', openapi.IN_QUERY, type=openapi.TYPE_INTEGER),
            openapi.Parameter('order_id', openapi.IN_QUERY, type=openapi.TYPE_INTEGER),
            openapi.Parameter('status', openapi.IN_QUERY, type=openapi.TYPE_STRING),
        ],
        responses={200: ShipmentSerializer(many=True)}
    )
    def get(self, request):
        shipments = Shipment.objects.all()
        
        # Filter by customer
        customer_id = request.query_params.get('customer_id')
        if customer_id:
            shipments = shipments.filter(customer_id=customer_id)
        
        # Filter by order
        order_id = request.query_params.get('order_id')
        if order_id:
            shipments = shipments.filter(order_id=order_id)
        
        # Filter by status
        ship_status = request.query_params.get('status')
        if ship_status:
            shipments = shipments.filter(status=ship_status)
        
        serializer = ShipmentSerializer(shipments, many=True)
        return Response(serializer.data)

    @swagger_auto_schema(
        operation_description="Create a new shipment (called by order-service)",
        request_body=CreateShipmentSerializer,
        responses={201: ShipmentSerializer}
    )
    def post(self, request):
        serializer = CreateShipmentSerializer(data=request.data)
        if serializer.is_valid():
            shipment = serializer.save()
            
            # Calculate estimated delivery
            if shipment.shipping_method:
                shipment.estimated_delivery = timezone.now() + timedelta(
                    days=shipment.shipping_method.estimated_days
                )
                shipment.save()
            
            return Response(
                ShipmentSerializer(shipment).data, 
                status=status.HTTP_201_CREATED
            )
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class ShipmentDetail(APIView):
    """Retrieve, update or delete a shipment"""
    
    @swagger_auto_schema(
        operation_description="Get shipment details",
        responses={200: ShipmentSerializer}
    )
    def get(self, request, pk):
        shipment = get_object_or_404(Shipment, pk=pk)
        serializer = ShipmentSerializer(shipment)
        return Response(serializer.data)

    @swagger_auto_schema(
        operation_description="Update shipment",
        request_body=ShipmentSerializer,
        responses={200: ShipmentSerializer}
    )
    def put(self, request, pk):
        shipment = get_object_or_404(Shipment, pk=pk)
        serializer = ShipmentSerializer(shipment, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class ShipmentByTracking(APIView):
    """Get shipment by tracking number"""
    
    @swagger_auto_schema(
        operation_description="Get shipment by tracking number",
        responses={200: ShipmentSerializer}
    )
    def get(self, request, tracking_number):
        shipment = get_object_or_404(Shipment, tracking_number=tracking_number)
        serializer = ShipmentSerializer(shipment)
        return Response(serializer.data)


class ShipmentByOrder(APIView):
    """Get shipment by order ID"""
    
    @swagger_auto_schema(
        operation_description="Get shipment by order ID",
        responses={200: ShipmentSerializer}
    )
    def get(self, request, order_id):
        shipment = get_object_or_404(Shipment, order_id=order_id)
        serializer = ShipmentSerializer(shipment)
        return Response(serializer.data)


class UpdateShipmentStatus(APIView):
    """Update shipment status with history tracking"""
    
    @swagger_auto_schema(
        operation_description="Update shipment status",
        request_body=UpdateShipmentStatusSerializer,
        responses={200: ShipmentSerializer}
    )
    def post(self, request, pk):
        shipment = get_object_or_404(Shipment, pk=pk)
        serializer = UpdateShipmentStatusSerializer(data=request.data)
        
        if serializer.is_valid():
            new_status = serializer.validated_data['status']
            old_status = shipment.status
            
            # Update shipment status
            shipment.status = new_status
            
            # Set timestamps
            if new_status == 'PICKED_UP' and not shipment.shipped_at:
                shipment.shipped_at = timezone.now()
            elif new_status == 'DELIVERED' and not shipment.delivered_at:
                shipment.delivered_at = timezone.now()
            
            shipment.save()
            
            # Create history entry
            ShipmentHistory.objects.create(
                shipment=shipment,
                status=new_status,
                location=serializer.validated_data.get('location', ''),
                description=serializer.validated_data.get(
                    'description', 
                    f'Status changed from {old_status} to {new_status}'
                )
            )
            
            return Response(ShipmentSerializer(shipment).data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class ShipmentHistoryView(APIView):
    """Get shipment tracking history"""
    
    @swagger_auto_schema(
        operation_description="Get shipment tracking history",
        responses={200: ShipmentHistorySerializer(many=True)}
    )
    def get(self, request, pk):
        shipment = get_object_or_404(Shipment, pk=pk)
        history = shipment.history.all()
        serializer = ShipmentHistorySerializer(history, many=True)
        return Response(serializer.data)
