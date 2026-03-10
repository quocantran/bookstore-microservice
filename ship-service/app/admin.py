from django.contrib import admin
from .models import ShippingMethod, Shipment, ShipmentHistory

admin.site.register(ShippingMethod)
admin.site.register(Shipment)
admin.site.register(ShipmentHistory)
