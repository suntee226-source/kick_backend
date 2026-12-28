from django.db import models
from users.models import User
from scooters.models import Kickboard

class RideSession(models.Model):
    ride_id = models.BigAutoField(primary_key=True)

    user = models.ForeignKey(User, on_delete=models.CASCADE)
    kickboard = models.ForeignKey(Kickboard, on_delete=models.CASCADE)

    start_time = models.DateTimeField()
    end_time = models.DateTimeField(null=True, blank=True)

    start_lat = models.FloatField()
    start_lng = models.FloatField()
    end_lat = models.FloatField(null=True, blank=True)
    end_lng = models.FloatField(null=True, blank=True)

    total_distance = models.DecimalField(
        max_digits=8, decimal_places=2, null=True, blank=True
    )

    # 🔥 추가
    fare = models.IntegerField(default=0, help_text='요금 (원)')

    is_active = models.BooleanField(default=True)