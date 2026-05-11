from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.utils import timezone

from .models import Kickboard,ParkingZone
from .serializers import KickboardSerializer
from violations.models import Alert

# =====================================================
# 킥보드 목록 조회
# =====================================================
class KickboardListAPI(APIView):
    """킥보드 목록 조회"""

    def get(self, request):
        status_filter = request.query_params.get('status')

        if status_filter:
            kickboards = Kickboard.objects.filter(status=status_filter)
        else:
            kickboards = Kickboard.objects.all()

        serializer = KickboardSerializer(kickboards, many=True)
        return Response({
            'count': kickboards.count(),
            'kickboards': serializer.data
        })


# =====================================================
# 킥보드 상세 조회
# =====================================================
class KickboardDetailAPI(APIView):
    """킥보드 상세 조회"""

    def get(self, request, pk):
        try:
            kickboard = Kickboard.objects.get(pk=pk)
            serializer = KickboardSerializer(kickboard)
            return Response(serializer.data)
        except Kickboard.DoesNotExist:
            return Response(
                {'error': '킥보드를 찾을 수 없습니다'},
                status=status.HTTP_404_NOT_FOUND
            )


# =====================================================
# GPS 위치 업데이트
# =====================================================
class KickboardLocationUpdateAPI(APIView):
    """GPS 위치 업데이트"""

    def post(self, request):
        """
        Body:
        {
            "kickboard_id": "KB001",
            "latitude": 37.5665,
            "longitude": 126.9780
        }
        """
        try:
            kickboard_id = request.data.get('kickboard_id')
            latitude = float(request.data.get('latitude'))
            longitude = float(request.data.get('longitude'))

            kickboard = Kickboard.objects.get(kickboard_id=kickboard_id)
            kickboard.latitude = latitude
            kickboard.longitude = longitude
            kickboard.save()

            serializer = KickboardSerializer(kickboard)
            return Response({
                'message': '위치 업데이트 완료',
                'kickboard': serializer.data
            })

        except Kickboard.DoesNotExist:
            return Response(
                {'error': '킥보드를 찾을 수 없습니다'},
                status=status.HTTP_404_NOT_FOUND
            )
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)


# =====================================================
# 배터리 잔량 업데이트 (⚠ 수정 핵심)
# =====================================================
class KickboardBatteryUpdateAPI(APIView):
    def post(self, request):
        try:
            kickboard_id = request.data.get('kickboard_id')
            battery_level = int(request.data.get('battery_level'))

            kickboard = Kickboard.objects.get(kickboard_id=kickboard_id)
            kickboard.battery_level = battery_level

            # 🔥 Event → Alert로 변경
            if battery_level < 20:
                Alert.objects.get_or_create(
                    kickboard=kickboard,
                    alert_type='battery',
                    handled=False,
                    defaults={
                        'ai_raw_data': {'battery_level': battery_level}
                    }
                )

            if battery_level < 10:
                kickboard.status = 'repair'

            kickboard.save()

            serializer = KickboardSerializer(kickboard)
            return Response({
                'message': '배터리 업데이트 완료',
                'kickboard': serializer.data
            })

        except Kickboard.DoesNotExist:
            return Response(
                {'error': '킥보드를 찾을 수 없습니다'},
                status=status.HTTP_404_NOT_FOUND
            )
        except ValueError:
            return Response(
                {'error': 'battery_level은 숫자여야 합니다'},
                status=status.HTTP_400_BAD_REQUEST
            )
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)


# =====================================================
# 킥보드 상태 변경
# =====================================================
class KickboardStatusUpdateAPI(APIView):
    """킥보드 상태 변경"""

    VALID_STATUS = ['idle', 'running', 'repair']

    def post(self, request):
        """
        Body:
        {
            "kickboard_id": "KB001",
            "status": "repair"
        }
        """
        try:
            kickboard_id = request.data.get('kickboard_id')
            new_status = request.data.get('status')

            if new_status not in self.VALID_STATUS:
                return Response(
                    {'error': 'status는 idle, running, repair 중 하나여야 합니다'},
                    status=status.HTTP_400_BAD_REQUEST
                )

            kickboard = Kickboard.objects.get(kickboard_id=kickboard_id)
            kickboard.status = new_status
            kickboard.save()

            serializer = KickboardSerializer(kickboard)
            return Response({
                'message': '상태 업데이트 완료',
                'kickboard': serializer.data
            })

        except Kickboard.DoesNotExist:
            return Response(
                {'error': '킥보드를 찾을 수 없습니다'},
                status=status.HTTP_404_NOT_FOUND
            )
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)


