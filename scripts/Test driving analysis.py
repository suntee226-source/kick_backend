# test_driving_analysis.py
"""
주행 패턴 분석 테스트 스크립트
Django shell에서 실행하거나 manage.py runscript로 실행
"""

import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from scooters.models import Kickboard
from sensors.models import IMUSensorData, DrivingEvent
from sensors.analysis import (
    analyze_driving_pattern,
    analyze_imu_data,
    calculate_danger_score
)
from django.utils import timezone
from datetime import timedelta
import random


def create_test_data():
    """
    테스트용 IMU 데이터 생성
    """
    print("=" * 60)
    print("📊 테스트 데이터 생성 중...")
    print("=" * 60)
    
    # 킥보드 가져오기 또는 생성
    kickboard, created = Kickboard.objects.get_or_create(
        kickboard_id="KB001",
        defaults={
            "battery_level": 80,
            "status": "available"
        }
    )
    
    if created:
        print(f"✅ 킥보드 생성: {kickboard.kickboard_id}")
    else:
        print(f"✅ 기존 킥보드 사용: {kickboard.kickboard_id}")
    
    # 기존 데이터 삭제
    IMUSensorData.objects.filter(kickboard=kickboard).delete()
    DrivingEvent.objects.filter(kickboard=kickboard).delete()
    
    # 정상 주행 데이터 (20개)
    print("\n🟢 정상 주행 데이터 생성 중...")
    for i in range(20):
        IMUSensorData.objects.create(
            kickboard=kickboard,
            ax=random.uniform(-1.0, 1.0),  # 정상 가속도
            ay=random.uniform(-0.5, 0.5),
            az=random.uniform(9.0, 10.0),  # 정상 중력
            gx=random.uniform(-0.5, 0.5),
            gy=random.uniform(-0.5, 0.5),  # 정상 회전
            gz=random.uniform(-0.5, 0.5),
            timestamp=timezone.now() - timedelta(seconds=50-i)
        )
    
    # 급가속 데이터 (5개)
    print("🟡 급가속 데이터 생성 중...")
    for i in range(5):
        IMUSensorData.objects.create(
            kickboard=kickboard,
            ax=random.uniform(3.0, 5.0),  # 급가속!
            ay=random.uniform(-0.5, 0.5),
            az=random.uniform(9.0, 10.0),
            gx=random.uniform(-0.5, 0.5),
            gy=random.uniform(-0.5, 0.5),
            gz=random.uniform(-0.5, 0.5),
            timestamp=timezone.now() - timedelta(seconds=30-i)
        )
    
    # 급제동 데이터 (4개)
    print("🟡 급제동 데이터 생성 중...")
    for i in range(4):
        IMUSensorData.objects.create(
            kickboard=kickboard,
            ax=random.uniform(-4.0, -3.0),  # 급제동!
            ay=random.uniform(-0.5, 0.5),
            az=random.uniform(9.0, 10.0),
            gx=random.uniform(-0.5, 0.5),
            gy=random.uniform(-0.5, 0.5),
            gz=random.uniform(-0.5, 0.5),
            timestamp=timezone.now() - timedelta(seconds=20-i)
        )
    
    # 급회전 데이터 (3개)
    print("🟡 급회전 데이터 생성 중...")
    for i in range(3):
        IMUSensorData.objects.create(
            kickboard=kickboard,
            ax=random.uniform(-1.0, 1.0),
            ay=random.uniform(-0.5, 0.5),
            az=random.uniform(9.0, 10.0),
            gx=random.uniform(-0.5, 0.5),
            gy=random.uniform(2.5, 4.0),  # 급회전!
            gz=random.uniform(-0.5, 0.5),
            timestamp=timezone.now() - timedelta(seconds=10-i)
        )
    
    total_created = IMUSensorData.objects.filter(kickboard=kickboard).count()
    print(f"\n✅ 총 {total_created}개의 IMU 데이터 생성 완료")
    
    return kickboard


def test_analysis():
    """
    주행 패턴 분석 테스트
    """
    print("\n" + "=" * 60)
    print("🔍 주행 패턴 분석 테스트")
    print("=" * 60)
    
    kickboard = Kickboard.objects.get(kickboard_id="KB001")
    
    # 1. 최근 주행 분석
    print("\n[1] 최근 주행 분석 (30초 윈도우)")
    result = analyze_driving_pattern(kickboard, window_seconds=30)
    
    if result:
        print(f"  📊 총 샘플: {result['total_samples']}개")
        print(f"  ⚠️ 급가속: {result['hard_accel']}회")
        print(f"  ⚠️ 급제동: {result['hard_brake']}회")
        print(f"  ⚠️ 급회전: {result['sharp_turn']}회")
        print(f"  🚨 총 위반: {result['total_violations']}회")
        print(f"  📝 생성된 이벤트: {result['events_created']}개")
    else:
        print("  ℹ️ 분석할 데이터가 없습니다")
    
    # 2. 전체 통계
    print("\n[2] 전체 주행 통계")
    imu_qs = IMUSensorData.objects.filter(kickboard=kickboard)
    stats = analyze_imu_data(imu_qs)
    print(f"  📊 총 샘플: {stats['total_samples']}개")
    print(f"  ⚠️ 급가속: {stats['hard_accel_count']}회")
    print(f"  ⚠️ 급제동: {stats['hard_brake_count']}회")
    print(f"  ⚠️ 급회전: {stats['hard_turn_count']}회")
    
    # 3. 위험 점수
    print("\n[3] 위험 점수 계산")
    danger_score = calculate_danger_score(kickboard)
    print(f"  🎯 위험 점수: {danger_score}/100")
    
    if danger_score < 30:
        print(f"  ✅ 평가: 안전 운전")
    elif danger_score < 60:
        print(f"  ⚠️ 평가: 주의 필요")
    else:
        print(f"  🚨 평가: 위험 운전")
    
    # 4. 생성된 이벤트 확인
    print("\n[4] 생성된 주행 이벤트")
    events = DrivingEvent.objects.filter(kickboard=kickboard).order_by('-detected_at')
    
    if events.count() == 0:
        print("  ℹ️ 생성된 이벤트가 없습니다")
    else:
        for event in events:
            print(f"  🚨 [{event.get_event_type_display()}] {event.severity} - {event.detail}")
            print(f"     시간: {event.detected_at}")


def main():
    """
    메인 실행 함수
    """
    print("\n" + "🚀" * 30)
    print("주행 패턴 분석 테스트 시작")
    print("🚀" * 30 + "\n")
    
    # 1. 테스트 데이터 생성
    kickboard = create_test_data()
    
    # 2. 분석 실행
    test_analysis()
    
    print("\n" + "=" * 60)
    print("✅ 테스트 완료!")
    print("=" * 60)
    
    print("\n📌 다음 단계:")
    print("1. API 테스트: GET /api/sensors/driving-stats/?kickboard_id=KB001")
    print("2. 이벤트 조회: GET /api/sensors/driving-events/")
    print("3. 수동 분석: POST /api/sensors/trigger-analysis/ {\"kickboard_id\": \"KB001\"}")


if __name__ == "__main__":
    main()