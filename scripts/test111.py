import cv2
from ultralytics import YOLO
import requests
import datetime
import time

# =============================
# 환경 설정 (no_helmet 우선 신뢰 방식)
# =============================
API_URL = "http://127.0.0.1:8000/api/sensors/helmet/"
MODEL_PATH = "best.pt"
CAMERA_INDEX = 0
DETECT_INTERVAL = 15  # 초

# 임계값 설정
CONF_THRESHOLD = 0.5  # 일반 감지 임계값
MIN_CONF_FOR_NO_WEAR = 0.5  # no_wear는 낮게 (쉽게 믿음)
MIN_CONF_FOR_WEAR = 0.8  # wear는 매우 높게 (거의 안 믿음)

KICKBOARD_ID = "KB001"

# =============================
# YOLO 모델 로드
# =============================
model = YOLO(MODEL_PATH)
print("📋 모델 클래스:", model.names)

# =============================
# 카메라 열기
# =============================
cap = cv2.VideoCapture(CAMERA_INDEX)

if not cap.isOpened():
    print("❌ 카메라를 열 수 없습니다.")
    exit()

print("📸 카메라 실시간 출력 / YOLO 감지는 15초마다 수행 (q 종료)")
print("🔊 안전 우선 모드: no_helmet 감지를 우선 신뢰")
print(f"   - no_wear 판단: {MIN_CONF_FOR_NO_WEAR} 이상")
print(f"   - wear 판단: {MIN_CONF_FOR_WEAR} 이상 (매우 엄격)")

last_detect_time = 0

while True:
    ret, frame = cap.read()
    if not ret:
        print("❌ 프레임 읽기 실패")
        break

    # -----------------------------
    # YOLO 추론
    # -----------------------------
    results = model.predict(frame, conf=CONF_THRESHOLD, verbose=False)
    
    # 감지 결과를 프레임에 그리기
    annotated_frame = results[0].plot()
    
    # -----------------------------
    # 실시간 화면 출력
    # -----------------------------
    cv2.imshow("Helmet Detection Live Camera", annotated_frame)

    if cv2.waitKey(1) & 0xFF == ord("q"):
        print("🚪 종료합니다.")
        break

    # -----------------------------
    # 감지 주기 제한 (서버 전송용)
    # -----------------------------
    now = time.time()
    if now - last_detect_time < DETECT_INTERVAL:
        continue

    last_detect_time = now
    print("\n🔍 YOLO 헬멧 감지 실행 중 (서버 전송)...")

    # -----------------------------
    # 감지 결과 분석
    # -----------------------------
    helmet_label = None
    helmet_conf = 0.0
    largest_area = 0

    print(f"🔍 감지된 객체 수: {len(results[0].boxes) if results else 0}")

    for result in results:
        for box in result.boxes:
            cls_id = int(box.cls[0])
            label = model.names[cls_id]
            conf = float(box.conf[0])

            print(f"   - 감지: {label}, 신뢰도: {conf:.2f}")

            x1, y1, x2, y2 = map(int, box.xyxy[0])
            area = (x2 - x1) * (y2 - y1)

            if area > largest_area:
                largest_area = area
                helmet_label = label
                helmet_conf = conf

    # -----------------------------
    # 헬멧 착용 여부 판단 (no_helmet 우선)
    # -----------------------------
    if helmet_label is None:
        helmet_status = "no_wear"
        print("⚠️ 아무것도 감지되지 않음 → no_wear")
        
    elif helmet_label.lower() in ["no helmet", "no_helmet", "no-wear", "nohelmet"]:
        # no_helmet이 감지되면 쉽게 믿기
        if helmet_conf >= MIN_CONF_FOR_NO_WEAR:
            helmet_status = "no_wear"
            print(f"⚠️ 헬멧 미착용 명확히 감지 ({helmet_conf:.2f}) → no_wear")
        else:
            helmet_status = "no_wear"
            print(f"⚠️ 헬멧 미착용 감지했지만 신뢰도 낮음 ({helmet_conf:.2f}) → 일단 no_wear")
            
    elif helmet_label.lower() in ["helmet", "wear", "with helmet", "with_helmet"]:
        # helmet 감지는 거의 안 믿기 (매우 높은 임계값)
        if helmet_conf >= MIN_CONF_FOR_WEAR:
            helmet_status = "wear"
            print(f"✅ 헬멧 착용 (매우 확실) ({helmet_conf:.2f}) → wear")
        else:
            helmet_status = "no_wear"
            print(f"⚠️ helmet 감지했지만 신뢰도 부족 ({helmet_conf:.2f}) → 안전상 no_wear 처리")
            
    else:
        helmet_status = "no_wear"
        print(f"⚠️ 알 수 없는 라벨 ({helmet_label}) → 안전상 no_wear")

    print(f"🧠 최종 판단: {helmet_status} (confidence={helmet_conf:.2f})")

    # -----------------------------
    # 서버 전송
    # -----------------------------
    payload = {
        "kickboard_id": KICKBOARD_ID,
        "helmet_status": helmet_status,
        "confidence": helmet_conf, 
        "timestamp": datetime.datetime.now().isoformat(),
    }

    try:
        response = requests.post(API_URL, json=payload, timeout=3)
        print("📡 서버 응답 코드:", response.status_code)
        print("📡 서버 응답 내용:", response.text)

    except requests.exceptions.RequestException as e:
        print("❌ 서버 전송 실패:", e)

# =============================
# 종료 처리
# =============================
cap.release()
cv2.destroyAllWindows()