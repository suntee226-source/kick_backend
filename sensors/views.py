from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import AllowAny
from rest_framework import status
from threading import Thread

from scooters.models import Kickboard
from rides.models import RideSession
from violations.models import Alert
from .models import (
    IMUSensorData,
    HelmetDetection,
    PressureSensorData,
    ObstacleDetection,
    DrivingEvent,
)
from .serializers import (
    IMUSensorDataSerializer,
    HelmetDetectionSerializer,
    PressureSensorSerializer,
    ObstacleDetectionSerializer,
)
from .analysis import analyze_driving_pattern, calculate_danger_score, analyze_imu_data

# =========================
# TTS (옵션)
# =========================
try:
    import pyttsx3
    _TTS_AVAILABLE = True
except Exception:
    pyttsx3 = None
    _TTS_AVAILABLE = False


def trigger_buzzer(message="경고가 감지되었습니다."):
    if not _TTS_AVAILABLE:
        return

    def play_warning():
        try:
            engine = pyttsx3.init()
            engine.setProperty("rate", 150)
            engine.setProperty("volume", 1.0)
            engine.say(message)
            engine.runAndWait()
        except Exception:
            pass

    Thread(target=play_warning, daemon=True).start()


def create_alert(kickboard, alert_type, ai_raw_data=None):
    """
    위반 감지 시 Alert 생성 + 벌점 자동 합산
    """
    try:
        # 현재 진행중인 탑승 찾기
        ride = RideSession.objects.filter(
            kickboard=kickboard,
            is_active=True
        ).first()

        alert = Alert.objects.create(
            kickboard=kickboard,
            ride=ride,
            alert_type=alert_type,
            ai_raw_data=ai_raw_data or {},
        )

        # 벌점 자동 합산
        PENALTY_SCORES = {
            'helmet': 10,
            'dual': 20,
            'reckless': 7,
        }
        score = PENALTY_SCORES.get(alert_type, 0)
        if score > 0 and ride:
            user = ride.user
            user.total_penalty_score += score
            user.save(update_fields=['total_penalty_score'])

        return alert
    except Exception as e:
        print(f"Alert 생성 실패: {e}")
        return None


# =========================
# IMU
# =========================
class IMUUploadAPI(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request):
        try:
            kickboard_id = request.data.get("kickboard_id")
            event_type = request.data.get("event_type")
            lat = request.data.get("lat")   # ← 추가
            lon = request.data.get("lon")   # ← 추가

            kb = Kickboard.objects.get(kickboard_id=kickboard_id)

            # 위치 업데이트
            if lat and lon:
                kb.latitude = lat
                kb.longitude = lon
                kb.save(update_fields=['latitude', 'longitude'])

            ride = RideSession.objects.filter(
                kickboard=kb,
                is_active=True
            ).first()

            # 전도는 라이드 없어도 처리
            if event_type == "fallen":
                Alert.objects.create(
                    kickboard=kb,
                    ride=None,
                    alert_type="fallen",
                )
                return Response({
                    "success": True,
                    "event_type": "fallen",
                    "penalty_score_added": 0
                })

            # 나머지는 라이드 있어야 함
            if not ride:
                return Response({"error": "진행중인 라이드 없음"}, status=404)

            PENALTY_SCORES = {
                'reckless': 7,
            }

            score = PENALTY_SCORES.get(event_type, 0)

            if score > 0:
                Alert.objects.create(
                    ride=ride,
                    kickboard=kb,
                    alert_type=event_type,
                )
                user = ride.user
                user.total_penalty_score += score
                user.save(update_fields=['total_penalty_score'])

            return Response({
                "success": True,
                "event_type": event_type,
                "penalty_score_added": score
            })

        except Kickboard.DoesNotExist:
            return Response({"error": "Kickboard not found"}, status=404)
        except Exception as e:
            return Response({"error": str(e)}, status=400)


class IMUListAPI(APIView):
    def get(self, request):
        qs = IMUSensorData.objects.order_by("-id")[:100]
        return Response(IMUSensorDataSerializer(qs, many=True).data)


class IMUSensorCreateAPI(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = IMUSensorDataSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=201)
        return Response(serializer.errors, status=400)


# =========================
# Helmet
# =========================
class HelmetDetectAPI(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request):
        kickboard_id = request.data.get("kickboard_id")
        helmet_status = request.data.get("helmet_status")
        confidence = request.data.get("confidence", 0.0)

        if helmet_status not in ("wear", "no_wear"):
            return Response({"error": "helmet_status invalid"}, status=400)

        try:
            kb = Kickboard.objects.get(kickboard_id=kickboard_id)
        except Kickboard.DoesNotExist:
            return Response({"error": "Kickboard not found"}, status=404)

        try:
            confidence_value = float(confidence)
        except (ValueError, TypeError):
            confidence_value = 0.0

        detect = HelmetDetection.objects.create(
            kickboard=kb,
            detected_label=helmet_status,
            confidence=confidence_value,
        )

        alert = helmet_status == "no_wear"
        if alert:
            # Alert DB 저장 + 벌점 합산
            create_alert(kb, "helmet", {
                "helmet_status": helmet_status,
                "confidence": confidence_value,
            })
            trigger_buzzer("헬멧 미착용 감지. 헬멧을 착용해주세요.")

        return Response({
            "success": True,
            "id": detect.id,
            "alert": alert,
            "alert_type": "helmet" if alert else None,
            "alert_message": "헬멧 미착용이 감지되었습니다. 헬멧을 착용해주세요." if alert else None,
        })


