from rest_framework import serializers
from .models import Kickboard


class KickboardSerializer(serializers.ModelSerializer):
    class Meta:
        model = Kickboard
        fields = '__all__'


