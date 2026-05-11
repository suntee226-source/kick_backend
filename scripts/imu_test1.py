import csv
import requests
import time
from datetime import datetime, timezone

# =============================
# 설정
# =============================
API_URL = "http://127.0.0.1:8000/api/sensors/imu/"  # ← 지금 쓰는 주소
CSV_FILE = "C:/Users/A/Desktop/full_data_carla.csv"
INTERVAL_SEC = 1

print("=" * 60)
print("🚀 IMU 센서 데이터 전송 시작")
print(f"📡 API: {API_URL}")
print(f"📄 CSV: {CSV_FILE}")
print("=" * 60)

success_count = 0
fail_count = 0
total_count = 0

# =============================
# CSV 읽기 & 전송
# =============================
with open(CSV_FILE, newline="", encoding="utf-8") as f:
    reader = csv.DictReader(f)

    for idx, row in enumerate(reader, 1):
        total_count = idx

        payload = {
            "kickboard_id": "KB001",

            # IMU 필드 (서버 기준)
            "ax": float(row["accelX"]),
            "ay": float(row["accelY"]),
            "az": float(row["accelZ"]),
            "gx": float(row["gyroX"]),
            "gy": float(row["gyroY"]),
            "gz": float(row["gyroZ"]),

            # 선택: 타임스탬프
            "timestamp": datetime.now(timezone.utc).isoformat()
        }

        try:
            response = requests.post(
                API_URL,
                json=payload,
                timeout=5
            )

            # ✅ 성공 판정 (중요)
            if response.status_code in (200, 201):
                success_count += 1
                data = response.json()

                print(
                    f"✅ [{idx}] 성공 | "
                    f"status={response.status_code} | "
                    f"data_id={data.get('data_id')}"
                )
            else:
                fail_count += 1
                print(
                    f"❌ [{idx}] 실패 | "
                    f"status={response.status_code} | "
                    f"body={response.text}"
                )

        except Exception as e:
            fail_count += 1
            print(f"❌ [{idx}] 예외 발생: {e}")

        time.sleep(INTERVAL_SEC)

# =============================
# 결과 요약
# =============================
print("\n" + "=" * 60)
print(f"📊 총 전송: {total_count}건")
print(f"✅ 성공: {success_count}건")
print(f"❌ 실패: {fail_count}건")
if total_count > 0:
    print(f"📈 성공률: {success_count / total_count * 100:.1f}%")
print("=" * 60)
