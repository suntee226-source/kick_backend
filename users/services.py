# users/services.py

def verify_driver_license(user):
    """
    면허 인증 처리

    개인정보 보호를 위해 면허 번호는 저장하지 않고
    인증 여부 플래그(is_license_verified)만 True로 설정
    """
    user.is_license_verified = True
    user.save(update_fields=["is_license_verified"])
