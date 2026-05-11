from django.db import models
from rides.models import RideSession
from users.models import User
from scooters.models import Kickboard

class Alert(models.Model):
    alert_id = models.BigAutoField(primary_key=True)

    ride = models.ForeignKey(
        RideSession,
        on_delete=models.CASCADE,
        null=True,
        blank=True
    )
    kickboard = models.ForeignKey(
        Kickboard,
        on_delete=models.CASCADE,
        null=True,
        blank=True
    )
    alert_time = models.DateTimeField(auto_now_add=True)

    ALERT_TYPE = (
        ('helmet', '헬멧 미착용'),
        ('dual', '동승자 탑승'),
        ('reckless', '난폭 운전'),
        ('fallen', '넘어짐'),
        ('battery', '배터리 부족'),
        ('parking', '주차 위반'),
    )
    alert_type = models.CharField(max_length=20, choices=ALERT_TYPE)

    handled = models.BooleanField(default=False)
    ai_raw_data = models.JSONField(null=True, blank=True)

    def __str__(self):
        return f"{self.alert_type} ({self.alert_id})"


class Penalty(models.Model):
    penalty_id = models.BigAutoField(primary_key=True)

    alert = models.ForeignKey(Alert, on_delete=models.CASCADE)
    user = models.ForeignKey(User, on_delete=models.CASCADE)

    PENALTY_TYPE = (
        ('warning', '경고'),
        ('fine', '벌금'),
    )
    type = models.CharField(max_length=20, choices=PENALTY_TYPE)

    amount = models.IntegerField()
    time = models.DateTimeField()
    is_paid = models.BooleanField(default=False)

    def __str__(self):
        return f"Penalty {self.penalty_id}"