class HelmetListAPI(APIView):
    def get(self, request):
        qs = HelmetDetection.objects.order_by("-detected_at")[:100]
        return Response(HelmetDetectionSerializer(qs, many=True).data)


class HelmetDetectionCreateAPI(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request):
        try:
            kb = Kickboard.objects.get(kickboard_id=request.data.get("kickboard_id"))
        except Kickboard.DoesNotExist:
            return Response({"error": "Kickboard not found"}, status=404)

        detected_label = request.data.get("detected_label")
        if detected_label not in ("wear", "no_wear"):
            return Response({"error": "detected_label invalid"}, status=400)

        try:
            confidence = float(request.data.get("confidence", 0.0))
        except Exception:
            return Response({"error": "confidence invalid"}, status=400)

        detection = HelmetDetection.objects.create(
            kickboard=kb,
            detected_label=detected_label,
            confidence=confidence,
        )

        alert = detected_label == "no_wear"
        if alert:
            create_alert(kb, "helmet", {
                "detected_label": detected_label,
                "confidence": confidence,
            })

        return Response({
            "success": True,
            "id": detection.id,
            "alert": alert,
            "alert_type": "helmet" if alert else None,
            "alert_message": "헬멧 미착용이 감지되었습니다." if alert else None,
        }, status=201)


# =========================
# Pressure (동승자 감지)
# =========================
class PressureUploadAPI(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request):
        try:
            kb = Kickboard.objects.get(kickboard_id=request.data.get("kickboard_id"))
            pressure_value = float(request.data.get("pressure_value"))
            obj = PressureSensorData.objects.create(
                kickboard=kb,
                pressure_value=pressure_value,
            )

            # 동승자 감지 임계값 (실험값으로 조정 필요)
            DUAL_THRESHOLD = 150.0
            alert = pressure_value > DUAL_THRESHOLD

            if alert:
                create_alert(kb, "dual", {"pressure_value": pressure_value})
                trigger_buzzer("동승자가 감지되었습니다. 1인 탑승 규정을 준수해주세요.")

            return Response({
                "success": True,
                "id": obj.id,
                "alert": alert,
                "alert_type": "dual" if alert else None,
                "alert_message": "동승자가 감지되었습니다." if alert else None,
            })
        except Kickboard.DoesNotExist:
            return Response({"error": "Kickboard not found"}, status=404)
        except Exception as e:
            return Response({"error": str(e)}, status=400)


class PressureListAPI(APIView):
    def get(self, request):
        qs = PressureSensorData.objects.order_by("-id")[:100]
        return Response(PressureSensorSerializer(qs, many=True).data)


# =========================
# Obstacle (장애물 감지)
# =========================
class ObstacleDetectAPI(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request):
        try:
            kb = Kickboard.objects.get(kickboard_id=request.data.get("kickboard_id"))
            confidence = request.data.get("confidence")
            confidence_value = float(confidence) if confidence else None

            obj = ObstacleDetection.objects.create(
                kickboard=kb,
                obstacle_type=request.data.get("obstacle_type", ""),
                confidence=confidence_value,
            )

            # 장애물 감지는 벌점 없이 경고만
            CONFIDENCE_THRESHOLD = 0.7
            alert = confidence_value is not None and confidence_value >= CONFIDENCE_THRESHOLD

            if alert:
                trigger_buzzer("전방에 장애물이 감지되었습니다. 주의하세요.")

            return Response({
                "success": True,
                "id": obj.id,
                "alert": alert,
                "alert_type": "obstacle" if alert else None,
                "alert_message": f"장애물이 감지되었습니다. ({request.data.get('obstacle_type', '')})" if alert else None,
            })
        except Kickboard.DoesNotExist:
            return Response({"error": "Kickboard not found"}, status=404)
        except Exception as e:
            return Response({"error": str(e)}, status=400)


class ObstacleListAPI(APIView):
    def get(self, request):
        qs = ObstacleDetection.objects.order_by("-id")[:100]
        return Response(ObstacleDetectionSerializer(qs, many=True).data)


