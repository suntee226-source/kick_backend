from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static



# Sensors
from sensors.views import (
    IMUUploadAPI,
    IMUListAPI,
    HelmetDetectAPI,
    HelmetListAPI,
    PressureUploadAPI,
    PressureListAPI,
    ObstacleDetectAPI,
    ObstacleListAPI,
    HelmetDetectionCreateAPI,
    IMUSensorCreateAPI,
    DrivingAnalysisAPI,
    DrivingStatsAPI,
    DrivingEventListAPI,
    VisionAnalyzeAPI
    
)

# Scooters
from scooters.views import (
    KickboardListAPI,
    KickboardDetailAPI,
    KickboardLocationUpdateAPI,
    KickboardBatteryUpdateAPI,
    KickboardStatusUpdateAPI,
    KickboardCreateAPI,
    KickboardReturnAPI,
    ParkingZoneListAPI,
    ParkingZoneDeleteAPI,
)

# Rides
from rides.views import (
    RideStartAPI,
    RideEndAPI,
    RideListAPI,
    RideDetailAPI,
    RideStatsAPI,
)

# Violations
from violations.views import (
    AlertListAPI,
    AlertCreateAPI,
    AlertDetailAPI,
    PenaltyListAPI,
    PenaltyCreateAPI,
    PenaltyPayAPI,
    PenaltyStatsAPI,
)

from users.views import (
    LicenseVerifyView,
    CanRideCheckView,
)
urlpatterns = [
    path("admin/", admin.site.urls),


    # ============= 센서 =============
    # IMU 센서
    path("api/sensors/imu/", IMUUploadAPI.as_view(), name='imu-upload'),
    path('api/sensors/imu/list/', IMUListAPI.as_view(), name='imu-list'),
    path("api/sensors/imu/create/", IMUSensorCreateAPI.as_view()),  # 경로 수정
    path('api/vision/analyze/', VisionAnalyzeAPI.as_view()),
    
    # 🔥 주행 분석 API (경로 수정!)
    path('api/sensors/driving-analysis/', DrivingAnalysisAPI.as_view()),
    path('api/sensors/driving-stats/', DrivingStatsAPI.as_view()),
    path('api/sensors/driving-events/', DrivingEventListAPI.as_view()),
    
    # 헬멧 감지
    path("api/sensors/helmet/", HelmetDetectAPI.as_view(), name='helmet-detect'),
    path("api/sensors/helmet/list/", HelmetListAPI.as_view(), name='helmet-list'),
    path("api/sensors/helmet/detection/", HelmetDetectionCreateAPI.as_view()),
    # sensors/urls.py

    
    # 압력 센서
    path("api/sensors/pressure/", PressureUploadAPI.as_view(), name='pressure-upload'),
    path("api/sensors/pressure/list/", PressureListAPI.as_view(), name='pressure-list'),
    
    # 장애물 감지
    path("api/sensors/obstacle/", ObstacleDetectAPI.as_view(), name='obstacle-detect'),
    path("api/sensors/obstacle/list/", ObstacleListAPI.as_view(), name='obstacle-list'),

    # ============= 킥보드 =============
    path('api/kickboards/', KickboardListAPI.as_view(), name='kickboard-list'),
    path('api/kickboards/create/', KickboardCreateAPI.as_view(), name='kickboard-create'),
    path('api/kickboards/<int:pk>/', KickboardDetailAPI.as_view(), name='kickboard-detail'),
    path('api/kickboards/location/', KickboardLocationUpdateAPI.as_view(), name='kickboard-location'),
    path('api/kickboards/battery/', KickboardBatteryUpdateAPI.as_view(), name='kickboard-battery'),
    path('api/kickboards/status/', KickboardStatusUpdateAPI.as_view(), name='kickboard-status'),
    path('api/kickboards/return/', KickboardReturnAPI.as_view(), name='kickboard-return'),
    path('api/kickboards/parking/zones/', ParkingZoneListAPI.as_view(), name='parking-zone-list'),
    path('api/kickboards/parking/zones/<int:pk>/', ParkingZoneDeleteAPI.as_view(), name='parking-zone-delete'),

    # ============= 탑승 =============
    path('api/rides/', RideListAPI.as_view(), name='ride-list'),
    path('api/rides/start/', RideStartAPI.as_view(), name='ride-start'),
    path('api/rides/<int:ride_id>/', RideDetailAPI.as_view(), name='ride-detail'),
    path('api/rides/<int:ride_id>/end/', RideEndAPI.as_view(), name='ride-end'),
    path('api/rides/stats/', RideStatsAPI.as_view(), name='ride-stats'),

    # ============= 위반/벌금 =============
    path('api/alerts/', AlertListAPI.as_view(), name='alert-list'),
    path('api/alerts/create/', AlertCreateAPI.as_view(), name='alert-create'),
    path('api/alerts/<int:alert_id>/', AlertDetailAPI.as_view(), name='alert-detail'),
    
    path('api/penalties/', PenaltyListAPI.as_view(), name='penalty-list'),
    path('api/penalties/create/', PenaltyCreateAPI.as_view(), name='penalty-create'),
    path('api/penalties/<int:penalty_id>/pay/', PenaltyPayAPI.as_view(), name='penalty-pay'),
    path('api/penalties/stats/', PenaltyStatsAPI.as_view(), name='penalty-stats'),

    # ============= 대시보드 =============
    path('api/', include('dashboard.urls')),

    # ============= 사용자 =============
    path('api/users/', include('users.urls')),
]



# 미디어 파일 설정 (개발 환경)
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)