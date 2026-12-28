# KICK - 스마트 킥보드 안전 관리 플랫폼 (Backend)

전동 킥보드의 주행 상태와 센서·영상 분석 결과를 수집하고, 안전 위반 알림 및 이용자 벌점, 킥보드 운영 현황을 관리하기 위한 Django REST API 백엔드 프로젝트입니다.

> 이 저장소는 백엔드 코드 기준의 문서입니다. 실제 앱·웹 화면이나 라즈베리파이의 추론 모델은 별도 프로젝트/장치에서 실행되며, 백엔드는 전달받은 데이터와 분석 결과를 처리합니다.

## 1. 주요 기능

### 사용자 및 인증
- 회원가입 및 로그인 API
- PyJWT를 이용한 HS256 Access Token / Refresh Token 발급
- `Authorization: Bearer <token>` 헤더를 검증하는 DRF 사용자 인증 클래스
- 현재 URL 설정에는 Refresh Token 재발급 API가 연결되어 있지 않음
- 사용자 프로필 조회 및 로그아웃 API
- 운전면허 인증 상태 관리
- 면허 인증 여부와 누적 벌점을 기준으로 킥보드 이용 가능 여부 확인
- 누적 벌점 40점 이상인 사용자의 주행 제한 로직

### 킥보드 및 주행 관리
- 킥보드 목록·상세 조회
- 킥보드 위치, 배터리, 상태 정보 업데이트
- QR 코드 생성을 위한 `generate_qr.py` 제공
- 주행 시작 및 종료, 주행 이력 조회
- 출발·도착 좌표를 이용한 거리 계산
- 기본 요금과 거리 요금을 합산한 주행 요금 계산
- 지정 주차 구역 및 주차 금지 구역을 확인하는 반납 검증
- 주차 구역 위반 시 이용자 벌점 누적 및 알림 생성

### 센서 및 영상 분석 결과 수신
- IMU 가속도·자이로 데이터 수신 및 저장
- MQTT `kick/imu` 토픽을 구독하는 별도 수집 프로세스
- MQTT 메시지에 GPS 위도·경도 값이 포함되면 킥보드 위치 업데이트
- 헬멧 착용/미착용 분석 결과 수신 및 기록
- 압력 센서 데이터 수신 및 동승자 감지 기준 적용
- 장애물 분석 결과 수신 및 경고 처리
- 라즈베리파이에서 추론한 결과 JSON을 수신하는 Vision API
- 최근 IMU 데이터를 이용한 급가속·급제동·급회전 등 주행 패턴 분석

### 위반 알림 및 벌점 관리
- 헬멧 미착용, 2인 탑승, 난폭 운전, 전도, 배터리 부족, 주차 위반 관련 알림 데이터 관리
- 위반 유형에 따른 사용자 누적 벌점 반영
- 벌점 및 벌금 내역 조회 API
- 벌금 납부 상태 변경 API

### 관리자 대시보드
- 킥보드 전체·운행 중·미사용 현황 및 저전력 현황 요약
- 위반 유형별 건수 조회
- 킥보드 실시간 관제용 목록 조회
- 최근 알림 및 사용자 벌점 이력 조회
- 킥보드별 상세 상태 및 위반 내역 조회

## 2. 기술 스택

| 구분 | 기술 |
|---|---|
| Language | Python 3.11 |
| Framework | Django 5.2.8, Django REST Framework 3.16.1 |
| Database | MySQL 8.0 |
| ORM | Django ORM |
| Authentication | PyJWT (HS256), Custom DRF Authentication |
| Messaging | Eclipse Mosquitto, MQTT, Paho-MQTT |
| Container | Docker, Docker Compose |
| Configuration | python-dotenv |
| API Test | Postman |
| WAS / 실행 서버 | Django 개발 서버 (`manage.py runserver`) |

### WAS 관련 참고

