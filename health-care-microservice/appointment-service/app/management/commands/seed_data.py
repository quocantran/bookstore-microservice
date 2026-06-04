from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from app.models import Appointment


class Command(BaseCommand):
    help = "Seed appointment data"

    def handle(self, *args, **options):
        if Appointment.objects.exists():
            self.stdout.write(self.style.WARNING("Appointments already seeded, skipping."))
            return

        now = timezone.now()
        appointments = [
            {
                "patient_id": 1,
                "doctor_id": 1,
                "appointment_time": now + timedelta(days=2, hours=2),
                "reason": "Chest pain follow-up",
                "notes": "Patient reported recurring chest pain",
                "status": "scheduled",
            },
            {
                "patient_id": 2,
                "doctor_id": 2,
                "appointment_time": now + timedelta(days=3, hours=3),
                "reason": "Skin rash examination",
                "notes": "",
                "status": "scheduled",
            },
            {
                "patient_id": 3,
                "doctor_id": 3,
                "appointment_time": now + timedelta(days=1, hours=4),
                "reason": "Knee pain consultation",
                "notes": "Post-surgery follow-up",
                "status": "confirmed",
            },
            {
                "patient_id": 4,
                "doctor_id": 4,
                "appointment_time": now + timedelta(days=4, hours=1),
                "reason": "Child vaccination",
                "notes": "6-month checkup",
                "status": "scheduled",
            },
            {
                "patient_id": 5,
                "doctor_id": 5,
                "appointment_time": now + timedelta(days=5, hours=2),
                "reason": "Headache and dizziness",
                "notes": "",
                "status": "scheduled",
            },
            {
                "patient_id": 1,
                "doctor_id": 3,
                "appointment_time": now - timedelta(days=5),
                "reason": "Back pain",
                "notes": "Completed treatment",
                "status": "completed",
            },
            {
                "patient_id": 2,
                "doctor_id": 1,
                "appointment_time": now - timedelta(days=3),
                "reason": "Blood pressure check",
                "notes": "Cancelled by patient",
                "status": "cancelled",
                "cancelled_at": now - timedelta(days=4),
            },
        ]
        for data in appointments:
            Appointment.objects.create(**data)
        self.stdout.write(self.style.SUCCESS(f"Seeded {len(appointments)} appointments."))
