from datetime import timedelta
from django.utils import timezone

from sensors.models import IMUSensorData, HelmetDetection, DrivingEvent


# ============================================================
#  IMU 주행 패턴 통계 분석
# ============================================================

def analyze_imu_data(imu_qs):
    """
    IMU 센서 데이터를 기반으로
    급가속 / 급제동 / 급회전 / 쓰러짐 의심 횟수 계산
    """

    HARD_ACCEL_THRESHOLD = 2.5
    HARD_BRAKE_THRESHOLD = -2.5
    HARD_TURN_THRESHOLD = 2.0
    FALL_Z_THRESHOLD = 0.5

    hard_accel = 0
    hard_brake = 0
    hard_turn = 0
    fall_suspect = 0

    for imu in imu_qs:
        # 급가속 / 급제동
        if imu.ax is not None:
            if imu.ax >= HARD_ACCEL_THRESHOLD:
                hard_accel += 1
            elif imu.ax <= HARD_BRAKE_THRESHOLD:
                hard_brake += 1

        # 급회전 (자이로 y축 기준 예시)
        if imu.gy is not None and abs(imu.gy) >= HARD_TURN_THRESHOLD:
            hard_turn += 1

        # 쓰러짐 의심 (z축 중력 붕괴)
        if imu.az is not None and imu.az <= FALL_Z_THRESHOLD:
            fall_suspect += 1

    return {
        "total_samples": imu_qs.count(),
        "hard_accel_count": hard_accel,
        "hard_brake_count": hard_brake,
        "hard_turn_count": hard_turn,
        "fall_suspect_count": fall_suspect,
    }


# ============================================================
#  헬멧 착용 통계 분석
# ============================================================

def analyze_helmet_data(helmet_qs):
    """
    헬멧 착용 / 미착용 비율 계산
    """

    total = helmet_qs.count()
    wear_count = helmet_qs.filter(helmet_status="wear").count()
    no_wear_count = helmet_qs.filter(helmet_status="no_wear").count()

    no_wear_rate = round((no_wear_count / total) * 100, 2) if total > 0 else 0.0

    return {
        "total_records": total,
        "wear_count": wear_count,
        "no_wear_count": no_wear_count,
        "no_wear_rate": no_wear_rate,
    }


# ============================================================
#  관리자 대시보드용 통합 데이터 생성 (시간 필터 제거 버전)
# ============================================================

def build_dashboard_data(limit=10):
    """
    관리자 대시보드에 필요한 데이터 종합
    ※ 테스트 편의상 시간 필터 제거
    """

    # ❗ 시간 필터 제거 (방법 1)
    imu_qs = IMUSensorData.objects.all().order_by("-timestamp")
    helmet_qs = HelmetDetection.objects.all().order_by("-timestamp")

    imu_stats = analyze_imu_data(imu_qs)
    helmet_stats = analyze_helmet_data(helmet_qs)

    recent_imu = [
        {
            "kickboard_id": imu.kickboard.kickboard_id,
            "ax": imu.ax,
            "ay": imu.ay,
            "az": imu.az,
            "gx": imu.gx,
            "gy": imu.gy,
            "gz": imu.gz,
            "timestamp": imu.timestamp,
        }
        for imu in imu_qs[:limit]
    ]

    recent_helmet = [
        {
            "kickboard_id": h.kickboard.kickboard_id,
            "status": h.helmet_status,
            "timestamp": h.timestamp,
        }
        for h in helmet_qs[:limit]
    ]

    return {
        "imu_stats": imu_stats,
        "helmet_stats": helmet_stats,
        "recent_imu": recent_imu,
        "recent_helmet": recent_helmet,
        "time_window_minutes": None,  # 시간 제한 없음
    }


# ============================================================
#  🔥 주행 패턴 실시간 분석 (이벤트 생성)
# ============================================================

