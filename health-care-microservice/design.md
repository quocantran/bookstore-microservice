# Healthcare Microservice Design

## 1. Patient Service (Patient Context)

### Entity: Patient
| Attribute | Type | Constraints / Meaning |
|---|---|---|
| id | bigint | Primary key, auto increment |
| medical_record_number | varchar(32) | Unique patient medical record code |
| first_name | varchar(100) | Required |
| last_name | varchar(100) | Required |
| date_of_birth | date | Required |
| gender | enum(male,female,other) | Required |
| phone | varchar(20) | Required |
| email | varchar | Unique, required |
| address | text | Optional |
| emergency_contact_name | varchar(120) | Optional |
| emergency_contact_phone | varchar(20) | Optional |
| is_active | boolean | Soft delete flag |
| created_at | datetime | Auto set on create |
| updated_at | datetime | Auto set on update |

### API
- GET `/patients`
- GET `/patients/{id}`
- POST `/patients`
- PUT `/patients/{id}`
- DELETE `/patients/{id}` (soft delete: set `is_active=false`)

## 2. Doctor Service (Doctor Context)

### Entity: Doctor
| Attribute | Type | Constraints / Meaning |
|---|---|---|
| id | bigint | Primary key, auto increment |
| full_name | varchar(150) | Required |
| specialization | varchar(120) | Required |
| years_experience | int | Required, >= 0 |
| email | varchar | Unique, required |
| phone | varchar(20) | Required |
| status | enum(available,unavailable,on_leave) | Current doctor availability status |
| is_active | boolean | Soft active flag |
| created_at | datetime | Auto set on create |
| updated_at | datetime | Auto set on update |

### Entity: WorkingSchedule
| Attribute | Type | Constraints / Meaning |
|---|---|---|
| id | bigint | Primary key, auto increment |
| doctor | FK -> Doctor.id | Required, cascade delete |
| day_of_week | tinyint | 0=Monday ... 6=Sunday |
| start_time | time | Required |
| end_time | time | Required |
| slot_minutes | smallint | Slot size in minutes, default 30 |
| is_active | boolean | Schedule is currently usable |

### API
- GET `/doctors`
- GET `/doctors/{id}`
- POST `/doctors`
- PUT `/doctors/{id}`
- GET `/doctors/{id}/availability` (supports `?date=YYYY-MM-DD`)

## 3. Appointment Service (Appointment Context)

### Entity: Appointment
| Attribute | Type | Constraints / Meaning |
|---|---|---|
| id | bigint | Primary key, auto increment |
| patient_id | bigint | External reference to Patient Service |
| doctor_id | bigint | External reference to Doctor Service |
| appointment_time | datetime | Required, future datetime |
| reason | varchar(255) | Optional |
| notes | text | Optional |
| status | enum(scheduled,confirmed,completed,cancelled) | Appointment lifecycle state |
| cancelled_at | datetime | Set when cancelled |
| created_at | datetime | Auto set on create |
| updated_at | datetime | Auto set on update |

### API
- POST `/appointments`
- GET `/appointments`
- GET `/appointments/{id}`
- PUT `/appointments/{id}`
- DELETE `/appointments/{id}` (cancel appointment)

## 4. Cross-service dependency and interaction

Appointment Service validates by calling:
1. `GET /patients/{id}` in Patient Service.
2. `GET /doctors/{id}` in Doctor Service.
3. `GET /doctors/{id}/availability?date=YYYY-MM-DD` in Doctor Service.

Only when all checks pass, appointment data is stored.
