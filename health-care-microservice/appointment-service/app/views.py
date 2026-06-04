from django.conf import settings
from django.utils import timezone
from requests import RequestException
import requests
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Appointment
from .serializers import AppointmentSerializer


class AppointmentListCreateView(APIView):
    def get(self, request):
        queryset = Appointment.objects.all()
        patient_id = request.query_params.get("patient_id")
        doctor_id = request.query_params.get("doctor_id")
        status_param = request.query_params.get("status")
        if patient_id:
            queryset = queryset.filter(patient_id=patient_id)
        if doctor_id:
            queryset = queryset.filter(doctor_id=doctor_id)
        if status_param:
            queryset = queryset.filter(status=status_param)
        return Response(AppointmentSerializer(queryset, many=True).data)

    def post(self, request):
        serializer = AppointmentSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        payload = serializer.validated_data
        valid, message = validate_dependencies(payload["patient_id"], payload["doctor_id"], payload["appointment_time"])
        if not valid:
            return Response({"message": message}, status=status.HTTP_400_BAD_REQUEST)

        conflict_exists = Appointment.objects.filter(
            doctor_id=payload["doctor_id"],
            appointment_time=payload["appointment_time"],
            status__in=["scheduled", "confirmed"],
        ).exists()
        if conflict_exists:
            return Response({"message": "Appointment slot is already booked"}, status=status.HTTP_409_CONFLICT)

        appointment = serializer.save()
        return Response(AppointmentSerializer(appointment).data, status=status.HTTP_201_CREATED)


class AppointmentDetailView(APIView):
    def get_object(self, pk):
        return Appointment.objects.filter(pk=pk).first()

    def get(self, request, pk):
        appointment = self.get_object(pk)
        if not appointment:
            return Response({"message": "Appointment not found"}, status=status.HTTP_404_NOT_FOUND)
        return Response(AppointmentSerializer(appointment).data)

    def put(self, request, pk):
        appointment = self.get_object(pk)
        if not appointment:
            return Response({"message": "Appointment not found"}, status=status.HTTP_404_NOT_FOUND)
        serializer = AppointmentSerializer(appointment, data=request.data, partial=True)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        payload = serializer.validated_data
        patient_id = payload.get("patient_id", appointment.patient_id)
        doctor_id = payload.get("doctor_id", appointment.doctor_id)
        appointment_time = payload.get("appointment_time", appointment.appointment_time)

        valid, message = validate_dependencies(patient_id, doctor_id, appointment_time)
        if not valid:
            return Response({"message": message}, status=status.HTTP_400_BAD_REQUEST)

        conflict_exists = Appointment.objects.filter(
            doctor_id=doctor_id,
            appointment_time=appointment_time,
            status__in=["scheduled", "confirmed"],
        ).exclude(pk=appointment.id).exists()
        if conflict_exists:
            return Response({"message": "Appointment slot is already booked"}, status=status.HTTP_409_CONFLICT)

        serializer.save()
        return Response(serializer.data)

    def delete(self, request, pk):
        appointment = self.get_object(pk)
        if not appointment:
            return Response({"message": "Appointment not found"}, status=status.HTTP_404_NOT_FOUND)
        appointment.status = "cancelled"
        appointment.cancelled_at = timezone.now()
        appointment.save(update_fields=["status", "cancelled_at", "updated_at"])
        return Response({"message": "Appointment cancelled"})


class AppointmentConfirmView(APIView):
    """Doctor confirms a scheduled appointment."""

    def post(self, request, pk):
        appointment = Appointment.objects.filter(pk=pk).first()
        if not appointment:
            return Response({"message": "Appointment not found"}, status=status.HTTP_404_NOT_FOUND)
        if appointment.status != "scheduled":
            return Response(
                {"message": f"Cannot confirm appointment with status '{appointment.status}'"},
                status=status.HTTP_400_BAD_REQUEST,
            )
        notes = request.data.get("notes")
        if notes is not None:
            appointment.notes = notes
        appointment.status = "confirmed"
        appointment.save(update_fields=["status", "notes", "updated_at"])
        return Response(AppointmentSerializer(appointment).data)


class AppointmentCompleteView(APIView):
    """Doctor marks an appointment as completed."""

    def post(self, request, pk):
        appointment = Appointment.objects.filter(pk=pk).first()
        if not appointment:
            return Response({"message": "Appointment not found"}, status=status.HTTP_404_NOT_FOUND)
        if appointment.status not in ("confirmed", "scheduled"):
            return Response(
                {"message": f"Cannot complete appointment with status '{appointment.status}'"},
                status=status.HTTP_400_BAD_REQUEST,
            )
        notes = request.data.get("notes")
        if notes is not None:
            appointment.notes = notes
        appointment.status = "completed"
        appointment.save(update_fields=["status", "notes", "updated_at"])
        return Response(AppointmentSerializer(appointment).data)


def validate_dependencies(patient_id, doctor_id, appointment_time):
    if not patient_exists(patient_id):
        return False, "Patient does not exist"
    if not doctor_exists(doctor_id):
        return False, "Doctor does not exist"
    if not slot_available(doctor_id, appointment_time):
        return False, "Requested slot is not available for doctor"
    return True, ""


def patient_exists(patient_id):
    url = f"{settings.PATIENT_SERVICE_URL}/patients/{patient_id}"
    try:
        response = requests.get(url, timeout=5)
        return response.status_code == 200
    except RequestException:
        return False


def doctor_exists(doctor_id):
    url = f"{settings.DOCTOR_SERVICE_URL}/doctors/{doctor_id}"
    try:
        response = requests.get(url, timeout=5)
        return response.status_code == 200
    except RequestException:
        return False


def slot_available(doctor_id, appointment_time):
    url = f"{settings.DOCTOR_SERVICE_URL}/doctors/{doctor_id}/availability"
    date_str = appointment_time.date().isoformat()
    try:
        response = requests.get(url, params={"date": date_str}, timeout=5)
        if response.status_code != 200:
            return False
        payload = response.json()
        slots = payload.get("slots", [])
        # Strip timezone info for comparison — doctor service returns naive datetimes
        naive_time = appointment_time.replace(second=0, microsecond=0, tzinfo=None)
        slot_value = naive_time.isoformat()
        return slot_value in slots
    except RequestException:
        return False
