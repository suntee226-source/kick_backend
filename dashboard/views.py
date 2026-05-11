from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status

from scooters.models import Kickboard
from violations.models import Alert
from rides.models import RideSession
from users.models import User

from django.db.models import Count


class DashboardSummaryAPI(APIView):
    """
    관리자 대시보드 상단 요약 카드
    """

    def get(self, request):
        return Response({
            "kickboards": {
                "total": Kickboard.objects.count(),
                "running": Kickboard.objects.filter(status="running").count(),
                "idle": Kickboard.objects.filter(status="idle").count(),
                "battery_low": Kickboard.objects.filter(
                    battery_level__lt=20
                ).count(),
            },
            "violations": {
                "helmet": Alert.objects.filter(alert_type="helmet").count(),
                "dual": Alert.objects.filter(alert_type="dual").count(),
                "fallen": Alert.objects.filter(alert_type="fallen").count(),
            }
        })



class AdminAlertFeedAPI(APIView):
    """
    관리자 벌점 속보
    """

    def get(self, request):
        alerts = (
            Alert.objects
            .select_related("ride__user")
            .order_by("-alert_time")[:20]
        )

        return Response([
            {
                "user_name": alert.ride.user.name if alert.ride else "알 수 없음",
                "violation_type": alert.alert_type,
                "violation_label": self._label(alert.alert_type),
                "points": self._points(alert.alert_type),
                "time": alert.alert_time.strftime("%Y-%m-%d %H:%M")
            }
            for alert in alerts
        ])

    def _label(self, t):
        return {
            "helmet": "헬멧 미착용",
            "dual": "2인 탑승",
            "fallen": "킥보드 쓰러짐",
            "reckless": "난폭 운전"
        }.get(t, "기타")

    def _points(self, t):
        return {
            "helmet": 5,
            "dual": 10,
            "fallen": 3,
            "reckless": 7
        }.get(t, 0)

class KickboardDetailAPI(APIView):
    """
    킥보드 개별 관리 페이지
    """

    def get(self, request, kickboard_id):
        kb = Kickboard.objects.get(kickboard_id=kickboard_id)

        ride = (
            RideSession.objects
            .filter(kickboard=kb, end_time__isnull=True)
            .select_related("user")
            .first()
        )

        violations = Alert.objects.filter(
            ride__kickboard=kb
        ).order_by("-alert_time")[:10]

        return Response({
            "kickboard_id": kb.kickboard_id,
            "status": kb.status,
            "battery_level": kb.battery_level,
            "latitude": kb.latitude,
            "longitude": kb.longitude,
            "current_user": ride.user.name if ride else None,
            "violations": [
                {
                    "type": v.alert_type,
                    "time": v.alert_time.strftime("%Y-%m-%d %H:%M"),
                    "handled": v.handled
                }
                for v in violations
            ]
        })
class UserPenaltyAPI(APIView):
    """
    사용자 벌점 확인 페이지
    """

    def get(self, request, user_id):
        alerts = Alert.objects.filter(
            ride__user_id=user_id
        ).order_by("-alert_time")

        history = []
        total = 0

        for a in alerts:
            points = self._points(a.alert_type)
            total += points

            history.append({
                "date": a.alert_time.strftime("%Y-%m-%d"),
                "violation": a.alert_type,
                "points": points
            })

        return Response({
            "total_points": total,
            "history": history
        })

    def _points(self, t):
        return {
            "helmet": 5,
            "dual": 10,
            "fallen": 3,
            "reckless": 7
        }.get(t, 0)
class LiveKickboardListAPI(APIView):
    """
    관리자 관제 - 킥보드 실시간 목록 (사용자 전화번호 포함)
    """

    def get(self, request):
        result = []

        kickboards = Kickboard.objects.all()

        for kb in kickboards:
            # 현재 운행 중인 세션 (end_time 이 없는 것)
            ride = (
                RideSession.objects
                .filter(kickboard=kb, end_time__isnull=True)
                .select_related("user")
                .first()
            )

            # 미처리 위반 존재 여부
            has_violation = Alert.objects.filter(
                ride__kickboard=kb,
                handled=False
            ).exists()

            result.append({
                "kickboard_id": kb.kickboard_id,
                "status": kb.status,
                "status_label": self._status_label(kb.status),
                "battery_level": kb.battery_level,
                "latitude": kb.latitude,
                "longitude": kb.longitude,
                "current_user": {
                    "name": ride.user.name,
                    "phone": ride.user.phone_number
                } if ride else None,
                "has_active_violation": has_violation
            })

        return Response(result)

    def _status_label(self, status):
        return {
            "running": "운행 중",
            "idle": "미사용",
            "repair": "수리 중"
        }.get(status, "알 수 없음")
    
class UserPenaltySummaryAPI(APIView):
    """
    사용자 누적 벌점 조회 API
    """

    def get(self, request, user_id):
        alerts = (
            Alert.objects
            .filter(ride__user_id=user_id)
            .order_by("-alert_time")
        )

        total_points = 0
        history = []

        for alert in alerts:
            points = self._penalty_point(alert.alert_type)
            total_points += points

            history.append({
                "date": alert.alert_time.strftime("%Y-%m-%d"),
                "violation_type": alert.alert_type,
                "violation_label": self._violation_label(alert.alert_type),
                "points": points
            })

        return Response({
            "user_id": user_id,
            "total_points": total_points,
            "history": history
        })

    def _violation_label(self, alert_type):
        return {
            "helmet": "헬멧 미착용",
            "dual": "2인 탑승",
            "fallen": "킥보드 쓰러짐",
            "reckless": "난폭 운전"
        }.get(alert_type, "기타")

    def _penalty_point(self, alert_type):
        return {
            "helmet": 5,
            "dual": 10,
            "fallen": 3,
            "reckless": 7
        }.get(alert_type, 0)
