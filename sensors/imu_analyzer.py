from datetime import timedelta
from django.utils import timezone
from sensors.models import IMUSensorData, DrivingEvent

# 임계값 (발표용으로 충분)
ACCEL_THRESHOLD = 3.0      # m/s²
BRAKE_THRESHOLD = -3.0
GYRO_THRESHOLD = 2.5       # rad/s


def analyze_recent_imu(kickboard, window_seconds=5):
    """
    최근 IMU 데이터를 보고 주행 이벤트 생성
    """
    now = timezone.now()
    since = now - timedelta(seconds=window_seconds)

    qs = IMUSensorData.objects.filter(
        kickboard=kickboard,
        timestamp__gte=since
    )

    hard_accel = 0
    hard_brake = 0
    sharp_turn = 0

    for imu in qs:
        if imu.ax >= ACCEL_THRESHOLD:
            hard_accel += 1
        if imu.ax <= BRAKE_THRESHOLD:
            hard_brake += 1
        if abs(imu.gz) >= GYRO_THRESHOLD:
            sharp_turn += 1

    # 개별 이벤트
    if hard_accel >= 2:
        DrivingEvent.objects.create(
            kickboard=kickboard,
            event_type="hard_accel",
            severity="medium",
            detail=f"급가속 {hard_accel}회"
        )

    if hard_brake >= 2:
        DrivingEvent.objects.create(
            kickboard=kickboard,
            event_type="hard_brake",
            severity="medium",
            detail=f"급정거 {hard_brake}회"
        )

    if sharp_turn >= 2:
        DrivingEvent.objects.create(
            kickboard=kickboard,
            event_type="sharp_turn",
            severity="medium",
            detail=f"급회전 {sharp_turn}회"
        )

    # 난폭운전 종합 판단
    if hard_accel + hard_brake + sharp_turn >= 5:
        DrivingEvent.objects.create(
            kickboard=kickboard,
            event_type="reckless",
            severity="high",
            detail=(
                f"급가속 {hard_accel}, "
                f"급정거 {hard_brake}, "
                f"급회전 {sharp_turn}"
            )
        )
