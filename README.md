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

## Gửi sự kiện về trung tâm qua MQTT

Máy edge (máy chạy `main.py` ở mỗi khu vực) chỉ gửi **sự kiện xâm nhập + ảnh chụp** về trung tâm, không gửi video.

1. Ở máy trung tâm, cài MQTT broker Mosquitto: `brew install mosquitto && brew services start mosquitto` (Mac) hoặc `docker run -p 1883:1883 eclipse-mosquitto` (cần file cấu hình cho phép kết nối từ máy khác, xem tài liệu Mosquitto).
2. Ở máy trung tâm, chạy chương trình nhận: `python scripts/central_receiver.py --host <địa chỉ broker> --out central_data`. Ảnh được lưu vào `central_data/<site_id>/<camera_id>/`, mọi sự kiện ghi vào `central_data/events.jsonl`.
3. Ở máy edge, trong `configs/app.yaml` đặt `mqtt.enabled: true`, `mqtt.host` là địa chỉ broker và `mqtt.site_id` là tên khu vực. Nếu broker có mật khẩu, đặt `MQTT_USERNAME` và `MQTT_PASSWORD` trong `.env`.

Topic: `security/<site_id>/<camera_id>/event` (JSON, ảnh JPEG mã hoá base64 trong trường `snapshot_jpeg_b64`) và `security/<site_id>/status` (`online`/`offline`). Mất kết nối broker thì máy edge vẫn chạy bình thường và tự kết nối lại.

## Thêm camera thật

Số camera tuỳ ý: thêm một mục vào `configs/cameras.yaml`. File `configs/cameras.demo.yaml` là ví dụ 4 camera (`python main.py --simulate --cameras configs/cameras.demo.yaml`). `source` có thể là URL MJPEG (`http://...`), RTSP (`rtsp://...`), số webcam (`0`) hoặc đường dẫn file video. Bỏ khối `simulator` với camera thật.

## Cấu hình

- `configs/app.yaml`: model, thiết bị (`auto`/`cpu`/`mps`/`cuda`), ngưỡng, thời gian dwell/cooldown, lưu trữ
- `configs/cameras.yaml`: danh sách camera
- `data/roi/<camera>/zones.json`: chế độ và các vùng cấm (nên chỉnh qua giao diện)
- `data/settings/alert.json`: cài đặt cảnh báo (chỉnh qua giao diện)

## Kiến trúc

![Sơ đồ hệ thống](docs/so_do_he_thong.png)

- **Mỗi camera chỉ có 2 luồng nhẹ:** luồng đọc (giải mã JPEG) và luồng hiển thị (vẽ kết quả, nén JPEG). Giữa các bước chỉ giữ **frame mới nhất**, không có hàng đợi tồn đọng, nên độ trễ không tăng dần.
- **Việc nặng do 1 hoặc 2 luồng nhận dạng dùng chung cho TẤT CẢ camera** (`inference.workers`). Mỗi luồng có đúng 2 model: **YOLO11** (phát hiện người) và **MobileNetV2** (đặc trưng ngoại hình cho DeepSORT). Mỗi vòng, luồng gom frame mới nhất của các camera thành một lô và gọi YOLO **một lần cho cả lô**, rồi cắt ảnh từng người ở mọi camera và gọi MobileNetV2 **một lần cho tất cả ảnh người**. Thêm camera chỉ làm lô lớn hơn, không tạo thêm model.
- **Nhận dạng 5 lần/giây mỗi camera** (`inference.fps_per_camera`), đủ cho phát hiện xâm nhập. Video trên giao diện vẫn mượt theo fps gốc vì kết quả mới nhất được vẽ lên mọi frame.
- Mỗi camera có **tracker DeepSORT riêng** (chỉ giữ trạng thái: bộ lọc Kalman + danh sách ID, rất nhẹ), nhận vector ngoại hình từ model dùng chung. Kết quả được trả về đúng camera theo thứ tự trong lô; mỗi camera luôn do đúng một luồng nhận dạng phụ trách nên ID của các camera không bao giờ lẫn nhau.
- Gửi email và MQTT ở luồng nền, không bao giờ làm khựng video. Mất tín hiệu camera thì tự kết nối lại sau 3 giây.

Đo thử trên máy ảo 4 nhân CPU, không GPU, 4 camera giả lập 848×480, YOLO11n 640px:

| Phiên bản | `workers` | Nhận dạng thực tế mỗi camera |
|---|---|---|
| 2.1: mỗi tracker một MobileNetV2 riêng | 1 | ~3.4 lần/giây |
| 2.1: mỗi tracker một MobileNetV2 riêng | 2 | ~5 lần/giây |
| **2.2: MobileNetV2 dùng chung, chạy theo lô** | **1** | **~4.4 lần/giây** (YOLO lô 4 frame ~160–240 ms, MobileNetV2 ~35–50 ms) |

Nếu FPS nhận dạng trên tab **Hệ thống** thấp hơn `fps_per_camera`, tăng `workers` lên 2 hoặc dùng `device: mps` (Mac Apple Silicon) / `cuda` (GPU NVIDIA).

```
├── main.py                     # điểm chạy chính
├── configs/                    # cấu hình YAML
├── security_camera/
│   ├── config.py               # đọc YAML + .env
│   ├── app.py                  # lắp ráp hệ thống
│   ├── pipeline.py             # phần nhẹ của một camera: đọc, vẽ, tracker, vùng cấm
│   ├── inference.py            # luồng nhận dạng dùng chung (batch nhiều camera)
│   ├── intrusion.py            # logic xâm nhập: điểm chân, dwell, cooldown
│   ├── zones.py                # vùng cấm
│   ├── schedule.py             # khung giờ
│   ├── vision/                 # detector (YOLO), embedder (MobileNetV2 dùng chung), tracker (DeepSORT)
│   ├── stream/                 # đọc camera, ô nhớ frame mới nhất
│   ├── alerts/                 # cài đặt, lịch sử SQLite, email, MQTT, event bus
│   └── web/api.py              # REST API, MJPEG, Server-Sent Events
├── scripts/simulate_cameras.py # camera giả lập
├── scripts/central_receiver.py # chương trình ở máy trung tâm nhận sự kiện MQTT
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
