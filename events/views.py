from django.shortcuts import render
from rest_framework.response import Response
from rest_framework.views import APIView

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from violations.services import create_alert_from_event
from .models import Event
from .serializers import EventSerializer
from scooters.models import Kickboard
from django.db.models import Count, Q

class TestAPI(APIView):
    """테스트 API"""
    def get(self, request):
        return Response({"message": "API OK"})


class EventListAPI(APIView):
    def get(self, request):
        try:
            queryset = Event.objects.all()

            kickboard_id = request.query_params.get('kickboard_id')
            if kickboard_id:
                queryset = queryset.filter(kickboard__kickboard_id=kickboard_id)

            event_type = request.query_params.get('event_type')
            if event_type:
                queryset = queryset.filter(event_type=event_type)

            is_resolved = request.query_params.get('is_resolved')
            if is_resolved is not None:
                queryset = queryset.filter(is_resolved=str(is_resolved).lower() == 'true')

            total_count = queryset.count()

            limit = int(request.query_params.get('limit', 50))
            queryset = queryset.order_by('-timestamp')[:limit]

            serializer = EventSerializer(queryset, many=True)

            return Response({'count': total_count, 'events': serializer.data})

        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)


class EventCreateAPI(APIView):
    def post(self, request):
        try:
            kickboard_id = request.data.get('kickboard_id')
            event_type = request.data.get('event_type')
            message = request.data.get('message')
            detail = request.data.get('detail', '')

            if event_type not in dict(Event.EVENT_TYPES):
                return Response({'error': '유효하지 않은 event_type 입니다.'},
                                status=status.HTTP_400_BAD_REQUEST)

            kickboard = Kickboard.objects.get(kickboard_id=kickboard_id)

            event = Event.objects.create(
                kickboard=kickboard,
                event_type=event_type,
                message=message,
                detail=detail
            )

            # ⭐ 핵심: 자동 위반 판단
            create_alert_from_event(event)

            serializer = EventSerializer(event)
            return Response(
                {'message': '이벤트 생성 완료', 'event': serializer.data},
                status=status.HTTP_201_CREATED
            )

        except Kickboard.DoesNotExist:
            return Response({'error': '킥보드를 찾을 수 없습니다'},
                            status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return Response({'error': str(e)},
                            status=status.HTTP_400_BAD_REQUEST)



class EventDetailAPI(APIView):
    """이벤트 상세 조회 / 수정 / 삭제"""
    
    def get(self, request, pk):
        """이벤트 상세 조회"""
        try:
            event = Event.objects.get(pk=pk)
            serializer = EventSerializer(event)
            return Response(serializer.data)
        except Event.DoesNotExist:
            return Response({'error': '이벤트를 찾을 수 없습니다'}, status=status.HTTP_404_NOT_FOUND)
    
    def patch(self, request, pk):
        try:
            event = Event.objects.get(pk=pk)

            is_resolved = request.data.get('is_resolved')
            if is_resolved is not None:
                event.is_resolved = str(is_resolved).lower() == 'true'
                event.save()

            serializer = EventSerializer(event)
            return Response({'message': '이벤트 수정 완료', 'event': serializer.data})

        except Event.DoesNotExist:
            return Response({'error': '이벤트를 찾을 수 없습니다'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)
    
    def delete(self, request, pk):
        """이벤트 삭제"""
        try:
            event = Event.objects.get(pk=pk)
            event.delete()
            return Response({'message': '이벤트 삭제 완료'}, status=status.HTTP_204_NO_CONTENT)
        except Event.DoesNotExist:
            return Response({'error': '이벤트를 찾을 수 없습니다'}, status=status.HTTP_404_NOT_FOUND)


class EventStatsAPI(APIView):
    """이벤트 통계"""
    
    def get(self, request):
        """
        이벤트 타입별 통계 반환
        """
        try:
            from django.db.models import Count
            
            stats = Event.objects.values('event_type').annotate(
                count=Count('id'),
                unresolved=Count('id', filter=Q(is_resolved=False))
            )
            
            total_events = Event.objects.count()
            total_unresolved = Event.objects.filter(is_resolved=False).count()
            
            return Response({
                'total': total_events,
                'total_unresolved': total_unresolved,
                'by_type': list(stats)
            })
            
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)

