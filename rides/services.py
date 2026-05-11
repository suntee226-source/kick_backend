from django.utils import timezone
from rides.models import RideSession


def start_ride_session(user, kickboard, lat, lng):
    if not user.can_ride_scooter():
        raise PermissionError("면허 인증이 완료되지 않은 사용자입니다.")

    if kickboard.status != "idle":
        raise RuntimeError("현재 이용할 수 없는 킥보드입니다.")

    ride = RideSession.objects.create(
        user=user,
        kickboard=kickboard,
        start_time=timezone.now(),
        start_lat=lat,
        start_lng=lng,
        is_active=True,
    )

    kickboard.status = "running"
    kickboard.save()

    return ride


def end_ride_session(ride, lat, lng, distance):
    if not ride.is_active:
        raise RuntimeError("이미 종료된 주행입니다.")

    ride.end_time = timezone.now()
    ride.end_lat = lat
    ride.end_lng = lng
    ride.total_distance = distance
    ride.is_active = False
    ride.save()

    kickboard = ride.kickboard
    kickboard.status = "idle"
    kickboard.save()

    return ride
