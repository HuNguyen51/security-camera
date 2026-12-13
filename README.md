# 🎥 Security Camera

Hệ thống giám sát phát hiện người xâm nhập vùng cấm theo thời gian thực, nhiều camera cùng lúc.

- Phát hiện người bằng **YOLO11** và theo dõi từng người bằng **DeepSORT**
- Vẽ **vùng cấm** ngay trên giao diện web, có hiệu lực tức thì
- Chỉ cảnh báo khi **điểm chân** của người nằm trong vùng cấm đủ lâu (mặc định 1 giây), mỗi người chỉ cảnh báo lại sau 30 giây
- Lưu **lịch sử sự kiện** (SQLite) kèm ảnh chụp, gửi **email** kèm ảnh (có chế độ giả lập)
- Khung giờ cảnh báo (hỗ trợ qua đêm, ví dụ 22:00 đến 06:00)
- Dashboard web: xem trực tiếp các camera, sự kiện thời gian thực, cài đặt cảnh báo, hiệu năng
- **Camera giả lập** từ file video để chạy thử khi không có camera thật

## Cài đặt

Yêu cầu: Python 3.10+.

```bash
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env                # rồi mở .env điền thông tin email (nếu cần)
```

Đặt các file sau (không có trong git vì dung lượng lớn):

| File | Vị trí |
|---|---|
| Model YOLO (`yolo11n.pt`) | `models/yolo11n.pt` (tải tại [Ultralytics](https://docs.ultralytics.com/models/yolo11/)) |
| Video camera giả lập | `data/videos/home.mp4`, `data/videos/church.mp4` |

## Chạy

```bash
python main.py --simulate
```

Lệnh trên bật 2 camera giả lập (phát video ở cổng 3001 và 3002) và server xử lý. Mở **http://127.0.0.1:5000** để xem dashboard.

Nếu muốn chạy camera giả lập riêng (giống camera thật ở một máy khác):

```bash
python scripts/simulate_cameras.py   # cửa sổ terminal 1
python main.py                       # cửa sổ terminal 2
```

Mỗi camera có 2 chế độ vùng cấm, chọn trên tab **Vùng cấm**:

- **Toàn khung hình** (mặc định): bất kỳ ai xuất hiện trong camera đều bị cảnh báo.
- **Vùng tự vẽ**: chỉ cảnh báo khi điểm chân của người nằm trong vùng đã vẽ. Nếu chưa vẽ vùng nào, hệ thống vẫn dùng toàn khung hình để camera không bao giờ bị bỏ trống.

Các vùng đã vẽ vẫn được giữ lại khi chuyển sang toàn khung hình.

## Email cảnh báo

Mọi thông tin bí mật nằm trong `.env` (đã được `.gitignore`):

```ini
EMAIL_SEND_REAL=false        # false: chỉ ghi nhận "đã gửi (giả lập)"; true: gửi thật
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=...
SMTP_PASSWORD=...            # Gmail: dùng App Password
EMAIL_FROM=...
ALERT_EMAIL_TO=...           # email nhận mặc định, có thể đổi trên giao diện
```

Để chuyển sang gửi thật, chỉ cần đổi `EMAIL_SEND_REAL=true` rồi khởi động lại. Tab **Cảnh báo** có nút **Gửi email thử**.

Mỗi sự kiện xâm nhập có một trạng thái thông báo: đã gửi, đã gửi (giả lập), gửi lỗi, thông báo đang tắt, ngoài khung giờ, hoặc bỏ qua vì camera vừa gửi email trong vòng 1 phút (chống spam).

## Thêm camera thật

Thêm một mục vào `configs/cameras.yaml`. `source` có thể là URL MJPEG (`http://...`), RTSP (`rtsp://...`), số webcam (`0`) hoặc đường dẫn file video. Bỏ khối `simulator` với camera thật.

## Cấu hình

- `configs/app.yaml`: model, thiết bị (`auto`/`cpu`/`mps`/`cuda`), ngưỡng, thời gian dwell/cooldown, lưu trữ
- `configs/cameras.yaml`: danh sách camera
- `data/roi/<camera>/zones.json`: chế độ và các vùng cấm (nên chỉnh qua giao diện)
- `data/settings/alert.json`: cài đặt cảnh báo (chỉnh qua giao diện)

## Kiến trúc

```
camera ──► reader ──► [frame mới nhất] ──► infer (YOLO + DeepSORT + vùng cấm) ──► [kết quả mới nhất]
                              │                         │
                              └────► render (vẽ kết quả lên mọi frame, nén JPEG) ──► dashboard (MJPEG)
                                                        └──► AlertService (luồng nền): ảnh, SQLite, email
```

- Mỗi camera có **model và tracker riêng**, chạy ở luồng riêng: camera này chậm hay mất kết nối không ảnh hưởng camera kia.
- Giữa các bước chỉ giữ **frame mới nhất** (không có hàng đợi tồn đọng), nên độ trễ không tăng dần khi máy yếu.
- Video hiển thị theo tốc độ camera; nhận dạng chạy nhanh nhất có thể và kết quả mới nhất được vẽ lên từng frame, nên hình vẫn mượt.
- Gửi email ở luồng nền, không bao giờ làm khựng video.
- Mất tín hiệu camera thì tự kết nối lại sau 3 giây.

```
├── main.py                     # điểm chạy chính
├── configs/                    # cấu hình YAML
├── security_camera/
│   ├── config.py               # đọc YAML + .env
│   ├── app.py                  # lắp ráp hệ thống
│   ├── pipeline.py             # pipeline của một camera (3 luồng)
│   ├── intrusion.py            # logic xâm nhập: điểm chân, dwell, cooldown
│   ├── zones.py                # vùng cấm
│   ├── schedule.py             # khung giờ
│   ├── vision/                 # detector (YOLO), tracker (DeepSORT)
│   ├── stream/                 # đọc camera, ô nhớ frame mới nhất
│   ├── alerts/                 # cài đặt, lịch sử SQLite, email, event bus
│   └── web/api.py              # REST API, MJPEG, Server-Sent Events
├── scripts/simulate_cameras.py # camera giả lập
├── web/                        # giao diện React (Vite)
├── tests/                      # pytest
└── data/                       # video, vùng cấm, sự kiện (dữ liệu chạy)
```

## Phát triển giao diện

Giao diện đã build sẵn ở `web/dist` được server phục vụ trực tiếp. Khi muốn sửa giao diện (cần Node.js 20.19+):

```bash
cd web
npm install
npm run dev      # http://localhost:5173, tự chuyển /api sang server Python
npm run build    # build lại vào web/dist
```

## Kiểm thử

```bash
pytest
```

## Hướng phát triển

- Nhận diện khuôn mặt người quen (MTCNN + FaceNet) để không cảnh báo người trong danh sách; phiên bản cũ có trong lịch sử git
- Gửi thông báo qua Telegram / webhook
- Đăng nhập cho dashboard trước khi mở ra mạng LAN
- Ghi lại đoạn video ngắn quanh thời điểm xâm nhập