def analyze_driving_pattern(kickboard, window_seconds=30):
    """
    최근 N초간의 IMU 데이터를 분석해서
    위험 운전 패턴을 감지하고 DrivingEvent 자동 생성
    
    Args:
        kickboard: Kickboard 객체
        window_seconds: 분석할 시간 윈도우 (초)
    
    Returns:
        분석 결과 딕셔너리
    """
    now = timezone.now()
    since = now - timedelta(seconds=window_seconds)
    
    # 최근 데이터 조회
    imu_qs = IMUSensorData.objects.filter(
        kickboard=kickboard,
        timestamp__gte=since
    ).order_by('timestamp')
    
    if imu_qs.count() == 0:
        return None
    
    # 임계값 설정
    ACCEL_THRESHOLD = 2.5
    BRAKE_THRESHOLD = -2.5
    GYRO_THRESHOLD = 2.0
    
    # 카운트
    hard_accel = 0
    hard_brake = 0
    sharp_turn = 0
    
    for imu in imu_qs:
        if imu.ax >= ACCEL_THRESHOLD:
            hard_accel += 1
        if imu.ax <= BRAKE_THRESHOLD:
            hard_brake += 1
        if abs(imu.gy) >= GYRO_THRESHOLD:
            sharp_turn += 1
    
    # 이벤트 생성
    events_created = []
    
    # 급가속
    if hard_accel >= 3:
        event = DrivingEvent.objects.create(
            kickboard=kickboard,
            event_type="hard_accel",
            severity="medium",
            detail=f"급가속 {hard_accel}회 감지"
        )
        events_created.append(event)
        print(f"⚠️ [급가속] {kickboard.kickboard_id}: {hard_accel}회")
    
    # 급제동
    if hard_brake >= 3:
        event = DrivingEvent.objects.create(
            kickboard=kickboard,
            event_type="hard_brake",
            severity="medium",
            detail=f"급제동 {hard_brake}회 감지"
        )
        events_created.append(event)
        print(f"⚠️ [급제동] {kickboard.kickboard_id}: {hard_brake}회")
    
    # 급회전
    if sharp_turn >= 3:
        event = DrivingEvent.objects.create(
            kickboard=kickboard,
            event_type="sharp_turn",
            severity="medium",
            detail=f"급회전 {sharp_turn}회 감지"
        )
        events_created.append(event)
        print(f"⚠️ [급회전] {kickboard.kickboard_id}: {sharp_turn}회")
    
    # 난폭운전 종합 판단
    total_violations = hard_accel + hard_brake + sharp_turn
    if total_violations >= 5:
        event = DrivingEvent.objects.create(
            kickboard=kickboard,
            event_type="reckless",
            severity="high",
            detail=f"난폭운전 (급가속:{hard_accel}, 급제동:{hard_brake}, 급회전:{sharp_turn})"
        )
        events_created.append(event)
        print(f"🚨 [난폭운전] {kickboard.kickboard_id}: 총 {total_violations}회 위반")
    
    return {
        "total_samples": imu_qs.count(),
        "hard_accel": hard_accel,
        "hard_brake": hard_brake,
        "sharp_turn": sharp_turn,
        "total_violations": total_violations,
        "is_reckless": total_violations >= 5,
        "events_created": len(events_created),
        "window_seconds": window_seconds
    }


# ============================================================
#  🔥 킥보드별 위험도 점수 계산
# ============================================================

def calculate_danger_score(kickboard):
    """
    킥보드의 위험 점수 계산 (0-100)
    """
    # 최근 1시간 데이터
    one_hour_ago = timezone.now() - timedelta(hours=1)
    recent_imu = IMUSensorData.objects.filter(
        kickboard=kickboard,
        timestamp__gte=one_hour_ago
    )
    
    if recent_imu.count() == 0:
        return 0
    
    stats = analyze_imu_data(recent_imu)
    
    # 위험 점수 계산 (가중치)
    danger_score = (
        stats['hard_accel_count'] * 3 +
        stats['hard_brake_count'] * 4 +
        stats['hard_turn_count'] * 2 +
        stats['fall_suspect_count'] * 10
    )
    
    # 0-100 범위로 제한
    return min(danger_score, 100)