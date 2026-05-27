from django.db import models
from users.models import User
import math

class Kickboard(models.Model):
    kickboard_id = models.CharField(max_length=50, unique=True)

    STATUS_CHOICES = (
        ('idle', '대기중'),
        ('running', '운행중'),
        ('repair', '수리중'),
    )

    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='idle')
    battery_level = models.IntegerField(default=100)

    latitude = models.FloatField(null=True, blank=True)
    longitude = models.FloatField(null=True, blank=True)

    def __str__(self):
        return self.kickboard_id


class ParkingZone(models.Model):
    ZONE_TYPE_CHOICES = (
        ('parking', '반납 가능 구역'),
        ('no_parking', '반납 금지 구역'),
    )

    name       = models.CharField(max_length=100)
    latitude   = models.FloatField()
    longitude  = models.FloatField()
    radius     = models.FloatField(default=100)
    zone_type  = models.CharField(
        max_length=20,
        choices=ZONE_TYPE_CHOICES,
        default='parking'
    )
    is_active  = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'parking_zones'

    def __str__(self):
        return f"{self.name} ({self.get_zone_type_display()}, 반경 {self.radius}m)"

    def contains(self, lat, lng):
        """Haversine 공식으로 좌표가 구역 안인지 확인"""
        R = 6371000
        lat1 = math.radians(self.latitude)
        lat2 = math.radians(lat)
        d_lat = math.radians(lat - self.latitude)
        d_lng = math.radians(lng - self.longitude)

        a = (math.sin(d_lat / 2) ** 2
             + math.cos(lat1) * math.cos(lat2)
             * math.sin(d_lng / 2) ** 2)
        distance = R * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))

        return distance <= self.radius


class Scooter(models.Model):
    test_field = models.IntegerField(default=0)