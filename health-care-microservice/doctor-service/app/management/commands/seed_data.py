from django.core.management.base import BaseCommand

from app.models import Doctor, WorkingSchedule


DOCTORS = [
    {
        "full_name": "BS. Nguyen Thanh Son",
        "specialization": "Cardiology",
        "years_experience": 15,
        "email": "nguyenthanhson@hospital.vn",
        "phone": "0901111111",
        "status": "available",
        "schedules": [
            {"day_of_week": 0, "start_time": "08:00", "end_time": "12:00", "slot_minutes": 30},
            {"day_of_week": 0, "start_time": "13:30", "end_time": "17:00", "slot_minutes": 30},
            {"day_of_week": 2, "start_time": "08:00", "end_time": "12:00", "slot_minutes": 30},
            {"day_of_week": 2, "start_time": "13:30", "end_time": "17:00", "slot_minutes": 30},
            {"day_of_week": 4, "start_time": "08:00", "end_time": "12:00", "slot_minutes": 30},
        ],
    },
    {
        "full_name": "BS. Tran Thi Mai",
        "specialization": "Dermatology",
        "years_experience": 10,
        "email": "tranthimai@hospital.vn",
        "phone": "0902222222",
        "status": "available",
        "schedules": [
            {"day_of_week": 1, "start_time": "08:00", "end_time": "12:00", "slot_minutes": 30},
            {"day_of_week": 1, "start_time": "13:30", "end_time": "17:00", "slot_minutes": 30},
            {"day_of_week": 3, "start_time": "08:00", "end_time": "12:00", "slot_minutes": 30},
            {"day_of_week": 3, "start_time": "13:30", "end_time": "17:00", "slot_minutes": 30},
            {"day_of_week": 5, "start_time": "09:00", "end_time": "12:00", "slot_minutes": 30},
        ],
    },
    {
        "full_name": "BS. Le Van Duc",
        "specialization": "Orthopedics",
        "years_experience": 20,
        "email": "levanduc@hospital.vn",
        "phone": "0903333333",
        "status": "available",
        "schedules": [
            {"day_of_week": 0, "start_time": "08:00", "end_time": "12:00", "slot_minutes": 45},
            {"day_of_week": 1, "start_time": "13:30", "end_time": "17:00", "slot_minutes": 45},
            {"day_of_week": 3, "start_time": "08:00", "end_time": "12:00", "slot_minutes": 45},
            {"day_of_week": 4, "start_time": "13:30", "end_time": "17:00", "slot_minutes": 45},
        ],
    },
    {
        "full_name": "BS. Pham Minh Hoa",
        "specialization": "Pediatrics",
        "years_experience": 8,
        "email": "phamminhhoa@hospital.vn",
        "phone": "0904444444",
        "status": "available",
        "schedules": [
            {"day_of_week": 0, "start_time": "07:30", "end_time": "11:30", "slot_minutes": 30},
            {"day_of_week": 1, "start_time": "07:30", "end_time": "11:30", "slot_minutes": 30},
            {"day_of_week": 2, "start_time": "07:30", "end_time": "11:30", "slot_minutes": 30},
            {"day_of_week": 3, "start_time": "07:30", "end_time": "11:30", "slot_minutes": 30},
            {"day_of_week": 4, "start_time": "07:30", "end_time": "11:30", "slot_minutes": 30},
        ],
    },
    {
        "full_name": "BS. Vo Thi Ngoc",
        "specialization": "Neurology",
        "years_experience": 12,
        "email": "vothingoc@hospital.vn",
        "phone": "0905555555",
        "status": "available",
        "schedules": [
            {"day_of_week": 1, "start_time": "08:00", "end_time": "12:00", "slot_minutes": 60},
            {"day_of_week": 2, "start_time": "13:30", "end_time": "17:30", "slot_minutes": 60},
            {"day_of_week": 4, "start_time": "08:00", "end_time": "12:00", "slot_minutes": 60},
        ],
    },
    {
        "full_name": "BS. Hoang Quoc Bao",
        "specialization": "General Medicine",
        "years_experience": 5,
        "email": "hoangquocbao@hospital.vn",
        "phone": "0906666666",
        "status": "on_leave",
        "schedules": [
            {"day_of_week": 0, "start_time": "08:00", "end_time": "17:00", "slot_minutes": 30},
            {"day_of_week": 2, "start_time": "08:00", "end_time": "17:00", "slot_minutes": 30},
            {"day_of_week": 4, "start_time": "08:00", "end_time": "17:00", "slot_minutes": 30},
        ],
    },
]


class Command(BaseCommand):
    help = "Seed doctor data with working schedules"

    def handle(self, *args, **options):
        if Doctor.objects.exists():
            self.stdout.write(self.style.WARNING("Doctors already seeded, skipping."))
            return
        for data in DOCTORS:
            schedules = data.pop("schedules")
            doctor = Doctor.objects.create(**data)
            for sched in schedules:
                WorkingSchedule.objects.create(doctor=doctor, **sched)
        self.stdout.write(self.style.SUCCESS(f"Seeded {len(DOCTORS)} doctors with schedules."))