# =========================
# 주행 패턴 분석
# =========================
class DrivingAnalysisAPI(APIView):
    def get(self, request):
        kickboard_id = request.query_params.get('kickboard_id')
        if not kickboard_id:
            return Response({"error": "kickboard_id required"}, status=status.HTTP_400_BAD_REQUEST)

        try:
            kb = Kickboard.objects.get(kickboard_id=kickboard_id)
        except Kickboard.DoesNotExist:
            return Response({"error": "Kickboard not found"}, status=status.HTTP_404_NOT_FOUND)

        result = analyze_driving_pattern(kb, window_seconds=30)
        if result is None:
            return Response({"message": "No recent IMU data", "kickboard_id": kickboard_id})

        alert = result.get("is_reckless", False)
        if alert:
            create_alert(kb, "reckless", {"analysis": result})

        return Response({
            "kickboard_id": kickboard_id,
            "analysis": result,
            "alert": alert,
            "alert_type": "reckless" if alert else None,
            "alert_message": "난폭운전이 감지되었습니다." if alert else None,
        })


class DrivingStatsAPI(APIView):
    def get(self, request):
        kickboard_id = request.query_params.get('kickboard_id')
        if not kickboard_id:
            return Response({"error": "kickboard_id required"}, status=status.HTTP_400_BAD_REQUEST)

        try:
            kb = Kickboard.objects.get(kickboard_id=kickboard_id)
        except Kickboard.DoesNotExist:
            return Response({"error": "Kickboard not found"}, status=status.HTTP_404_NOT_FOUND)

        imu_qs = IMUSensorData.objects.filter(kickboard=kb)
        stats = analyze_imu_data(imu_qs)
        danger_score = calculate_danger_score(kb)

        return Response({
            "kickboard_id": kickboard_id,
            "stats": stats,
            "danger_score": danger_score,
        })


class DrivingEventListAPI(APIView):
    def get(self, request):
        qs = DrivingEvent.objects.all().order_by('-detected_at')
        kickboard_id = request.query_params.get('kickboard_id')
        if kickboard_id:
            qs = qs.filter(kickboard__kickboard_id=kickboard_id)
        qs = qs[:100]

        data = [
            {
                "id": event.id,
                "kickboard_id": event.kickboard.kickboard_id,
                "event_type": event.event_type,
                "event_type_display": event.get_event_type_display(),
                "severity": event.severity,
                "detail": event.detail,
                "detected_at": event.detected_at,
            }
            for event in qs
        ]
        return Response({"count": len(data), "events": data})



class VisionAnalyzeAPI(APIView):
    """
    라즈베리파이(엣지)에서 추론 완료된 결과를 받는 API
    이미지가 아니라 결과 JSON만 받는다.

    Body 예시 (csi_init - 헬멧+다인탑승 동시 판단):
    {
        "kickboard_id": "KB001",
        "camera": "csi_init",
        "detected": "helmet" | "nohelmet" | null,
        "confidence": 0.92,
        "dual_detected": true,
        "person_count": 2
    }

    Body 예시 (csi - 헬멧만):
    {
        "kickboard_id": "KB001",
        "camera": "csi",
        "detected": "helmet" | "nohelmet" | null,
        "confidence": 0.92
    }

    Body 예시 (usb - 장애물만):
    {
        "kickboard_id": "KB001",
        "camera": "usb",
        "detected": "obstacle" | null,
        "confidence": 0.85
    }
    """
    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request):
        try:
            kickboard_id = request.data.get("kickboard_id")
            camera = request.data.get("camera", "usb")
            detected = request.data.get("detected")  # 'helmet' | 'nohelmet' | 'obstacle' | None
            confidence = float(request.data.get("confidence", 0.0))
            dual_detected = bool(request.data.get("dual_detected", False))
            person_count = request.data.get("person_count")

            if not kickboard_id:
                return Response({"error": "kickboard_id required"}, status=400)

            kb = Kickboard.objects.get(kickboard_id=kickboard_id)

            # ── Alert 생성 ──
            if detected == 'nohelmet':
                create_alert(kb, "helmet", {"confidence": confidence, "camera": camera})
                trigger_buzzer("헬멧 미착용 감지. 헬멧을 착용해주세요.")

            if dual_detected:
                create_alert(kb, "dual", {"person_count": person_count, "camera": camera})
                trigger_buzzer("동승자가 감지되었습니다. 1인 탑승 규정을 준수해주세요.")

            if detected == 'obstacle':
                trigger_buzzer("전방에 장애물이 감지되었습니다. 주의하세요.")

            return Response({
                "success": True,
                "detected": detected,
                "confidence": round(confidence, 4),
                "dual": dual_detected,
                "alert": detected in ['nohelmet', 'obstacle'] or dual_detected,
                "alert_type": "dual" if dual_detected else (detected if detected in ['nohelmet', 'obstacle'] else None),
                "alert_message": "다인탑승이 감지되었습니다." if dual_detected else
                                 "헬멧 미착용이 감지되었습니다." if detected == 'nohelmet' else
                                 "장애물이 감지되었습니다." if detected == 'obstacle' else None,
            })

        except Kickboard.DoesNotExist:
            return Response({"error": "Kickboard not found"}, status=404)
        except Exception as e:
            return Response({"error": str(e)}, status=400)