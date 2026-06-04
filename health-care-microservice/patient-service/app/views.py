from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Patient
from .serializers import PatientSerializer


class PatientListCreateView(APIView):
    def get(self, request):
        include_inactive = request.query_params.get("include_inactive", "false").lower() == "true"
        queryset = Patient.objects.all() if include_inactive else Patient.objects.filter(is_active=True)
        serializer = PatientSerializer(queryset, many=True)
        return Response(serializer.data)

    def post(self, request):
        serializer = PatientSerializer(data=request.data)
        if serializer.is_valid():
            patient = serializer.save()
            return Response(PatientSerializer(patient).data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class PatientDetailView(APIView):
    def get_object(self, pk):
        return Patient.objects.filter(pk=pk).first()

    def get(self, request, pk):
        patient = self.get_object(pk)
        if not patient:
            return Response({"message": "Patient not found"}, status=status.HTTP_404_NOT_FOUND)
        return Response(PatientSerializer(patient).data)

    def put(self, request, pk):
        patient = self.get_object(pk)
        if not patient:
            return Response({"message": "Patient not found"}, status=status.HTTP_404_NOT_FOUND)
        serializer = PatientSerializer(patient, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def delete(self, request, pk):
        patient = self.get_object(pk)
        if not patient:
            return Response({"message": "Patient not found"}, status=status.HTTP_404_NOT_FOUND)
        patient.is_active = False
        patient.save(update_fields=["is_active", "updated_at"])
        return Response({"message": "Patient was deactivated"})


class PatientLoginView(APIView):
    """Simple email-based login for patients."""

    def post(self, request):
        email = request.data.get("email", "").strip().lower()
        if not email:
            return Response({"message": "Email is required"}, status=status.HTTP_400_BAD_REQUEST)
        patient = Patient.objects.filter(email__iexact=email, is_active=True).first()
        if not patient:
            return Response({"message": "Patient not found"}, status=status.HTTP_401_UNAUTHORIZED)
        return Response(PatientSerializer(patient).data)

