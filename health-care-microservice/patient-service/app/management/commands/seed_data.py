from django.core.management.base import BaseCommand

from app.models import Patient


PATIENTS = [
    {
        "medical_record_number": "MRN-001",
        "first_name": "Nguyen",
        "last_name": "Van An",
        "date_of_birth": "1990-05-15",
        "gender": "male",
        "phone": "0901234567",
        "email": "nguyenvanan@email.com",
        "address": "123 Le Loi, Q1, TPHCM",
        "emergency_contact_name": "Nguyen Thi B",
        "emergency_contact_phone": "0907654321",
    },
    {
        "medical_record_number": "MRN-002",
        "first_name": "Tran",
        "last_name": "Thi Bich",
        "date_of_birth": "1985-08-22",
        "gender": "female",
        "phone": "0912345678",
        "email": "tranthibich@email.com",
        "address": "456 Nguyen Hue, Q1, TPHCM",
        "emergency_contact_name": "Tran Van C",
        "emergency_contact_phone": "0918765432",
    },
    {
        "medical_record_number": "MRN-003",
        "first_name": "Le",
        "last_name": "Hoang Minh",
        "date_of_birth": "1978-12-01",
        "gender": "male",
        "phone": "0923456789",
        "email": "lehoangminh@email.com",
        "address": "789 Hai Ba Trung, Q3, TPHCM",
    },
    {
        "medical_record_number": "MRN-004",
        "first_name": "Pham",
        "last_name": "Thi Dung",
        "date_of_birth": "1995-03-10",
        "gender": "female",
        "phone": "0934567890",
        "email": "phamthidung@email.com",
        "address": "321 Vo Van Tan, Q3, TPHCM",
        "emergency_contact_name": "Pham Van E",
        "emergency_contact_phone": "0938765432",
    },
    {
        "medical_record_number": "MRN-005",
        "first_name": "Hoang",
        "last_name": "Duc Thanh",
        "date_of_birth": "2000-07-20",
        "gender": "male",
        "phone": "0945678901",
        "email": "hoangducthanh@email.com",
        "address": "654 CMT8, Q10, TPHCM",
    },
    {
        "medical_record_number": "MRN-006",
        "first_name": "Vo",
        "last_name": "Thi Hoa",
        "date_of_birth": "1992-11-05",
        "gender": "female",
        "phone": "0956789012",
        "email": "vothihoa@email.com",
        "address": "987 Ly Thuong Kiet, Q10, TPHCM",
    },
    {
        "medical_record_number": "MRN-007",
        "first_name": "Do",
        "last_name": "Minh Tuan",
        "date_of_birth": "1988-01-25",
        "gender": "male",
        "phone": "0967890123",
        "email": "dominhtuan@email.com",
        "address": "147 Dien Bien Phu, Binh Thanh, TPHCM",
    },
    {
        "medical_record_number": "MRN-008",
        "first_name": "Bui",
        "last_name": "Thi Lan",
        "date_of_birth": "1998-09-14",
        "gender": "female",
        "phone": "0978901234",
        "email": "buithilan@email.com",
        "address": "258 Phan Xich Long, Phu Nhuan, TPHCM",
    },
]


class Command(BaseCommand):
    help = "Seed patient data"

    def handle(self, *args, **options):
        if Patient.objects.exists():
            self.stdout.write(self.style.WARNING("Patients already seeded, skipping."))
            return
        for data in PATIENTS:
            Patient.objects.create(**data)
        self.stdout.write(self.style.SUCCESS(f"Seeded {len(PATIENTS)} patients."))
