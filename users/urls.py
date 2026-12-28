# users/urls.py

from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView
from .views import (
    SignupView,
    LoginView,
    LicenseVerifyView,
    CanRideCheckView,
    MyProfileView,
    LogoutView,
    LicenseVerifyDirectView,
)

urlpatterns = [
    # 회원가입/로그인
    path('signup/', SignupView.as_view(), name='signup'),
    path('login/', LoginView.as_view(), name='login'),
    path('logout/', LogoutView.as_view(), name='logout'),
    
    # 프로필
    path('me/', MyProfileView.as_view(), name='my-profile'),
    
    # 면허 인증
    path('license/verify/', LicenseVerifyView.as_view(), name='license-verify'),
    
    # 탑승 가능 여부
    path('can-ride/', CanRideCheckView.as_view(), name='can-ride'),
    path('license/verify/direct/', LicenseVerifyDirectView.as_view(), name='license-verify-direct'),
]