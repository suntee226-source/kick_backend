# violations/services.py
from django.utils import timezone
from violations.models import Alert
from rides.models import RideSession

# 🔒 위반 제외 이벤트 (상태/운영용)
EXCLUDED_EVENT_TYPES = {
    'battery',
}

def create_alert_from_event(event):
    """
    Event를 입력으로 받아
    정책에 해당하면 Alert를 생성한다.
    """

    # 1️⃣ 위반 제외 이벤트
    if event.event_type in EXCLUDED_EVENT_TYPES:
        return None

    # 2️⃣ 현재 진행 중인 Ride 찾기
    ride = RideSession.objects.filter(
        kickboard=event.kickboard,
        is_active=True
    ).first()

    if not ride:
        return None

    # 3️⃣ 위반 규칙 정의
    if event.event_type == 'helmet':
        return Alert.objects.create(
            event=event,
            ride=ride,
            alert_type='helmet',
            alert_time=timezone.now(),
            ai_raw_data=event.detail or {}
        )

    if event.event_type == 'dual':
        return Alert.objects.create(
            event=event,
            ride=ride,
            alert_type='dual',
            alert_time=timezone.now(),
            ai_raw_data=event.detail or {}
        )

    if event.event_type == 'reckless':
        return Alert.objects.create(
            event=event,
            ride=ride,
            alert_type='reckless',
            alert_time=timezone.now(),
            ai_raw_data=event.detail or {}
        )

    if event.event_type == 'fallen':
        return Alert.objects.create(
            event=event,
            ride=ride,
            alert_type='fallen',
            alert_time=timezone.now(),
            ai_raw_data=event.detail or {}
        )

    # 4️⃣ 정책 미해당
    return None
