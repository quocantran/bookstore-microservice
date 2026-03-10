from rest_framework import serializers
from django.contrib.auth.hashers import make_password, check_password
from .models import Staff


class StaffSerializer(serializers.ModelSerializer):
    """Serializer for Staff model (read operations)."""
    
    class Meta:
        model = Staff
        fields = ['id', 'name', 'email', 'role', 'is_active', 'created_at']
        read_only_fields = ['id', 'created_at']


class StaffCreateSerializer(serializers.ModelSerializer):
    """Serializer for creating Staff (includes password)."""
    
    password = serializers.CharField(write_only=True, min_length=6)
    
    class Meta:
        model = Staff
        fields = ['id', 'name', 'email', 'password', 'role', 'is_active', 'created_at']
        read_only_fields = ['id', 'created_at']
    
    def create(self, validated_data):
        """Hash password before saving."""
        validated_data['password'] = make_password(validated_data['password'])
        return super().create(validated_data)
    
    def update(self, instance, validated_data):
        """Hash password if provided during update."""
        if 'password' in validated_data:
            validated_data['password'] = make_password(validated_data['password'])
        return super().update(instance, validated_data)


class LoginSerializer(serializers.Serializer):
    """Serializer for staff login."""
    
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True)
    
    def validate(self, data):
        """Validate login credentials."""
        email = data.get('email')
        password = data.get('password')
        
        try:
            staff = Staff.objects.get(email=email)
        except Staff.DoesNotExist:
            raise serializers.ValidationError({'email': 'Staff with this email does not exist.'})
        
        if not staff.is_active:
            raise serializers.ValidationError({'email': 'This staff account is deactivated.'})
        
        if not check_password(password, staff.password):
            raise serializers.ValidationError({'password': 'Invalid password.'})
        
        data['staff'] = staff
        return data
