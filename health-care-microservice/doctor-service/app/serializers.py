from rest_framework import serializers

from .models import Doctor, WorkingSchedule


class WorkingScheduleSerializer(serializers.ModelSerializer):
    class Meta:
        model = WorkingSchedule
        fields = [
            "id",
            "doctor",
            "day_of_week",
            "start_time",
            "end_time",
            "slot_minutes",
            "is_active",
        ]
        read_only_fields = ["id"]
        extra_kwargs = {"doctor": {"required": False}}


class DoctorSerializer(serializers.ModelSerializer):
    working_schedules = WorkingScheduleSerializer(many=True, required=False)

    class Meta:
        model = Doctor
        fields = [
            "id",
            "full_name",
            "specialization",
            "years_experience",
            "email",
            "phone",
            "status",
            "is_active",
            "working_schedules",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def create(self, validated_data):
        schedules_data = validated_data.pop("working_schedules", [])
        doctor = Doctor.objects.create(**validated_data)
        for schedule in schedules_data:
            WorkingSchedule.objects.create(doctor=doctor, **schedule)
        return doctor

    def update(self, instance, validated_data):
        schedules_data = validated_data.pop("working_schedules", None)
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()

        if schedules_data is not None:
            instance.working_schedules.all().delete()
            for schedule in schedules_data:
                WorkingSchedule.objects.create(doctor=instance, **schedule)
        return instance

