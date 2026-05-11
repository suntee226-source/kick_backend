# users/models.py

from django.db import models


class User(models.Model):
    user_id = models.BigAutoField(primary_key=True)
    email = models.CharField(max_length=100, unique=True)
    password = models.CharField(max_length=255)
    name = models.CharField(max_length=20)
    phone_number = models.CharField(max_length=11)
    birth_date = models.CharField(max_length=10, null=True, blank=True, help_text='생년월일 YYYY-MM-DD')  # ← 추가!

    ROLE_CHOICES = (
        ('admin', '관리자'),
        ('rider', '라이더'),
    )
    role = models.CharField(max_length=10, choices=ROLE_CHOICES, default='rider')

    # 면허 인증 관련
    is_license_verified = models.BooleanField(default=False)
    total_penalty_score = models.IntegerField(default=0)
    
    # 면허 이미지 (임시 저장용, 검증 후 삭제)
    license_image = models.ImageField(
        upload_to='licenses/%Y/%m/',
        null=True,
        blank=True,
        help_text='운전면허증 사진 (검증 후 자동 삭제)'
    )  # ← 추가!
    
    license_submitted_at = models.DateTimeField(null=True, blank=True)  # ← 추가!
    license_verified_at = models.DateTimeField(null=True, blank=True)   # ← 추가!
    
    # OCR 추출 정보 (디버깅용)
    ocr_name = models.CharField(max_length=50, null=True, blank=True)  # ← 추가!
    ocr_birth_date = models.CharField(max_length=10, null=True, blank=True)  # ← 추가!
    
    created_at = models.DateTimeField(auto_now_add=True)  # ← 추가!

    def can_ride_scooter(self):
        """킥보드 이용 가능 여부 판단"""
        if self.role != 'rider':
            return False
        if not self.is_license_verified:
            return False
        if self.total_penalty_score >= 40:  # 추가
            return False
        return True
    
    @property
    def id(self):
        """Django REST Framework 호환성"""
        return self.user_id
    
    @property
    def pk(self):
        """Django 호환성"""
        return self.user_id
    
    @property
    def is_authenticated(self):
        """항상 인증된 사용자"""
        return True
    
    @property
    def is_anonymous(self):
        """익명 사용자 아님"""
        return False

    def __str__(self):
        return f"{self.name} ({self.email})"
    
    class Meta:
        db_table = 'users_user'
        verbose_name = '사용자'
        verbose_name_plural = '사용자 목록'