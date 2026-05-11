import paho.mqtt.client as mqtt
import json
import time
import random

# 1. 연결 설정
# 도커에서 1883 포트를 열어놨기 때문에 localhost로 접속 가능합니다.
broker_address = "localhost" 
client = mqtt.Client()

try:
    client.connect(broker_address, 1883)
    print("✅ MQTT 브로커에 연결되었습니다. (종료: Ctrl+C)")
except Exception as e:
    print(f"❌ 연결 실패: {e}")
    exit()

# 2. 데이터 무한 전송 루프
try:
    while True:
        # 실제 하드웨어가 보내는 것과 같은 형식의 가짜 데이터 생성
        # 중요: kickboard_id는 실제 DB(Admin 페이지)에 등록된 ID여야 함!
        fake_data = {
            "kickboard_id": 1,  
            "ax": round(random.uniform(-1.0, 1.0), 3),
            "ay": round(random.uniform(-1.0, 1.0), 3),
            "az": round(random.uniform(9.0, 10.0), 3),
            "gx": 0.01,
            "gy": 0.02,
            "gz": 0.00
        }
        
        # 3. 'kick/imu' 토픽으로 데이터 발행(Publish)
        topic = "kick/imu"
        client.publish(topic, json.dumps(fake_data))
        
        print(f"📡 데이터 전송 중... [{topic}]: {fake_data}")
        
        # 2초마다 한 번씩 전송
        time.sleep(2)

except KeyboardInterrupt:
    print("\n👋 데이터 전송을 중단합니다.")
    client.disconnect()