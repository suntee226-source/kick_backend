import qrcode
import os

kickboard_ids = ['KB004', 'KB005', 'KB006']

os.makedirs('qr_codes', exist_ok=True)

for kb_id in kickboard_ids:
    qr = qrcode.QRCode(version=1, box_size=10, border=4)
    qr.add_data(kb_id)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    img.save(f'qr_codes/{kb_id}_qr.png')
    print(f'{kb_id} QR 생성 완료')