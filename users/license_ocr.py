# users/license_ocr.py
"""
면허증 OCR 및 자동 검증 로직
"""

import re
from datetime import datetime

# Pillow와 pytesseract는 선택적 import (없어도 작동)
try:
    from PIL import Image
    PIL_AVAILABLE = True
except ImportError:
    PIL_AVAILABLE = False

try:
    import pytesseract
    TESSERACT_AVAILABLE = True
except ImportError:
    TESSERACT_AVAILABLE = False


def extract_license_info(image_path):
    """
    면허증에서 이름과 생년월일 추출 (OCR)
    
    Args:
        image_path: 면허증 이미지 경로
    
    Returns:
        {
            "name": str,
            "birth_date": str (YYYY-MM-DD),
            "raw_text": str
        }
    """
    # OCR 라이브러리 확인
    if not PIL_AVAILABLE or not TESSERACT_AVAILABLE:
        return {
            "name": None,
            "birth_date": None,
            "error": "OCR 라이브러리가 설치되지 않았습니다."
        }
    
    try:
        # 이미지 열기
        image = Image.open(image_path)
        
        # OCR 실행 (한글 + 영어)
        text = pytesseract.image_to_string(image, lang='kor+eng')
        
        print(f"[OCR 추출 텍스트]\n{text}\n")
        
        # 이름 추출
        name_match = re.search(r'이름[:\s]*([가-힣]{2,4})', text)
        name = name_match.group(1) if name_match else None
        
        # 생년월일 추출
        birth_patterns = [
            r'(\d{4})[-./](\d{2})[-./](\d{2})',  # YYYY-MM-DD
            r'생년월일[:\s]*(\d{6})',             # YYMMDD
        ]
        
        birth_date = None
        for pattern in birth_patterns:
            match = re.search(pattern, text)
            if match:
                if len(match.group(0).replace('-', '').replace('.', '').replace('/', '')) == 6:
                    yy, mm, dd = match.group(1)[:2], match.group(1)[2:4], match.group(1)[4:6]
                    year = f"19{yy}" if int(yy) > 50 else f"20{yy}"
                    birth_date = f"{year}-{mm}-{dd}"
                else:
                    birth_date = f"{match.group(1)}-{match.group(2)}-{match.group(3)}"
                break
        
        return {
            "name": name,
            "birth_date": birth_date,
            "raw_text": text
        }
        
    except Exception as e:
        print(f"❌ OCR 에러: {e}")
        return {
            "name": None,
            "birth_date": None,
            "error": str(e)
        }


def verify_license_info(user, ocr_result):
    """
    OCR 결과와 회원정보 일치 여부 검증
    
    Args:
        user: User 객체
        ocr_result: OCR 추출 결과 dict
    
    Returns:
        {
            "verified": True/False,
            "match_name": True/False,
            "match_birth": True/False,
            "reason": "불일치 이유"
        }
    """
    ocr_name = ocr_result.get('name')
    ocr_birth = ocr_result.get('birth_date')
    
    match_name = False
    match_birth = False
    reason = []
    
    # 이름 검증
    if not ocr_name:
        reason.append("면허증에서 이름을 추출할 수 없습니다")
    elif ocr_name != user.name:
        reason.append(f"이름 불일치: 회원정보({user.name}) vs 면허증({ocr_name})")
    else:
        match_name = True
    
    # 생년월일 검증
    if not ocr_birth:
        reason.append("면허증에서 생년월일을 추출할 수 없습니다")
    elif not user.birth_date:
        reason.append("회원정보에 생년월일이 없습니다")
    elif ocr_birth != user.birth_date:
        reason.append(f"생년월일 불일치: 회원정보({user.birth_date}) vs 면허증({ocr_birth})")
    else:
        match_birth = True
    
    verified = match_name and match_birth
    
    return {
        "verified": verified,
        "match_name": match_name,
        "match_birth": match_birth,
        "reason": ", ".join(reason) if reason else "검증 성공"
    }


def simple_mock_ocr(user):
    """
    OCR 없이 테스트용 (항상 성공)
    회원정보를 그대로 반환
    
    Args:
        user: User 객체
    
    Returns:
        OCR 결과 형식의 dict
    """
    return {
        "name": user.name,
        "birth_date": user.birth_date,
        "raw_text": f"Mock OCR: {user.name}, {user.birth_date}"
    }