현재 Dockerfile과 `docker-compose.yml`은 다음 명령으로 Django 애플리케이션을 실행합니다.

```bash
python manage.py runserver 0.0.0.0:8000
```

따라서 현재 프로젝트 설정 기준으로는 **Django 내장 개발 서버(runserver)**를 사용합니다. Gunicorn 또는 Uvicorn 설정은 저장소에서 확인되지 않습니다. 운영 배포 시에는 별도의 WSGI/ASGI 서버와 보안 설정을 구성해야 합니다.

## 3. 시스템 구성

```text
[앱 / 웹 클라이언트]
        |
        | HTTP 요청 (REST API / JSON)
        v
[Django + Django REST Framework]
        |                  |
        | ORM              | MQTT 구독 프로세스
        v                  v
     [MySQL]          [Paho MQTT Worker]
                           |
                           | subscribe: kick/#
                           v
                    [Mosquitto Broker]
                           ^
                           |
                   [센서 / 라즈베리파이]
```

- `web`: Django REST API 서버
- `db`: MySQL 데이터베이스
- `mosquitto`: MQTT 브로커
- `mqtt_worker`: MQTT 메시지를 구독하고 IMU 데이터를 데이터베이스에 저장하는 Django 관리 명령 프로세스
- 라즈베리파이 영상 추론 결과는 이미지가 아닌 분석 결과 JSON 형태로 `/api/vision/analyze/`에 전달하는 구조입니다.

## 4. 프로젝트 구조

```text
kick_backend-main/
├── config/          # Django 프로젝트 설정, URL, WSGI/ASGI 설정
├── users/           # 사용자, 로그인/JWT 인증, 면허 인증
├── scooters/        # 킥보드 및 주차 구역 관리
├── rides/           # 주행 세션 및 요금 계산
├── sensors/         # 센서 데이터, 영상 분석 결과, MQTT 수집 명령
├── violations/      # 위반 알림 및 벌점/벌금 관리
├── dashboard/       # 관리자 대시보드 API
├── events/          # 이벤트 데이터 및 관련 API
├── sessions/        # 세션 관련 마이그레이션
├── Dockerfile
├── docker-compose.yml
├── mosquitto.conf
├── requirements.txt
├── generate_qr.py
└── manage.py
```

## 5. 실행 방법

### 사전 준비
- Docker Desktop 또는 Docker Engine
- Docker Compose
- 프로젝트 환경변수 파일 `.env`

### 환경변수 설정

프로젝트 루트(`docker-compose.yml`이 있는 위치)에 `.env` 파일을 생성하고 아래 값을 설정합니다.

```env
SECRET_KEY=실제_사용할_Django_Secret_Key
DB_PASSWORD=사용할_MySQL_root_비밀번호
```

실제 배포 환경에서는 비밀키와 비밀번호를 안전하게 관리하고, 저장소에 `.env`를 커밋하지 않아야 합니다.

### Docker Compose 실행

```bash
docker compose up --build -d
```

컨테이너가 실행되면 데이터베이스 마이그레이션을 적용합니다.

```bash
docker compose exec web python manage.py migrate
```

컨테이너 로그 확인:

```bash
docker compose logs -f web

docker compose logs -f mqtt_worker
```

종료:

```bash
docker compose down
```

데이터베이스 볼륨까지 삭제하려면 아래 명령을 사용합니다. 기존 DB 데이터가 삭제되므로 주의해야 합니다.

```bash
docker compose down -v
```

### 로컬 포트

| 서비스 | 호스트 포트 | 컨테이너 포트 |
|---|---:|---:|
| Django API | 8000 | 8000 |
| MySQL | 3307 | 3306 |
| Mosquitto MQTT | 1883 | 1883 |

Docker Compose 설정에는 Mosquitto의 9001 포트 매핑도 있지만, 현재 `mosquitto.conf`에는 9001 리스너가 설정되어 있지 않습니다.

## 6. 주요 API