# =====================================================
# 킥보드 생성
# =====================================================
class KickboardCreateAPI(APIView):
    """새 킥보드 등록"""

    def post(self, request):
        """
        Body:
        {
            "kickboard_id": "KB001",
            "battery_level": 100,
            "latitude": 37.5665,
            "longitude": 126.9780
        }
        """
        serializer = KickboardSerializer(data=request.data)

        if serializer.is_valid():
            serializer.save()
            return Response({
                'message': '킥보드 등록 완료',
                'kickboard': serializer.data
            }, status=status.HTTP_201_CREATED)

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

class KickboardReturnAPI(APIView):
    """킥보드 반납 — 주차 가능 구역 밖이면 차단"""

    def post(self, request):
        """
        Body:
        {
            "kickboard_id": "KB001",
            "latitude": 37.5572,
            "longitude": 126.9238
        }
        """
        try:
            kickboard_id = request.data.get('kickboard_id')
            lat = float(request.data.get('latitude'))
            lng = float(request.data.get('longitude'))

            kickboard = Kickboard.objects.get(kickboard_id=kickboard_id)

            if kickboard.status != 'running':
                return Response(
                    {'error': '현재 이용 중인 킥보드가 아닙니다'},
                    status=status.HTTP_400_BAD_REQUEST
                )

            # 활성 구역 중 하나라도 안에 있으면 반납 허용
            allowed_zone = None
            for zone in ParkingZone.objects.filter(is_active=True):
                if zone.contains(lat, lng):
                    allowed_zone = zone
                    break

            if not allowed_zone:
                return Response(
                    {
                        'error': '주차 가능 구역이 아닙니다. 가까운 지하철역 근처에 반납해주세요.',
                        'allowed': False
                    },
                    status=status.HTTP_400_BAD_REQUEST
                )

            # 반납 처리
            kickboard.status = 'idle'
            kickboard.latitude = lat
            kickboard.longitude = lng
            kickboard.save()

            return Response({
                'message': f"반납 완료 ({allowed_zone.name})",
                'allowed': True,
                'zone_name': allowed_zone.name,
                'kickboard': KickboardSerializer(kickboard).data
            })

        except Kickboard.DoesNotExist:
            return Response(
                {'error': '킥보드를 찾을 수 없습니다'},
                status=status.HTTP_404_NOT_FOUND
            )
        except (TypeError, ValueError):
            return Response(
                {'error': '올바른 좌표를 입력해주세요'},
                status=status.HTTP_400_BAD_REQUEST
            )
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)


# =====================================================
# 주차 구역 목록 조회 & 등록
# =====================================================
class ParkingZoneListAPI(APIView):

    def get(self, request):
        zones = ParkingZone.objects.filter(is_active=True)
        data = [{
            'id': z.id, 'name': z.name,
            'latitude': z.latitude, 'longitude': z.longitude,
            'radius': z.radius
        } for z in zones]
        return Response({'count': len(data), 'zones': data})

    def post(self, request):
        """
        Body: { "name": "홍대입구역", "latitude": 37.5572,
                "longitude": 126.9238, "radius": 150 }
        """
        try:
            zone = ParkingZone.objects.create(
                name=request.data['name'],
                latitude=float(request.data['latitude']),
                longitude=float(request.data['longitude']),
                radius=float(request.data.get('radius', 100))
            )
            return Response({
                'message': '구역 등록 완료',
                'zone': {'id': zone.id, 'name': zone.name, 'radius': zone.radius}
            }, status=status.HTTP_201_CREATED)
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)


# =====================================================
# 주차 구역 비활성화
# =====================================================
class ParkingZoneDeleteAPI(APIView):

    def delete(self, request, pk):
        try:
            zone = ParkingZone.objects.get(pk=pk)
            zone.is_active = False
            zone.save()
            return Response({'message': '구역 비활성화 완료'})
        except ParkingZone.DoesNotExist:
            return Response(
                {'error': '구역을 찾을 수 없습니다'},
                status=status.HTTP_404_NOT_FOUND
            )