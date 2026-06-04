from datetime import datetime, timedelta

from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Doctor
from .serializers import DoctorSerializer


def build_daily_slots(target_date, schedules):
    slots = []
    for schedule in schedules:
        start_dt = datetime.combine(target_date, schedule.start_time)
        end_dt = datetime.combine(target_date, schedule.end_time)
        current = start_dt
        while current + timedelta(minutes=schedule.slot_minutes) <= end_dt:
            slots.append(current.replace(second=0, microsecond=0).isoformat())
            current += timedelta(minutes=schedule.slot_minutes)
    return slots


class DoctorListCreateView(APIView):
    def get(self, request):
        doctors = Doctor.objects.filter(is_active=True)
        return Response(DoctorSerializer(doctors, many=True).data)

    def post(self, request):
        serializer = DoctorSerializer(data=request.data)
        if serializer.is_valid():
            doctor = serializer.save()
            return Response(DoctorSerializer(doctor).data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class DoctorDetailView(APIView):
    def get_object(self, pk):
        return Doctor.objects.filter(pk=pk, is_active=True).first()

    def get(self, request, pk):
        doctor = self.get_object(pk)
        if not doctor:
            return Response({"message": "Doctor not found"}, status=status.HTTP_404_NOT_FOUND)
        return Response(DoctorSerializer(doctor).data)

    def put(self, request, pk):
        doctor = self.get_object(pk)
        if not doctor:
            return Response({"message": "Doctor not found"}, status=status.HTTP_404_NOT_FOUND)
        serializer = DoctorSerializer(doctor, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class DoctorAvailabilityView(APIView):
    def get(self, request, pk):
        doctor = Doctor.objects.filter(pk=pk, is_active=True).first()
        if not doctor:
            return Response({"message": "Doctor not found"}, status=status.HTTP_404_NOT_FOUND)
        if doctor.status != "available":
            return Response({"doctor_id": doctor.id, "slots": []})

        date_param = request.query_params.get("date")
        schedules = doctor.working_schedules.filter(is_active=True)
        if date_param:
            try:
                target_date = datetime.strptime(date_param, "%Y-%m-%d").date()
            except ValueError:
                return Response({"message": "date must be YYYY-MM-DD"}, status=status.HTTP_400_BAD_REQUEST)

            day_schedules = schedules.filter(day_of_week=target_date.weekday())
            slots = build_daily_slots(target_date, day_schedules)
            return Response({"doctor_id": doctor.id, "date": target_date.isoformat(), "slots": slots})

        result = []
        today = datetime.utcnow().date()
        for i in range(7):
            target_date = today + timedelta(days=i)
            day_schedules = schedules.filter(day_of_week=target_date.weekday())
            result.append(
                {
                    "date": target_date.isoformat(),
                    "slots": build_daily_slots(target_date, day_schedules),
                }
            )
        return Response({"doctor_id": doctor.id, "availability": result})


class DoctorLoginView(APIView):
    """Simple email-based login for doctors."""

    def post(self, request):
        email = request.data.get("email", "").strip().lower()
        if not email:
            return Response({"message": "Email is required"}, status=status.HTTP_400_BAD_REQUEST)
        doctor = Doctor.objects.filter(email__iexact=email, is_active=True).first()
        if not doctor:
            return Response({"message": "Doctor not found"}, status=status.HTTP_401_UNAUTHORIZED)
        return Response(DoctorSerializer(doctor).data)

