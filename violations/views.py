from django.shortcuts import render

# Create your views here.

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.utils import timezone

from .models import Alert, Penalty
from .serializers import AlertSerializer, PenaltySerializer
from rides.models import RideSession
from users.models import User
from django.db.models import Sum, Count, Q


class AlertListAPI(APIView):
    def get(self, request):
        try:
            queryset = Alert.objects.all()

            ride_id = request.query_params.get('ride_id')
            if ride_id:
                queryset = queryset.filter(ride__ride_id=ride_id)

            alert_type = request.query_params.get('alert_type')
            if alert_type:
                queryset = queryset.filter(alert_type=alert_type)

            handled = request.query_params.get('handled')
            if handled is not None:
                queryset = queryset.filter(handled=str(handled).lower() == 'true')

            total_count = queryset.count()

            limit = int(request.query_params.get('limit', 50))
            queryset = queryset.order_by('-alert_time')[:limit]

            serializer = AlertSerializer(queryset, many=True)
            return Response({'count': total_count, 'alerts': serializer.data})

        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)


class AlertCreateAPI(APIView):
    def post(self, request):
        try:
            ride_id = request.data.get('ride_id')
            alert_type = request.data.get('alert_type')
            ai_raw_data = request.data.get('ai_raw_data', {})
            
            ride = RideSession.objects.get(ride_id=ride_id)
            
            alert = Alert.objects.create(
                ride=ride,
                alert_time=timezone.now(),
                alert_type=alert_type,
                ai_raw_data=ai_raw_data
            )

            # 🔥 벌점 자동 합산
            PENALTY_SCORES = {
                'helmet': 10,
                'dual': 20,
                'reckless': 7,
                'fallen': 3,
            }
            score = PENALTY_SCORES.get(alert_type, 0)
            if score > 0:
                user = ride.user
                user.total_penalty_score += score
                user.save(update_fields=['total_penalty_score'])
            
            serializer = AlertSerializer(alert)
            return Response({
                'message': '알림 생성 완료',
                'alert': serializer.data,
                'penalty_score_added': score,
                'total_penalty_score': ride.user.total_penalty_score
            }, status=status.HTTP_201_CREATED)
            
        except RideSession.DoesNotExist:
            return Response({'error': '탑승 기록을 찾을 수 없습니다'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)


class AlertDetailAPI(APIView):
    def patch(self, request, alert_id):
        try:
            alert = Alert.objects.get(alert_id=alert_id)

            handled = request.data.get('handled')
            if handled is not None:
                alert.handled = str(handled).lower() == 'true'
                alert.save()

            serializer = AlertSerializer(alert)
            return Response({'message': '알림 수정 완료', 'alert': serializer.data})

        except Alert.DoesNotExist:
            return Response({'error': '알림을 찾을 수 없습니다'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)


class PenaltyListAPI(APIView):
    """벌금 목록 조회"""
    
    def get(self, request):
        """
        Query Parameters:
        - user_id: 특정 사용자의 벌금만
        - is_paid: 납부 여부 (true/false)
        - type: 벌금 타입 (warning/fine/suspend)
        - limit: 조회 개수
        """
        try:
            queryset = Penalty.objects.all()
            
            user_id = request.query_params.get('user_id')
            if user_id:
                queryset = queryset.filter(user__user_id=user_id)
            
            is_paid = request.query_params.get('is_paid')
            if is_paid is not None:
                queryset = queryset.filter(is_paid=is_paid.lower() == 'true')
            
            penalty_type = request.query_params.get('type')
            if penalty_type:
                queryset = queryset.filter(type=penalty_type)
            
            limit = int(request.query_params.get('limit', 50))
            queryset = queryset.order_by('-time')[:limit]
            
            serializer = PenaltySerializer(queryset, many=True)
            
            return Response({
                'count': queryset.count(),
                'penalties': serializer.data
            })
            
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)


class PenaltyCreateAPI(APIView):
    """벌금 부과"""
    
    def post(self, request):
        """
        Body:
        {
            "alert_id": 1,
            "user_id": 1,
            "type": "fine",
            "amount": 50000
        }
        """
        try:
            alert_id = request.data.get('alert_id')
            user_id = request.data.get('user_id')
            penalty_type = request.data.get('type', 'warning')
            amount = int(request.data.get('amount', 0))
            
            alert = Alert.objects.get(alert_id=alert_id)
            user = User.objects.get(user_id=user_id)
            
            penalty = Penalty.objects.create(
                alert=alert,
                user=user,
                type=penalty_type,
                amount=amount,
                time=timezone.now()
            )
            
            serializer = PenaltySerializer(penalty)
            return Response({
                'message': '벌금 부과 완료',
                'penalty': serializer.data
            }, status=status.HTTP_201_CREATED)
            
        except Alert.DoesNotExist:
            return Response({'error': '알림을 찾을 수 없습니다'}, status=status.HTTP_404_NOT_FOUND)
        except User.DoesNotExist:
            return Response({'error': '사용자를 찾을 수 없습니다'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)


class PenaltyPayAPI(APIView):
    """벌금 납부"""
    
    def post(self, request, penalty_id):
        try:
            penalty = Penalty.objects.get(penalty_id=penalty_id)
            
            if penalty.is_paid:
                return Response({
                    'error': '이미 납부된 벌금입니다'
                }, status=status.HTTP_400_BAD_REQUEST)
            
            penalty.is_paid = True
            penalty.save()
            
            serializer = PenaltySerializer(penalty)
            return Response({
                'message': '벌금 납부 완료',
                'penalty': serializer.data
            })
            
        except Penalty.DoesNotExist:
            return Response({'error': '벌금을 찾을 수 없습니다'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)


class PenaltyStatsAPI(APIView):
    """벌금 통계"""
    
    def get(self, request):
        """
        사용자별 벌금 통계 (옵션)
        """
        try:
            from django.db.models import Sum, Count
            
            user_id = request.query_params.get('user_id')
            
            if user_id:
                queryset = Penalty.objects.filter(user__user_id=user_id)
            else:
                queryset = Penalty.objects.all()
            
            stats = queryset.aggregate(
                total_penalties=Count('penalty_id'),
                total_amount=Sum('amount'),
                unpaid_count=Count('penalty_id', filter=Q(is_paid=False)),
                unpaid_amount=Sum('amount', filter=Q(is_paid=False))
            )
            
            return Response({
                'total_penalties': stats['total_penalties'] or 0,
                'total_amount': stats['total_amount'] or 0,
                'unpaid_count': stats['unpaid_count'] or 0,
                'unpaid_amount': stats['unpaid_amount'] or 0
            })
            
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)