from rest_framework import serializers
from .models import Event


class EventSerializer(serializers.ModelSerializer):
    kickboard_id = serializers.CharField(source='kickboard.kickboard_id', read_only=True)
    
    class Meta:
        model = Event
        fields = ['id', 'kickboard', 'kickboard_id', 'event_type', 'message', 'timestamp', 'is_resolved']
        read_only_fields = ['timestamp']