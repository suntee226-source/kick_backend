from django.db import models

# Create your models here.

from django.db import models
from scooters.models import Kickboard


class IMUSensorData(models.Model):
    id = models.BigAutoField(primary_key=True)

    kickboard = models.ForeignKey(Kickboard, on_delete=models.CASCADE)

    ax = models.FloatField()
    ay = models.FloatField()
    az = models.FloatField()
    gx = models.FloatField()
    gy = models.FloatField()
    gz = models.FloatField()

    timestamp = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"IMU {self.id} ({self.timestamp})"

# sensors/models.py
class HelmetDetection(models.Model):
    kickboard = models.ForeignKey(Kickboard, on_delete=models.CASCADE)
    detected_label = models.CharField(max_length=20, default="no_wear")
    confidence = models.FloatField(default=0.0)
    detected_at = models.DateTimeField(auto_now_add=True)




    
class PressureSensorData(models.Model):
    id = models.BigAutoField(primary_key=True)
    kickboard = models.ForeignKey(Kickboard, on_delete=models.CASCADE)
    pressure_value = models.FloatField()
    timestamp = models.DateTimeField()

    def __str__(self):
        return f"Pressure {self.id} ({self.timestamp})"


class ObstacleDetection(models.Model):
    id = models.BigAutoField(primary_key=True)
    kickboard = models.ForeignKey(Kickboard, on_delete=models.CASCADE)
    obstacle_type = models.CharField(max_length=50, blank=True, default="")
    confidence = models.FloatField(null=True, blank=True)
    timestamp = models.DateTimeField()

    def __str__(self):
        return f"Obstacle {self.id} ({self.timestamp})"    
    
class ViolationEvent(models.Model):
    EVENT_TYPES = [
        ('helmet', '헬멧 미착용'),
        ('multi', '다중 탑승'),
    ]

    kickboard = models.ForeignKey(Kickboard, on_delete=models.CASCADE)
    event_type = models.CharField(max_length=20, choices=EVENT_TYPES)
    detail = models.CharField(max_length=255, null=True, blank=True)
    timestamp = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"[{self.event_type}] Kickboard {self.kickboard_id} @ {self.timestamp}"

class DrivingEvent(models.Model):
    EVENT_TYPES = [
        ("hard_accel", "급가속"),
        ("hard_brake", "급정거"),
        ("sharp_turn", "급회전"),
        ("reckless", "난폭운전"),
    ]

    kickboard = models.ForeignKey(Kickboard, on_delete=models.CASCADE)
    event_type = models.CharField(max_length=20, choices=EVENT_TYPES)
    severity = models.CharField(
        max_length=10,
        choices=[("low", "낮음"), ("medium", "중간"), ("high", "높음")],
        default="medium"
    )
    detected_at = models.DateTimeField(auto_now_add=True)
    detail = models.CharField(max_length=255, blank=True)

    def __str__(self):
        return f"{self.event_type} @ {self.detected_at}"
