from django.shortcuts import render

# Create your views here.

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.utils import timezone
from decimal import Decimal
import math


from .models import RideSession
from .serializers import RideSessionSerializer
from users.models import User
from scooters.models import Kickboard


class RideStartAPI(APIView):
    def post(self, request):
        try:
            user_id = request.data.get('user_id')
            kickboard_id = request.data.get('kickboard_id')
            start_lat = float(request.data.get('start_lat'))
            start_lng = float(request.data.get('start_lng'))
            
            user = User.objects.get(user_id=user_id)
            kickboard = Kickboard.objects.get(kickboard_id=kickboard_id)

            # 🔥 벌점 체크 추가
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

            # 이미 진행중인 탑승이 있는지 확인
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
    """탑승 종료"""
    
    def post(self, request, ride_id):
        """
        Body:
        {
            "end_lat": 37.5700,
            "end_lng": 126.9800
        }
        """
        try:
            end_lat = float(request.data.get('end_lat'))
            end_lng = float(request.data.get('end_lng'))
            
            ride = RideSession.objects.get(ride_id=ride_id)
            
            if not ride.is_active:
                return Response({
                    'error': '이미 종료된 탑승입니다'
                }, status=status.HTTP_400_BAD_REQUEST)
            
            # 거리 계산 (Haversine formula)
            distance = self.calculate_distance(
                ride.start_lat, ride.start_lng,
                end_lat, end_lng
            )
            
            # 탑승 종료
            ride.end_time = timezone.now()
            ride.end_lat = end_lat
            ride.end_lng = end_lng
            ride.total_distance = Decimal(str(distance))
            ride.is_active = False
            ride.save()
            
            # 킥보드 상태 변경
            kickboard = ride.kickboard
            kickboard.status = 'idle'
            kickboard.latitude = end_lat
            kickboard.longitude = end_lng
            kickboard.save()
            
            serializer = RideSessionSerializer(ride)
            return Response({
                'message': '탑승 종료',
                'ride': serializer.data,
                'distance_km': float(distance)
            })
            
        except RideSession.DoesNotExist:
            return Response({'error': '탑승 기록을 찾을 수 없습니다'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)
    
    def calculate_distance(self, lat1, lon1, lat2, lon2):
        """
        두 좌표 간 거리 계산 (km)
        Haversine formula
        """
        R = 6371  # 지구 반지름 (km)
        
        lat1_rad = math.radians(lat1)
        lat2_rad = math.radians(lat2)
        delta_lat = math.radians(lat2 - lat1)
        delta_lon = math.radians(lon2 - lon1)
        
        a = math.sin(delta_lat/2)**2 + math.cos(lat1_rad) * math.cos(lat2_rad) * math.sin(delta_lon/2)**2
        c = 2 * math.atan2(math.sqrt(a), math.sqrt(1-a))
        
        distance = R * c
        return round(distance, 2)


class RideListAPI(APIView):
    """탑승 기록 조회"""
    
    def get(self, request):
        """
        Query Parameters:
        - user_id: 특정 사용자의 탑승 기록만
        - kickboard_id: 특정 킥보드의 탑승 기록만
        - is_active: 진행중/완료 필터 (true/false)
        - limit: 조회 개수
        """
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

            # 🔥 Event 조회 제거, Alert/Penalty만 조회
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
    """탑승 통계"""
    
    def get(self, request):
        """
        전체 탑승 통계
        """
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