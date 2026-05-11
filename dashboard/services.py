# dashboard/services.py
from scooters.models import Kickboard
from violations.models import Alert, Penalty
from sensors.models import HelmetDetection, IMUSensorData
from rides.models import RideSession  
from django.utils import timezone
from datetime import timedelta
from django.db import models
from sensors.models import DrivingEvent


LOW_BATTERY_THRESHOLD = 20
EMERGENCY_LOW_RATIO = 0.30


def collect_operation_summary():
    
    
    
    # ============= 킥보드 기본 정보 =============
    total = Kickboard.objects.count()
    running = Kickboard.objects.filter(status="running").count()
    idle = Kickboard.objects.filter(status="idle").count()
    battery_low = Kickboard.objects.filter(
        battery_level__lt=LOW_BATTERY_THRESHOLD
    ).count()

    # ============= 위반 정보 =============
    # 최근 24시간 기준
    yesterday = timezone.now() - timedelta(days=1)
    
    # Alert 테이블에서 위반 유형별 집계
    helmet_violations = Alert.objects.filter(
        alert_type="helmet",
        alert_time__gte=yesterday
    ).count()
    
    dual_violations = Alert.objects.filter(
        alert_type="dual",
        alert_time__gte=yesterday
    ).count()
    
    fallen_violations = Alert.objects.filter(
        alert_type="fallen",
        alert_time__gte=yesterday
    ).count()
    
    reckless_violations = DrivingEvent.objects.filter(
    event_type="reckless",
    detected_at__gte=yesterday
    ).count()

    
    total_violations = helmet_violations + dual_violations + fallen_violations + reckless_violations
    
    # 가장 많은 위반 유형
    violation_types = {
        "helmet": helmet_violations,
        "dual": dual_violations,
        "fallen": fallen_violations,
        "reckless": reckless_violations
    }
    most_common_violation = max(violation_types, key=violation_types.get) if total_violations > 0 else None
    
    # 미해결 경고
    active_alerts = Alert.objects.filter(handled=False).count()
    
    # 미납 벌금
    unpaid_penalties = Penalty.objects.filter(is_paid=False).count()
    total_unpaid_amount = Penalty.objects.filter(is_paid=False).aggregate(
        total=models.Sum('amount')
    )['total'] or 0

    # ============= 센서 데이터 =============
    # 최근 헬멧 미착용 감지
    recent_helmet_detections = HelmetDetection.objects.filter(
        detected_label="no_wear",
        detected_at__gte=yesterday
    ).count()
    
    # 최근 IMU 이상 감지 (넘어짐)
    recent_fall_detections = IMUSensorData.objects.filter(
        timestamp__gte=yesterday
    ).count()

    # ============= 탑승 정보 =============
    # 진행 중인 탑승 (✅ is_active 사용)
    active_rides = RideSession.objects.filter(is_active=True).count()
    
    # 오늘 완료된 탑승
    today = timezone.now().date()
    completed_rides_today = RideSession.objects.filter(
        is_active=False,
        end_time__date=today
    ).count()
    
    # 평균 탑승 시간 (분)
    from django.db.models import F, Avg, ExpressionWrapper, fields
    
    avg_ride_duration = RideSession.objects.filter(
        is_active=False,
        end_time__isnull=False,
        end_time__gte=yesterday
    ).annotate(
        duration=ExpressionWrapper(
            F('end_time') - F('start_time'),
            output_field=fields.DurationField()
        )
    ).aggregate(avg_duration=Avg('duration'))['avg_duration']
    
    avg_ride_minutes = int(avg_ride_duration.total_seconds() / 60) if avg_ride_duration else 0

    # ============= 긴급도 판단 =============
    urgent = []
    status = "normal"

    # 1) 데이터 없음
    if total == 0:
        status = "emergency"
        urgent.append("등록된 킥보드 데이터가 없습니다.")
        return _build_response(
            total, running, idle, battery_low,
            total_violations, helmet_violations, dual_violations, fallen_violations, reckless_violations,
            most_common_violation, active_alerts, unpaid_penalties, total_unpaid_amount,
            recent_helmet_detections, recent_fall_detections,
            active_rides, completed_rides_today, avg_ride_minutes,
            urgent, status
        )

    # 2) 배터리 부족
    if battery_low > 0:
        status = "warning"
        urgent.append(f"배터리 부족({LOW_BATTERY_THRESHOLD}% 미만) 킥보드 {battery_low}대 점검 필요.")

    # 3) 배터리 부족 비율 과다
    low_ratio = battery_low / total
    if low_ratio >= EMERGENCY_LOW_RATIO:
        status = "emergency"
        urgent.insert(0, f"배터리 부족 비율 {low_ratio:.0%}로 높음. 우선 조치 필요.")

    # 4) 위반 건수 많음
    if total_violations > 10:
        status = "warning"
        urgent.append(f"최근 24시간 위반 건수 {total_violations}건으로 높음.")

    # 5) 미해결 경고 많음
    if active_alerts > 5:
        status = "warning"
        urgent.append(f"미해결 경고 {active_alerts}건 처리 필요.")

    return _build_response(
        total, running, idle, battery_low,
        total_violations, helmet_violations, dual_violations, fallen_violations, reckless_violations,
        most_common_violation, active_alerts, unpaid_penalties, total_unpaid_amount,
        recent_helmet_detections, recent_fall_detections,
        active_rides, completed_rides_today, avg_ride_minutes,
        urgent, status
    )


def _build_response(
    total, running, idle, battery_low,
    total_violations, helmet_violations, dual_violations, fallen_violations, reckless_violations,
    most_common_violation, active_alerts, unpaid_penalties, total_unpaid_amount,
    recent_helmet_detections, recent_fall_detections,
    active_rides, completed_rides_today, avg_ride_minutes,
    urgent, status
):
    """응답 데이터 구성"""
    return {
        # 킥보드 기본
        "total": total,
        "running": running,
        "idle": idle,
        "battery_low": battery_low,
        
        # 위반 정보
        "total_violations": total_violations,
        "helmet_violations": helmet_violations,
        "dual_violations": dual_violations,
        "fallen_violations": fallen_violations,
        "reckless_violations": reckless_violations,
        "most_common_violation": most_common_violation,
        "active_alerts": active_alerts,
        "unpaid_penalties": unpaid_penalties,
        "total_unpaid_amount": total_unpaid_amount,
        
        # 센서 정보
        "recent_helmet_detections": recent_helmet_detections,
        "recent_fall_detections": recent_fall_detections,
        
        # 탑승 정보
        "active_rides": active_rides,
        "completed_rides_today": completed_rides_today,
        "avg_ride_minutes": avg_ride_minutes,
        
        # 상태
        "urgent": urgent,
        "status": status,
    }