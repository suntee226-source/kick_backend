# 1) 사용할 파이썬 버전 선택 (3.11 권장)
FROM python:3.11

# 2) 컨테이너 안에서 작업할 폴더 지정
WORKDIR /app

# 3) 파이썬 설정 (캐시 파일 안 만들기, 버퍼링 끄기 - 디버깅 편의)
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

# 4) 필요한 패키지 목록 복사 후 설치
COPY requirements.txt /app/
RUN pip install --upgrade pip
RUN pip install -r requirements.txt

# 5) 현재 프로젝트 전체 코드를 컨테이너 안 /app 으로 복사
COPY . /app/

# 6) Django 개발 서버 포트
EXPOSE 8000

# 7) 컨테이너가 실행될 때 자동으로 돌릴 명령
CMD ["python", "manage.py", "runserver", "0.0.0.0:8000"]
