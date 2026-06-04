from django.utils import timezone
from rest_framework import serializers

from .models import Appointment


class AppointmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Appointment
        fields = [
            "id",
            "patient_id",
            "doctor_id",
            "appointment_time",
            "reason",
            "notes",
            "status",
            "cancelled_at",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "cancelled_at", "created_at", "updated_at"]

    def validate_appointment_time(self, value):
        if value < timezone.now():
            raise serializers.ValidationError("appointment_time must be in the future")
        return value

