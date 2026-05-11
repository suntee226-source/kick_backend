from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import AllowAny
from rest_framework import status
from threading import Thread

from scooters.models import Kickboard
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
# TTS (옵션, 서버 죽지 않게 처리)
# =========================
try:
    import pyttsx3
    _TTS_AVAILABLE = True
except Exception:
    pyttsx3 = None
    _TTS_AVAILABLE = False


def trigger_buzzer():
    if not _TTS_AVAILABLE:
        return

    def play_warning():
        try:
            engine = pyttsx3.init()
            engine.setProperty("rate", 150)
            engine.setProperty("volume", 1.0)
            engine.say("헬멧 미착용 감지. 헬멧을 착용해주세요.")
            engine.runAndWait()
        except Exception:
            pass

    Thread(target=play_warning, daemon=True).start()


# =========================
# IMU
# =========================
class IMUUploadAPI(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request):
        try:
            kb = Kickboard.objects.get(kickboard_id=request.data.get("kickboard_id"))
            imu = IMUSensorData.objects.create(
                kickboard=kb,
                ax=float(request.data.get("ax")),
                ay=float(request.data.get("ay")),
                az=float(request.data.get("az")),
                gx=float(request.data.get("gx")),
                gy=float(request.data.get("gy")),
                gz=float(request.data.get("gz")),
            )
            
            # 🔥 IMU 데이터가 일정량 쌓이면 자동 분석
            recent_count = IMUSensorData.objects.filter(kickboard=kb).count()
            if recent_count % 10 == 0:  # 10개마다 분석
                analyze_driving_pattern(kb, window_seconds=30)
            
            return Response({"success": True, "id": imu.id})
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
# Helmet (YOLO 최종 판단용)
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

        if helmet_status == "no_wear":
            trigger_buzzer()

        return Response({"success": True, "id": detect.id})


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

        return Response({"success": True, "id": detection.id}, status=201)


# =========================
# Pressure
# =========================
class PressureUploadAPI(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request):
        try:
            kb = Kickboard.objects.get(kickboard_id=request.data.get("kickboard_id"))
            obj = PressureSensorData.objects.create(
                kickboard=kb,
                pressure_value=float(request.data.get("pressure_value")),
            )
            return Response({"success": True, "id": obj.id})
        except Kickboard.DoesNotExist:
            return Response({"error": "Kickboard not found"}, status=404)
        except Exception as e:
            return Response({"error": str(e)}, status=400)


class PressureListAPI(APIView):
    def get(self, request):
        qs = PressureSensorData.objects.order_by("-id")[:100]
        return Response(PressureSensorSerializer(qs, many=True).data)


# =========================
# Obstacle
# =========================
class ObstacleDetectAPI(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request):
        try:
            kb = Kickboard.objects.get(kickboard_id=request.data.get("kickboard_id"))
            confidence = request.data.get("confidence")

            obj = ObstacleDetection.objects.create(
                kickboard=kb,
                obstacle_type=request.data.get("obstacle_type", ""),
                confidence=float(confidence) if confidence else None,
            )
            return Response({"success": True, "id": obj.id})
        except Kickboard.DoesNotExist:
            return Response({"error": "Kickboard not found"}, status=404)
        except Exception as e:
            return Response({"error": str(e)}, status=400)


class ObstacleListAPI(APIView):
    def get(self, request):
        qs = ObstacleDetection.objects.order_by("-id")[:100]
        return Response(ObstacleDetectionSerializer(qs, many=True).data)


# =========================
# 🔥 주행 패턴 분석 API
# =========================

class DrivingAnalysisAPI(APIView):
    """
    특정 킥보드의 주행 패턴 분석
    GET /api/sensors/driving-analysis/?kickboard_id=KB001
    """
    def get(self, request):
        kickboard_id = request.query_params.get('kickboard_id')
        
        if not kickboard_id:
            return Response(
                {"error": "kickboard_id required"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            kb = Kickboard.objects.get(kickboard_id=kickboard_id)
        except Kickboard.DoesNotExist:
            return Response(
                {"error": "Kickboard not found"},
                status=status.HTTP_404_NOT_FOUND
            )
        
        # 주행 패턴 분석
        result = analyze_driving_pattern(kb, window_seconds=30)
        
        if result is None:
            return Response({
                "message": "No recent IMU data",
                "kickboard_id": kickboard_id
            })
        
        return Response({
            "kickboard_id": kickboard_id,
            "analysis": result
        })


class DrivingStatsAPI(APIView):
    """
    주행 통계 조회
    GET /api/sensors/driving-stats/?kickboard_id=KB001
    """
    def get(self, request):
        kickboard_id = request.query_params.get('kickboard_id')
        
        if not kickboard_id:
            return Response(
                {"error": "kickboard_id required"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            kb = Kickboard.objects.get(kickboard_id=kickboard_id)
        except Kickboard.DoesNotExist:
            return Response(
                {"error": "Kickboard not found"},
                status=status.HTTP_404_NOT_FOUND
            )
        
        # IMU 데이터 통계
        imu_qs = IMUSensorData.objects.filter(kickboard=kb)
        stats = analyze_imu_data(imu_qs)
        
        # 위험 점수
        danger_score = calculate_danger_score(kb)
        
        return Response({
            "kickboard_id": kickboard_id,
            "stats": stats,
            "danger_score": danger_score
        })


class DrivingEventListAPI(APIView):
    """
    주행 이벤트 목록
    GET /api/sensors/driving-events/
    GET /api/sensors/driving-events/?kickboard_id=KB001
    """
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
                "detected_at": event.detected_at
            }
            for event in qs
        ]
        
        return Response({
            "count": len(data),
            "events": data
        })