from rest_framework import serializers
from .models import Alert, Penalty


class AlertSerializer(serializers.ModelSerializer):
    ride_id = serializers.IntegerField(source='ride.ride_id', read_only=True)
    
    class Meta:
        model = Alert
        fields = [
            'alert_id', 'ride', 'ride_id', 'alert_time', 
            'alert_type', 'handled', 'ai_raw_data'
        ]
        read_only_fields = ['alert_id']


class PenaltySerializer(serializers.ModelSerializer):
    user_name = serializers.CharField(source='user.name', read_only=True)
    alert_type = serializers.CharField(source='alert.alert_type', read_only=True)
    
    class Meta:
        model = Penalty
        fields = [
            'penalty_id', 'alert', 'alert_type', 'user', 'user_name',
            'type', 'amount', 'time', 'is_paid'
        ]
        read_only_fields = ['penalty_id']