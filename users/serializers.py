# users/serializers.py

from rest_framework import serializers
from .models import User


class UserSerializer(serializers.ModelSerializer):
    """
    사용자 정보 Serializer
    """
    role_display = serializers.CharField(source='get_role_display', read_only=True)
    can_ride = serializers.SerializerMethodField()
    
    class Meta:
        model = User
        fields = [
            'user_id',
            'email',
            'name',
            'phone_number',
            'role',
            'role_display',
            'is_license_verified',
            'can_ride'
        ]
        read_only_fields = ['user_id']
    
    def get_can_ride(self, obj):
        return obj.can_ride_scooter()


class SignupSerializer(serializers.Serializer):
    """
    회원가입용 Serializer
    """
    email = serializers.EmailField(required=True)
    password = serializers.CharField(required=True, write_only=True, min_length=4)
    name = serializers.CharField(required=True, max_length=20)
    phone_number = serializers.CharField(required=True, max_length=11)
    role = serializers.ChoiceField(choices=['admin', 'rider'], default='rider')


class LoginSerializer(serializers.Serializer):
    """
    로그인용 Serializer
    """
    email = serializers.EmailField(required=True)
    password = serializers.CharField(required=True, write_only=True)


class LicenseVerifySerializer(serializers.Serializer):
    """
    면허 인증용 Serializer
    """
    license_number = serializers.CharField(required=True, max_length=20)