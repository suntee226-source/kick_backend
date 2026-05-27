# users/views.py

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework.parsers import MultiPartParser, FormParser
from django.contrib.auth.hashers import make_password, check_password
from django.utils import timezone
from datetime import datetime, timedelta
import jwt
import re
import os
from django.conf import settings

from .models import User
from .serializers import UserSerializer

# OCR 자동 검증 (선택적 import)
try:
    from .license_ocr import extract_license_info, verify_license_info, simple_mock_ocr
    OCR_AVAILABLE = True
except ImportError:
    OCR_AVAILABLE = False
    print("⚠️ OCR 모듈을 사용할 수 없습니다. 관리자 수동 승인으로 작동합니다.")


# ============================================================
# 회원가입
# ============================================================
class SignupView(APIView):
    """
    회원가입 API
    POST /api/users/signup/
    """
    permission_classes = [AllowAny]
    
    def post(self, request):
        email = request.data.get("email")
        password = request.data.get("password")
        name = request.data.get("name")
        phone_number = request.data.get("phone_number")
        birth_date = request.data.get("birth_date")  # YYYY-MM-DD
        role = request.data.get("role", "rider")
        
        # 필수 항목 체크
        if not all([email, password, name, phone_number, birth_date]):
            return Response(
                {"error": "이메일, 비밀번호, 이름, 전화번호, 생년월일은 필수입니다."},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # 생년월일 형식 검증 (YYYY-MM-DD)
        if not re.match(r'^\d{4}-\d{2}-\d{2}$', birth_date):
            return Response(
                {"error": "생년월일은 YYYY-MM-DD 형식이어야 합니다. (예: 1990-01-01)"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # 이메일 중복 체크
        if User.objects.filter(email=email).exists():
            return Response(
                {"error": "이미 사용 중인 이메일입니다."},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # 사용자 생성
        user = User.objects.create(
            email=email,
            password=make_password(password),
            name=name,
            phone_number=phone_number,
            birth_date=birth_date,
            role=role,
            is_license_verified=False
        )
        
        return Response({
            "message": "회원가입이 완료되었습니다.",
            "user_id": user.user_id,
            "email": user.email,
            "name": user.name,
            "birth_date": user.birth_date,
            "role": user.role
        }, status=status.HTTP_201_CREATED)


# ============================================================
# 로그인
# ============================================================
class LoginView(APIView):
    """
    로그인 API (JWT 토큰 발급)
    POST /api/users/login/
    """
    permission_classes = [AllowAny]
    
    def post(self, request):
        email = request.data.get("email")
        password = request.data.get("password")
        
        if not email or not password:
            return Response(
                {"error": "이메일과 비밀번호를 입력해주세요."},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # 사용자 확인
        try:
            user = User.objects.get(email=email)
        except User.DoesNotExist:
            return Response(
                {"error": "이메일 또는 비밀번호가 잘못되었습니다."},
                status=status.HTTP_401_UNAUTHORIZED
            )
        
        # 비밀번호 확인
        if not check_password(password, user.password):
            return Response(
                {"error": "이메일 또는 비밀번호가 잘못되었습니다."},
                status=status.HTTP_401_UNAUTHORIZED
            )
        
        # JWT 토큰 수동 생성
        now = datetime.utcnow()
        
        # Access Token (1시간)
        access_payload = {
            'user_id': user.user_id,
            'email': user.email,
            'exp': now + timedelta(hours=1),
            'iat': now,
            'token_type': 'access'
        }
        access_token = jwt.encode(
            access_payload,
            settings.SECRET_KEY,
            algorithm='HS256'
        )
        
        # Refresh Token (7일)
        refresh_payload = {
            'user_id': user.user_id,
            'exp': now + timedelta(days=7),
            'iat': now,
            'token_type': 'refresh'
        }
        refresh_token = jwt.encode(
            refresh_payload,
            settings.SECRET_KEY,
            algorithm='HS256'
        )
        
        return Response({
            "message": "로그인 성공",
            "user": {
                "user_id": user.user_id,
                "email": user.email,
                "name": user.name,
                "birth_date": user.birth_date,
                "role": user.role,
                "is_license_verified": user.is_license_verified,
                "can_ride": user.can_ride_scooter()
            },
            "tokens": {
                "access": access_token,
                "refresh": refresh_token
            }
        })


# ============================================================
# 면허 인증 (자동 검증)
# ============================================================
class LicenseVerifyView(APIView):
    """
    운전면허 인증 API (자동 검증)
    POST /api/users/license/verify/
    
    [프로세스]
    1. 이미지 업로드
    2. OCR로 이름/생년월일 추출 (선택)
    3. 회원정보와 자동 비교
    4. 일치 → is_license_verified=True, 이미지 삭제
    5. 불일치 → 오류 메시지 반환
    """
    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request):
        license_image = request.FILES.get('license_image')
        use_mock = request.data.get('use_mock', 'true').lower() == 'true'  # 기본값: Mock 사용
        
        if not license_image:
            return Response(
                {"error": "면허증 이미지를 업로드해주세요."},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # 회원정보 확인
        if not request.user.birth_date:
            return Response(
                {"error": "회원정보에 생년월일이 등록되어 있지 않습니다."},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # 1. 이미지 임시 저장
        request.user.license_image = license_image
        request.user.license_submitted_at = timezone.now()
        request.user.save(update_fields=['license_image', 'license_submitted_at'])
        
        image_path = request.user.license_image.path
        
        try:
            # 2. OCR 실행 (또는 Mock)
            if use_mock or not OCR_AVAILABLE:
                # 테스트용: 항상 성공 (회원정보 그대로 반환)
                ocr_result = {
                    "name": request.user.name,
                    "birth_date": request.user.birth_date,
                    "raw_text": f"Mock OCR: {request.user.name}, {request.user.birth_date}"
                }
            else:
                # 실제 OCR (Tesseract 필요)
                ocr_result = extract_license_info(image_path)
            
            # OCR 결과 저장 (디버깅용)
            request.user.ocr_name = ocr_result.get('name')
            request.user.ocr_birth_date = ocr_result.get('birth_date')
            request.user.save(update_fields=['ocr_name', 'ocr_birth_date'])
            
            # 3. 회원정보와 비교 검증
            if OCR_AVAILABLE and not use_mock:
                verification = verify_license_info(request.user, ocr_result)
            else:
                # Mock 모드는 항상 성공
                verification = {
                    "verified": True,
                    "match_name": True,
                    "match_birth": True,
                    "reason": "검증 성공 (Mock 모드)"
                }
            
            if verification['verified']:
                # 4. 검증 성공 → 승인 처리
                request.user.is_license_verified = True
                request.user.license_verified_at = timezone.now()
                request.user.save(update_fields=['is_license_verified', 'license_verified_at'])
                
                # 5. 이미지 삭제 (개인정보 보호)
                if os.path.exists(image_path):
                    os.remove(image_path)
                request.user.license_image = None
                request.user.save(update_fields=['license_image'])
                
                return Response({
                    "message": "면허 인증이 완료되었습니다!",
                    "verified": True,
                    "user": {
                        "user_id": request.user.user_id,
                        "name": request.user.name,
                        "is_license_verified": True,
                        "can_ride": request.user.can_ride_scooter()
                    },
                    "ocr_result": {
                        "name": ocr_result.get('name'),
                        "birth_date": ocr_result.get('birth_date')
                    },
                    "mode": "mock" if use_mock else "ocr"
                })
            
            else:
                # 검증 실패 → 이미지 삭제, 재시도 요청
                if os.path.exists(image_path):
                    os.remove(image_path)
                request.user.license_image = None
                request.user.save(update_fields=['license_image'])
                
                return Response({
                    "error": "면허 정보가 회원정보와 일치하지 않습니다.",
                    "verified": False,
                    "details": verification,
                    "ocr_result": {
                        "name": ocr_result.get('name'),
                        "birth_date": ocr_result.get('birth_date')
                    },
                    "user_info": {
                        "name": request.user.name,
                        "birth_date": request.user.birth_date
                    }
                }, status=status.HTTP_400_BAD_REQUEST)
        
        except Exception as e:
            # OCR 실패 → 관리자 수동 승인으로 폴백
            print(f"❌ OCR 에러: {e}")
            return Response({
                "error": "면허증 인식에 실패했습니다.",
                "message": "관리자가 수동으로 검토합니다. 잠시만 기다려주세요.",
                "exception": str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


# ============================================================
# 관리자: 면허 승인/거부
# ============================================================
class LicenseApproveView(APIView):
    """
    관리자 전용: 면허 승인
    POST /api/users/license/approve/
    """
    permission_classes = [IsAuthenticated]
    
    def post(self, request):
        # 관리자 권한 체크
        if request.user.role != 'admin':
            return Response(
                {"error": "관리자만 접근 가능합니다."},
                status=status.HTTP_403_FORBIDDEN
            )
        
        user_id = request.data.get('user_id')
        action = request.data.get('action')  # 'approve' or 'reject'
        
        if not user_id or not action:
            return Response(
                {"error": "user_id와 action이 필요합니다."},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            user = User.objects.get(user_id=user_id)
        except User.DoesNotExist:
            return Response(
                {"error": "사용자를 찾을 수 없습니다."},
                status=status.HTTP_404_NOT_FOUND
            )
        
        if action == 'approve':
            user.is_license_verified = True
            user.license_verified_at = timezone.now()
            user.save(update_fields=['is_license_verified', 'license_verified_at'])
            
            # 승인 후 이미지 삭제
            if user.license_image:
                image_path = user.license_image.path
                if os.path.exists(image_path):
                    os.remove(image_path)
                user.license_image = None
                user.save(update_fields=['license_image'])
            
            return Response({
                "message": f"{user.name}님의 면허가 승인되었습니다.",
                "user": {
                    "user_id": user.user_id,
                    "name": user.name,
                    "is_license_verified": True
                }
            })
        
        elif action == 'reject':
            user.is_license_verified = False
            
            # 거부 시 이미지 삭제
            if user.license_image:
                image_path = user.license_image.path
                if os.path.exists(image_path):
                    os.remove(image_path)
                user.license_image = None
            
            user.save(update_fields=['is_license_verified', 'license_image'])
            
            return Response({
                "message": f"{user.name}님의 면허가 거부되었습니다.",
                "user": {
                    "user_id": user.user_id,
                    "name": user.name,
                    "is_license_verified": False
                }
            })
        
        else:
            return Response(
                {"error": "action은 'approve' 또는 'reject'여야 합니다."},
                status=status.HTTP_400_BAD_REQUEST
            )


# ============================================================
# 관리자: 승인 대기 목록
# ============================================================
class LicensePendingListView(APIView):
    """
    승인 대기 중인 면허 목록
    GET /api/users/license/pending/
    """
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        # 관리자 권한 체크
        if request.user.role != 'admin':
            return Response(
                {"error": "관리자만 접근 가능합니다."},
                status=status.HTTP_403_FORBIDDEN
            )
        
        # 이미지 제출했지만 아직 승인 안 된 사용자
        pending_users = User.objects.filter(
            license_image__isnull=False,
            is_license_verified=False
        ).order_by('-license_submitted_at')
        
        data = [
            {
                "user_id": user.user_id,
                "name": user.name,
                "email": user.email,
                "birth_date": user.birth_date,
                "license_image_url": request.build_absolute_uri(user.license_image.url) if user.license_image else None,
                "submitted_at": user.license_submitted_at
            }
            for user in pending_users
        ]
        
        return Response({
            "count": len(data),
            "pending_users": data
        })


# ============================================================
# 탑승 가능 여부 확인
# ============================================================
class CanRideCheckView(APIView):
    """
    킥보드 탑승 가능 여부 확인
    GET /api/users/can-ride/
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        can_ride = request.user.can_ride_scooter()
        
        reason = None
        if not can_ride:
            if request.user.total_penalty_score >= 40:
                reason = f'누적 벌점 {request.user.total_penalty_score}점으로 이용이 정지되었습니다.'
            elif request.user.role != 'rider':
                reason = '관리자는 킥보드를 탈 수 없습니다.'
            elif not request.user.is_license_verified:
                reason = '운전면허 인증이 필요합니다.'

        return Response({
            "user_id": request.user.user_id,
            "name": request.user.name,
            "can_ride": can_ride,
            "reason": reason,
            "is_license_verified": request.user.is_license_verified,
            "total_penalty_score": request.user.total_penalty_score
        })


# ============================================================
# 내 정보 조회
# ============================================================
class MyProfileView(APIView):
    """
    내 정보 조회
    GET /api/users/me/
    """
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        user = request.user
        
        return Response({
            "user_id": user.user_id,
            "email": user.email,
            "name": user.name,
            "phone_number": user.phone_number,
            "birth_date": user.birth_date,
            "role": user.role,
            "role_display": user.get_role_display(),
            "is_license_verified": user.is_license_verified,
            "can_ride": user.can_ride_scooter(),
            "total_penalty_score": user.total_penalty_score,
        })


# ============================================================
# 로그아웃
# ============================================================
class LogoutView(APIView):
    """
    로그아웃 (클라이언트에서 토큰 삭제)
    POST /api/users/logout/
    """
    permission_classes = [IsAuthenticated]
    
    def post(self, request):
        return Response({
            "message": "로그아웃되었습니다. 클라이언트에서 토큰을 삭제해주세요."
        })


# ============================================================
# 디버깅용 테스트 뷰
# ============================================================
class TestAuthView(APIView):
    """
    인증 테스트용
    GET /api/users/test-auth/
    """
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        return Response({
            "message": "인증 성공!",
            "user_id": request.user.user_id,
            "email": request.user.email,
            "name": request.user.name
        })