기본 API 주소: `http://localhost:8000`

### 사용자 API

| Method | Endpoint | 설명 |
|---|---|---|
| POST | `/api/users/signup/` | 회원가입 |
| POST | `/api/users/login/` | 로그인 및 JWT 발급 |
| POST | `/api/users/logout/` | 로그아웃 |
| GET | `/api/users/me/` | 내 프로필 조회 |
| POST | `/api/users/license/verify/` | 면허 이미지 인증 |
| POST | `/api/users/license/verify/direct/` | 면허 정보 직접 입력 인증 |
| GET | `/api/users/can-ride/` | 킥보드 이용 가능 여부 확인 |

### 킥보드 및 주행 API

| Method | Endpoint | 설명 |
|---|---|---|
| GET | `/api/kickboards/` | 킥보드 목록 조회 |
| POST | `/api/kickboards/create/` | 킥보드 등록 |
| GET | `/api/kickboards/{id}/` | 킥보드 상세 조회 |
| POST | `/api/kickboards/location/` | 킥보드 위치 업데이트 |
| POST | `/api/kickboards/battery/` | 배터리 업데이트 |
| POST | `/api/kickboards/status/` | 킥보드 상태 변경 |
| POST | `/api/kickboards/return/` | 주차 구역 검증 후 반납 |
| GET/POST | `/api/kickboards/parking/zones/` | 주차 구역 조회 및 등록 |
| POST | `/api/rides/start/` | 주행 시작 |
| POST | `/api/rides/{ride_id}/end/` | 주행 종료 및 요금 계산 |
| GET | `/api/rides/` | 주행 목록 조회 |
| GET | `/api/rides/stats/` | 주행 통계 조회 |

### 센서 및 분석 API

| Method | Endpoint | 설명 |
|---|---|---|
| POST | `/api/vision/analyze/` | 라즈베리파이 영상 분석 결과 JSON 수신 |
| POST | `/api/sensors/imu/` | IMU 이벤트 및 위치 정보 수신 |
| POST | `/api/sensors/imu/create/` | IMU 센서 데이터 저장 |
| GET | `/api/sensors/imu/list/` | IMU 데이터 조회 |
| POST | `/api/sensors/helmet/` | 헬멧 감지 결과 수신 |
| POST | `/api/sensors/helmet/detection/` | 헬멧 감지 기록 생성 |
| POST | `/api/sensors/pressure/` | 압력 센서 데이터 수신 |
| POST | `/api/sensors/obstacle/` | 장애물 감지 결과 수신 |
| GET | `/api/sensors/driving-analysis/` | 최근 주행 패턴 분석 |
| GET | `/api/sensors/driving-stats/` | 주행 분석 통계 조회 |
| GET | `/api/sensors/driving-events/` | 주행 이벤트 조회 |

### 위반 및 관리자 API

| Method | Endpoint | 설명 |
|---|---|---|
| GET | `/api/alerts/` | 위반 알림 목록 조회 |
| POST | `/api/alerts/create/` | 위반 알림 생성 |
| PATCH | `/api/alerts/{alert_id}/` | 위반 알림 처리 상태 수정 |
| GET | `/api/penalties/` | 벌금 내역 조회 |
| POST | `/api/penalties/create/` | 벌금 생성 |
| POST | `/api/penalties/{penalty_id}/pay/` | 벌금 납부 상태 변경 |
| GET | `/api/penalties/stats/` | 벌금 통계 조회 |
| GET | `/api/summary/` | 관리자 대시보드 요약 |
| GET | `/api/kickboards/live/` | 킥보드 관제 목록 |
| GET | `/api/alerts/recent/` | 최근 위반 알림 목록 |
| GET | `/api/kickboards/{kickboard_id}/` | 킥보드 상세 관제 정보 |
| GET | `/api/users/{user_id}/penalties/` | 사용자 누적 벌점 조회 |

