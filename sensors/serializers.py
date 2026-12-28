# sensors/serializers.py

from rest_framework import serializers
from .models import (
    IMUSensorData,
    HelmetDetection,
    PressureSensorData,
    ObstacleDetection,
)
from scooters.models import Kickboard


class IMUSensorDataSerializer(serializers.ModelSerializer):
    kickboard_id = serializers.CharField(write_only=True)

    class Meta:
        model = IMUSensorData
        fields = [
            "kickboard_id",
            "ax", "ay", "az",
            "gx", "gy", "gz",
            "timestamp",
        ]

    def create(self, validated_data):
        kickboard_id = validated_data.pop("kickboard_id")
        try:
            kickboard = Kickboard.objects.get(kickboard_id=kickboard_id)
        except Kickboard.DoesNotExist:
            raise serializers.ValidationError("존재하지 않는 킥보드입니다.")
        return IMUSensorData.objects.create(kickboard=kickboard, **validated_data)


class HelmetDetectionSerializer(serializers.ModelSerializer):
    class Meta:
        model = HelmetDetection
        fields = ("id", "kickboard", "detected_label", "confidence", "detected_at")
        read_only_fields = ("detected_at",)


class PressureSensorSerializer(serializers.ModelSerializer):
    class Meta:
        model = PressureSensorData
        fields = "__all__"


class ObstacleDetectionSerializer(serializers.ModelSerializer):
    class Meta:
        model = ObstacleDetection
        fields = "__all__"