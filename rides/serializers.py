from rest_framework import serializers
from .models import RideSession


class RideSessionSerializer(serializers.ModelSerializer):
    user_name = serializers.CharField(source='user.name', read_only=True)
    kickboard_id = serializers.CharField(source='kickboard.kickboard_id', read_only=True)
    
    class Meta:
        model = RideSession
        fields = [
            'ride_id', 'user', 'user_name', 'kickboard', 'kickboard_id',
            'start_time', 'end_time', 'start_lat', 'start_lng', 
            'end_lat', 'end_lng', 'total_distance', 'fare', 'is_active'
        ]
        read_only_fields = ['ride_id']