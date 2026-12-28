from django.shortcuts import render

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.utils import timezone
from decimal import Decimal
import math

from .models import RideSession
from .serializers import RideSessionSerializer
from users.models import User
from scooters.models import Kickboard, ParkingZone
from violations.models import Alert

NO_PARKING_PENALTY_SCORE = 15
OUT_OF_ZONE_PENALTY_SCORE = 10
BASE_FARE = 1000
FARE_PER_KM = 1500


class RideStartAPI(APIView):
    def post(self, request):
        try:
            user_id = request.data.get('user_id')
            kickboard_id = request.data.get('kickboard_id')
            start_lat = float(request.data.get('start_lat'))
            start_lng = float(request.data.get('start_lng'))

            user = User.objects.get(user_id=user_id)
            kickboard = Kickboard.objects.get(kickboard_id=kickboard_id)

            if not user.can_ride_scooter():
                if user.total_penalty_score >= 40:
                    reason = f'누적 벌점 {user.total_penalty_score}점으로 이용이 정지되었습니다.'
                elif not user.is_license_verified:
                    reason = '면허 인증이 필요합니다.'
                else:
                    reason = '이용 불가 상태입니다.'

                return Response({
                    'error': reason,
                    'can_ride': False,
                    'total_penalty_score': user.total_penalty_score
                }, status=status.HTTP_403_FORBIDDEN)

            active_ride = RideSession.objects.filter(
                kickboard=kickboard,
                is_active=True
            ).first()

            if active_ride:
                return Response({
                    'error': '이미 사용중인 킥보드입니다'
                }, status=status.HTTP_400_BAD_REQUEST)

            kickboard.status = 'running'
            kickboard.latitude = start_lat
            kickboard.longitude = start_lng
            kickboard.save()

            ride = RideSession.objects.create(
                user=user,
                kickboard=kickboard,
                start_time=timezone.now(),
                start_lat=start_lat,
                start_lng=start_lng,
                is_active=True
            )

            serializer = RideSessionSerializer(ride)
            return Response({
                'message': '탑승 시작',
                'ride': serializer.data
            }, status=status.HTTP_201_CREATED)

        except User.DoesNotExist:
            return Response({'error': '사용자를 찾을 수 없습니다'}, status=status.HTTP_404_NOT_FOUND)
        except Kickboard.DoesNotExist:
            return Response({'error': '킥보드를 찾을 수 없습니다'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)


class RideEndAPI(APIView):
    """탑승 종료 — 거리 기반 요금 계산 + 파킹존 체크 + 벌점 부과"""

    def post(self, request, ride_id):
        try:
            end_lat = float(request.data.get('end_lat'))
            end_lng = float(request.data.get('end_lng'))

            ride = RideSession.objects.get(ride_id=ride_id)

            if not ride.is_active:
                return Response({
                    'error': '이미 종료된 탑승입니다'
                }, status=status.HTTP_400_BAD_REQUEST)

            # 반납 금지 구역 체크 (절대 금지 구역)
            in_no_parking_zone = False
            no_parking_zone_name = None

            for zone in ParkingZone.objects.filter(is_active=True, zone_type='no_parking'):
                if zone.contains(end_lat, end_lng):
                    in_no_parking_zone = True
                    no_parking_zone_name = zone.name
                    break

            # 정상 파킹존 체크 (지정 반납 구역)
            in_parking_zone = False
            for zone in ParkingZone.objects.filter(is_active=True, zone_type='parking'):
                if zone.contains(end_lat, end_lng):
                    in_parking_zone = True
                    break

            # 벌점 부과 + Alert 생성
            penalty_score_added = 0
            warning = None
            user = ride.user

            # 킥보드는 ride.save() 전에 미리 가져옴
            kickboard = ride.kickboard

            if in_no_parking_zone:
                penalty_score_added = NO_PARKING_PENALTY_SCORE
                warning = f'주차 금지 구역({no_parking_zone_name})에 반납하여 벌점 {NO_PARKING_PENALTY_SCORE}점이 부과되었습니다.'
                user.total_penalty_score += NO_PARKING_PENALTY_SCORE
                user.save(update_fields=['total_penalty_score'])
                # 🔥 Alert 생성
                from violations.models import Alert
                Alert.objects.create(
                    ride=ride,
                    kickboard=kickboard,
                    alert_type='parking',
                    ai_raw_data={
                        'reason': '주차 금지 구역 반납',
                        'zone_name': no_parking_zone_name,
                        'latitude': end_lat,
                        'longitude': end_lng
                    }
                )

            elif not in_parking_zone:
                penalty_score_added = OUT_OF_ZONE_PENALTY_SCORE
                warning = f'지정 반납 구역 외 반납으로 벌점 {OUT_OF_ZONE_PENALTY_SCORE}점이 부과되었습니다.'
                user.total_penalty_score += OUT_OF_ZONE_PENALTY_SCORE
                user.save(update_fields=['total_penalty_score'])
                # 🔥 Alert 생성
                from violations.models import Alert
                Alert.objects.create(
                    ride=ride,
                    kickboard=kickboard,
                    alert_type='parking',
                    ai_raw_data={
                        'reason': '지정구역 외 반납',
                        'latitude': end_lat,
                        'longitude': end_lng
                    }
                )

            # 거리 계산
            distance = self.calculate_distance(
                ride.start_lat, ride.start_lng,
                end_lat, end_lng
            )

            # 요금 계산
            fare = BASE_FARE + int(distance * FARE_PER_KM)

            # 탑승 종료
            ride.end_time = timezone.now()
            ride.end_lat = end_lat
            ride.end_lng = end_lng
            ride.total_distance = Decimal(str(distance))
            ride.fare = fare
            ride.is_active = False
            ride.save()

            # 킥보드 상태 변경
            kickboard.status = 'idle'
            kickboard.latitude = end_lat
            kickboard.longitude = end_lng
            kickboard.save()

            serializer = RideSessionSerializer(ride)
            return Response({
                'message': '탑승 종료',
                'ride': serializer.data,
                'distance_km': float(distance),
                'fare': fare,
                'fare_detail': {
                    'base_fare': BASE_FARE,
                    'distance_fare': int(distance * FARE_PER_KM),
                    'total_fare': fare
                },
                'in_parking_zone': in_parking_zone,
                'in_no_parking_zone': in_no_parking_zone,
                'no_parking_zone_name': no_parking_zone_name,
                'penalty_score_added': penalty_score_added,
                'warning': warning,
            })

        except RideSession.DoesNotExist:
            return Response({'error': '탑승 기록을 찾을 수 없습니다'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)

    def calculate_distance(self, lat1, lon1, lat2, lon2):
        R = 6371
        lat1_rad = math.radians(lat1)
        lat2_rad = math.radians(lat2)
        delta_lat = math.radians(lat2 - lat1)
        delta_lon = math.radians(lon2 - lon1)
        a = math.sin(delta_lat/2)**2 + math.cos(lat1_rad) * math.cos(lat2_rad) * math.sin(delta_lon/2)**2
        c = 2 * math.atan2(math.sqrt(a), math.sqrt(1-a))
        return round(R * c, 2)


class RideListAPI(APIView):
    def get(self, request):
        try:
            queryset = RideSession.objects.all()

            user_id = request.query_params.get('user_id')
            if user_id:
                queryset = queryset.filter(user__user_id=user_id)

            kickboard_id = request.query_params.get('kickboard_id')
            if kickboard_id:
                queryset = queryset.filter(kickboard__kickboard_id=kickboard_id)

            is_active = request.query_params.get('is_active')
            if is_active is not None:
                queryset = queryset.filter(is_active=is_active.lower() == 'true')

            limit = int(request.query_params.get('limit', 50))
            queryset = queryset.order_by('-start_time')[:limit]

            serializer = RideSessionSerializer(queryset, many=True)

            return Response({
                'count': queryset.count(),
                'rides': serializer.data
            })

        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)


class RideDetailAPI(APIView):
    def get(self, request, ride_id):
        try:
            ride = RideSession.objects.get(ride_id=ride_id)
            ride_serializer = RideSessionSerializer(ride)

            from violations.models import Alert, Penalty
            from violations.serializers import AlertSerializer, PenaltySerializer

            alerts = Alert.objects.filter(ride=ride)
            penalties = Penalty.objects.filter(alert__ride=ride)

            return Response({
                'ride': ride_serializer.data,
                'alerts': AlertSerializer(alerts, many=True).data,
                'penalties': PenaltySerializer(penalties, many=True).data
            })

        except RideSession.DoesNotExist:
            return Response(
                {'error': '탑승 기록을 찾을 수 없습니다'},
                status=status.HTTP_404_NOT_FOUND
            )


class RideStatsAPI(APIView):
    def get(self, request):
        try:
            from django.db.models import Sum, Avg, Count

            total_rides = RideSession.objects.filter(is_active=False).count()
            active_rides = RideSession.objects.filter(is_active=True).count()

            stats = RideSession.objects.filter(is_active=False).aggregate(
                total_distance=Sum('total_distance'),
                avg_distance=Avg('total_distance')
            )

            return Response({
                'total_completed_rides': total_rides,
                'active_rides': active_rides,
                'total_distance_km': float(stats['total_distance'] or 0),
                'avg_distance_km': float(stats['avg_distance'] or 0)
            })

        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)