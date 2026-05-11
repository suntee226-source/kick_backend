from django.urls import path
from .views import (
    DashboardSummaryAPI,
    LiveKickboardListAPI,
    AdminAlertFeedAPI,
    KickboardDetailAPI,
    UserPenaltySummaryAPI,
)


urlpatterns = [
    # 관리자 대시보드 요약
    path("summary/", DashboardSummaryAPI.as_view()),

    # 킥보드 실시간 관제 (사용자 전화번호 포함)
    path("kickboards/live/", LiveKickboardListAPI.as_view()),

    # 벌점 속보
    path("alerts/recent/", AdminAlertFeedAPI.as_view()),

    # 킥보드 상세 관리
    path(
        "kickboards/<str:kickboard_id>/",
        KickboardDetailAPI.as_view()
    ),

    # 사용자 누적 벌점 조회
    path(
        "users/<int:user_id>/penalties/",
        UserPenaltySummaryAPI.as_view()
    )
    
]
