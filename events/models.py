from django.db import models

# Create your models here.

from django.db import models
from scooters.models import Kickboard


class Event(models.Model):
    EVENT_TYPES = (
        ('helmet', '헬멧 미착용'),
        ('multi', '다인 탑승'),
        ('fall', '킥보드 쓰러짐'),
        ('parking', '주차 위반'),
        ('battery', '배터리 부족'),
    )

    kickboard = models.ForeignKey(Kickboard, on_delete=models.CASCADE)
    event_type = models.CharField(max_length=30, choices=EVENT_TYPES)

    message = models.CharField(max_length=255)
    detail = models.TextField(blank=True, default="")
    timestamp = models.DateTimeField(auto_now_add=True)

    is_resolved = models.BooleanField(default=False)

    def __str__(self):
        return f"{self.event_type} - {self.kickboard_id}"