> 위 표는 저장소의 URL 설정에 등록된 주요 경로를 정리한 것입니다. 실제 요청 필드와 응답 형식은 각 API View 및 Serializer 구현을 확인해야 합니다.

## 7. 주요 처리 로직

### 주행 시작
1. 사용자 및 킥보드 정보를 조회합니다.
2. 면허 인증 여부와 누적 벌점을 확인해 이용 가능 여부를 판단합니다.
3. 이미 진행 중인 주행 세션이 있는지 확인합니다.
4. 주행 세션을 생성하고 킥보드 상태 및 시작 위치를 저장합니다.

### 주행 종료 및 요금 계산
1. 주행 시작 좌표와 종료 좌표를 기반으로 Haversine 공식을 이용해 거리를 계산합니다.
2. 기본 요금 1,000원과 거리당 1,500원을 기준으로 요금을 계산합니다.
3. 종료 위치가 주차 금지 구역인지, 지정 주차 구역인지 확인합니다.
4. 주차 금지 구역 반납 시 15점, 지정 구역 외 반납 시 10점의 벌점을 누적하고 알림을 생성합니다.
5. 주행 종료 시간, 거리, 요금 및 킥보드 상태를 저장합니다.

### 센서 데이터 처리
- MQTT Worker는 Mosquitto의 `kick/#` 토픽을 구독합니다.
- `kick/imu` 메시지를 JSON으로 파싱해 IMU 가속도·자이로 값을 저장합니다.
- 메시지에 `lat`, `lon` 값이 있으면 킥보드 위치도 업데이트합니다.
- 영상 분석 결과 API는 라즈베리파이에서 전달한 JSON의 헬멧, 동승자, 장애물 감지 결과를 확인해 알림 및 경고 처리를 수행합니다.
- 압력 센서 데이터는 코드에 정의된 기준값(150.0)을 초과할 때 동승자 감지 알림을 발생시킵니다.
- 장애물 분석 결과는 confidence 값이 0.7 이상일 때 경고 처리를 수행합니다.

### 벌점 기준

현재 코드에 정의된 주요 점수 기준은 다음과 같습니다.

| 위반 유형 | 벌점 |
|---|---:|
| 헬멧 미착용 | 10점 |
| 2인 탑승 | 20점 |
| 난폭 운전 | 7점 |
| 주차 금지 구역 반납 | 15점 |
| 지정 주차 구역 외 반납 | 10점 |

사용자 모델은 누적 벌점이 40점 이상이면 킥보드 이용이 불가능하도록 판단합니다.

## 8. 환경 설정 및 유의사항

- `SECRET_KEY`, `DB_PASSWORD`는 `.env` 환경변수로 주입합니다.
- `docker-compose.yml`의 `mqtt_worker`는 `python manage.py mqtt_sub` 명령을 별도 컨테이너에서 실행합니다.
- 현재 `DEBUG=True`, `ALLOWED_HOSTS=['*']`, 전체 Origin 허용 CORS 설정이 포함되어 있습니다. 이는 개발·테스트 환경 설정이며 운영 배포 시 반드시 보안 설정을 변경해야 합니다.
- 현재 Django 서버 실행 명령은 `runserver`입니다. 운영 환경에서는 Gunicorn/uWSGI 등 WSGI 서버 또는 적절한 ASGI 서버, HTTPS, 정적·미디어 파일 제공 방식 등을 별도로 구성해야 합니다.
- 영상 분석 모델의 실제 추론은 이 백엔드 저장소 내부에서 수행하지 않습니다. 백엔드는 라즈베리파이에서 추론 완료 후 전송하는 JSON 결과를 처리하도록 구현되어 있습니다.

## 9. 테스트

Django 테스트 실행:

```bash
docker compose exec web python manage.py test
```

API 동작 확인은 Postman 등을 이용해 각 엔드포인트에 요청을 보내 확인할 수 있습니다.
