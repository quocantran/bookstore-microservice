from django.urls import path
from . import views

urlpatterns = [
    # Shipping Methods
    path('shipping-methods/', views.ShippingMethodListCreate.as_view(), name='shipping-method-list'),
    path('shipping-methods/<int:pk>/', views.ShippingMethodDetail.as_view(), name='shipping-method-detail'),
    
    # Shipments
    path('shipments/', views.ShipmentListCreate.as_view(), name='shipment-list'),
    path('shipments/<int:pk>/', views.ShipmentDetail.as_view(), name='shipment-detail'),
    path('shipments/<int:pk>/status/', views.UpdateShipmentStatus.as_view(), name='shipment-status'),
    path('shipments/<int:pk>/history/', views.ShipmentHistoryView.as_view(), name='shipment-history'),
    
    # Lookup endpoints
    path('shipments/tracking/<str:tracking_number>/', views.ShipmentByTracking.as_view(), name='shipment-by-tracking'),
    path('shipments/order/<int:order_id>/', views.ShipmentByOrder.as_view(), name='shipment-by-order'),
]
