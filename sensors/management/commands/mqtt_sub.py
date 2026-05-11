import json
import paho.mqtt.client as mqtt
from django.core.management.base import BaseCommand
from sensors.models import IMUSensorData
from scooters.models import Kickboard

class Command(BaseCommand):
    def handle(self, *args, **options):
        def on_message(client, userdata, msg):
            try:
                payload = json.loads(msg.payload.decode('utf-8'))
                k_id = payload.get('kickboard_id', 1)
                
                kickboard = Kickboard.objects.get(id=k_id)
                
                if msg.topic == "kick/imu":
                    IMUSensorData.objects.create(
                        kickboard=kickboard,
                        ax=payload.get('ax', 0.0), ay=payload.get('ay', 0.0), az=payload.get('az', 0.0),
                        gx=payload.get('gx', 0.0), gy=payload.get('gy', 0.0), gz=payload.get('gz', 0.0)
                    )
                    
                    if 'lat' in payload and 'lon' in payload:
                        kickboard.latitude = payload['lat']
                        kickboard.longitude = payload['lon']
                        kickboard.save()
                        print(f"📍 위치 업데이트: {payload['lat']}, {payload['lon']}")

                    print(f"✅ 저장 완료: 킥보드 {k_id}")

            except Kickboard.DoesNotExist:
                print(f"❌ 에러: ID {k_id}번 킥보드 없음")
            except Exception as e:
                print(f"⚠️ 기타 에러: {e}")

        client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
        client.on_message = on_message
        client.connect("mosquitto", 1883, 60)
        client.subscribe("kick/#")
        print("🚀 MQTT 수집기 가동 중...")
        client.loop_forever()