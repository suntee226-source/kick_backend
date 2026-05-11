# users/authentication.py

from rest_framework.authentication import BaseAuthentication
from rest_framework.exceptions import AuthenticationFailed
import jwt
from django.conf import settings
from .models import User


class AppUserJWTAuthentication(BaseAuthentication):
    """
    우리 User 모델을 위한 JWT 인증
    """
    
    def authenticate(self, request):
        auth_header = request.headers.get('Authorization')
        
        if not auth_header:
            return None
        
        try:
            # "Bearer {token}" 형식 파싱
            parts = auth_header.split()
            
            if len(parts) != 2:
                return None
            
            prefix, token = parts
            
            if prefix.lower() != 'bearer':
                return None
            
            # JWT 디코딩
            try:
                payload = jwt.decode(
                    token,
                    settings.SECRET_KEY,
                    algorithms=['HS256']
                )
            except jwt.ExpiredSignatureError:
                raise AuthenticationFailed('토큰이 만료되었습니다.')
            except jwt.InvalidTokenError as e:
                raise AuthenticationFailed(f'유효하지 않은 토큰입니다: {str(e)}')
            
            # user_id로 사용자 조회
            user_id = payload.get('user_id')
            
            if not user_id:
                raise AuthenticationFailed('토큰에 user_id가 없습니다.')
            
            try:
                user = User.objects.get(user_id=user_id)
            except User.DoesNotExist:
                raise AuthenticationFailed('사용자를 찾을 수 없습니다.')
            
            return (user, None)
            
        except AuthenticationFailed:
            raise
        except Exception as e:
            # 디버깅용 로그
            print(f"인증 에러: {type(e).__name__}: {str(e)}")
            raise AuthenticationFailed(f'인증 처리 중 오류가 발생했습니다: {str(e)}')
    
    def authenticate_header(self, request):
        """
        401 응답 시 WWW-Authenticate 헤더 값
        """
        return 'Bearer realm="api"'