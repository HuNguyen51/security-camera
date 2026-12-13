# 🎥 Security Camera: Hệ thống phát hiện xâm nhập vùng cấm

Security Camera là hệ thống giám sát nhiều camera cùng lúc, **tự động phát hiện người đi vào vùng cấm** và gửi cảnh báo kèm ảnh chụp theo thời gian thực.

## Dự án này làm gì

**Vấn đề:** camera an ninh thông thường chỉ ghi hình. Người trực phải nhìn màn hình liên tục, hoặc chỉ biết có người xâm nhập khi xem lại video sau sự việc.

**Giải pháp:** hệ thống tự "nhìn" mọi camera. Khi có người bước vào khu vực không được phép (sân sau, kho, cửa ra vào ban đêm, khu vực bệ thờ...) và đứng đó đủ lâu, hệ thống:
- chụp ảnh,
- lưu sự kiện,
- báo ngay lên giao diện web,
- gửi email và gửi về máy trung tâm.

Người trực chỉ cần xử lý khi có cảnh báo.

### Chức năng chính

| Chức năng | Mô tả |
|---|---|
| Phát hiện và theo dõi người | YOLO11 tìm người trong ảnh. DeepSORT gán cho mỗi người một ID cố định khi họ di chuyển. |
| Vùng cấm linh hoạt | Mỗi camera chọn một trong hai chế độ trên web: **toàn khung hình** (mặc định) hoặc **vùng tự vẽ** (đa giác vẽ bằng chuột). Thay đổi có hiệu lực ngay. |
| Chống báo nhầm | Chỉ cảnh báo khi **điểm chân** của người nằm trong vùng cấm **liên tục ≥ 1 giây**. Mỗi người chỉ được báo lại sau 30 giây. |
| Lịch sử sự kiện | Mỗi lần xâm nhập được lưu vào SQLite kèm ảnh chụp có khoanh người vi phạm. |
| Email cảnh báo | Gửi email kèm ảnh. Có chế độ **giả lập** để chạy thử: chỉ ghi "đã gửi", bật lên gửi thật bằng một dòng trong `.env`. Có khung giờ gửi (hỗ trợ qua đêm, ví dụ 22:00 đến 06:00) và giới hạn 1 email/phút/camera để chống spam. |
| Gửi về trung tâm qua MQTT | Máy tại chỗ (edge) chỉ gửi **sự kiện + ảnh chụp** về trung tâm, không gửi video, nên tốn rất ít băng thông. |
| Dashboard web | Xem trực tiếp mọi camera, nhận cảnh báo tức thì (không cần tải lại trang), vẽ vùng cấm, cài đặt cảnh báo, theo dõi hiệu năng. |
| Camera giả lập | Phát file video thành luồng camera MJPEG, để chạy thử khi chưa có camera thật. |
| Số camera tuỳ ý | Thêm camera chỉ cần thêm vài dòng cấu hình. Mọi camera dùng chung 1–2 luồng AI. |

## Ảnh demo

**Giám sát:** 4 camera giả lập chạy cùng lúc, có box và ID từng người, cùng danh sách sự kiện mới nhất.

![Giám sát](assets/01_giam_sat.png)

**Vùng cấm:** chọn toàn khung hình hoặc tự vẽ vùng cấm trên ảnh camera.

![Vùng cấm](assets/02_vung_cam.png)

**Cảnh báo:** bật/tắt thông báo, khung giờ, email nhận và nút gửi email thử.

![Cảnh báo](assets/03_canh_bao.png)

**Hệ thống:** tình trạng từng camera, FPS, các luồng AI dùng chung, MQTT.

![Hệ thống](assets/04_he_thong.png)

## Chạy demo

### 1. Cài đặt

Yêu cầu Python 3.10 trở lên.

```bash
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env               # điền thông tin email nếu muốn gửi thật
```

Các file lớn không nằm trong git, cần tự đặt vào:

| File | Vị trí |
|---|---|
| Model YOLO11n | `models/yolo11n.pt` (tải tại [Ultralytics](https://docs.ultralytics.com/models/yolo11/)) |
| Video cho camera giả lập | `data/videos/home.mp4`, `data/videos/church.mp4` |

### 2. Chạy

```bash
# 2 camera giả lập (Nhà, Nhà thờ)
python main.py --simulate

# 4 camera giả lập, để thấy nhiều camera dùng chung luồng AI
python main.py --simulate --cameras configs/cameras.demo.yaml
```

Mở **http://127.0.0.1:5000**.

### 3. Thử các chức năng

1. Tab **Giám sát**: khi có người xuất hiện, khung camera chuyển sang màu đỏ và sự kiện hiện ngay bên phải.
2. Tab **Vùng cấm**: chọn **Vùng tự vẽ**, bấm lên ảnh để thêm từng điểm (ít nhất 3 điểm), bấm **Hoàn thành vùng** rồi **Lưu**. Từ đó chỉ người đứng trong vùng mới bị cảnh báo.
3. Tab **Cảnh báo**: bấm **Gửi email thử**. Ở chế độ giả lập, trạng thái sẽ là "đã gửi (giả lập)".
4. Tab **Hệ thống**: xem FPS thực tế, kích thước lô và thời gian chạy YOLO, MobileNetV2 của từng luồng AI.

Muốn chạy camera giả lập tách riêng, giống camera thật nằm ở máy khác:

```bash
python scripts/simulate_cameras.py   # terminal 1: phát video ở cổng 3001, 3002
python main.py                       # terminal 2: server xử lý
```

## Luồng dữ liệu hình ảnh

![Sơ đồ luồng dữ liệu hình ảnh](assets/so_do_luong_du_lieu.png)

Sơ đồ đầy đủ ở dạng HTML: [`docs/so_do_he_thong.html`](docs/so_do_he_thong.html).

**① Camera → máy edge.** Mỗi camera có một **luồng đọc** riêng. Luồng này nhận frame theo tốc độ camera (ví dụ 30 fps) và ghi đè vào một ô nhớ chỉ chứa **frame mới nhất**. Không có hàng đợi, nên máy có chậm thì độ trễ cũng không tăng dần.

**② Luồng AI dùng chung cho mọi camera, 5 lần/giây mỗi camera.** Mỗi vòng, luồng AI làm các bước sau:
1. Lấy frame mới nhất của những camera đã đến lượt, gom thành **một lô**.
2. Chạy **YOLO11 một lần** cho cả lô để tìm người.
3. Cắt ảnh từng người ở mọi camera.
4. Chạy **MobileNetV2 một lần** cho tất cả ảnh người, ra vector ngoại hình 1280 chiều.
5. Chia kết quả về đúng camera. Mỗi camera có **tracker DeepSORT riêng** để gán ID, sau đó kiểm tra điểm chân với vùng cấm, thời gian đứng ≥ 1 s và thời gian chờ 30 s.

**③ Luồng hiển thị của từng camera, tốc độ gốc.** Mỗi frame mới đều được vẽ **kết quả AI mới nhất** lên trên: vùng cấm, box, ID, dòng cảnh báo. Sau đó frame được nén JPEG và đẩy lên web qua MJPEG. Nhờ vậy video vẫn mượt dù AI chỉ chạy 5 lần/giây.

**④ Khi có xâm nhập.** Một luồng nền xử lý cảnh báo, để video không bao giờ bị khựng. Luồng này:
- chụp ảnh và lưu vào `data/events/snapshots`,
- ghi sự kiện vào SQLite,
- đẩy sự kiện lên web qua Server-Sent Events,
- gửi email,
- gửi JSON + ảnh lên MQTT để máy trung tâm lưu lại.

## Công nghệ sử dụng

| Thành phần | Công nghệ |
|---|---|
| Ngôn ngữ | Python 3.10+, JavaScript |
| Phát hiện người | [Ultralytics YOLO11n](https://docs.ultralytics.com/models/yolo11/) (PyTorch) |
| Theo dõi người | [deep-sort-realtime](https://github.com/levan92/deep_sort_realtime) (DeepSORT: bộ lọc Kalman + thuật toán Hungarian) |
| Đặc trưng ngoại hình | MobileNetV2 (embedder đi kèm deep-sort-realtime), chạy theo lô |
| Xử lý ảnh, video | OpenCV, NumPy |
| Server | Flask: REST API, MJPEG, Server-Sent Events |
| Giao diện | React 19, Vite 7, lucide-react, CSS thuần |
| Lưu trữ | SQLite (sự kiện), JSON (vùng cấm, cài đặt), file JPEG (ảnh chụp) |
| Thông báo | SMTP (Gmail App Password), MQTT ([paho-mqtt](https://pypi.org/project/paho-mqtt/) 2.x, broker Mosquitto) |
| Cấu hình | YAML (`configs/`), `.env` cho thông tin bí mật (python-dotenv) |
| Kiểm thử | pytest |

## Kỹ thuật sử dụng

- **Mô hình edge → trung tâm.** Video được xử lý ngay tại chỗ. Chỉ sự kiện và ảnh chụp được gửi về trung tâm qua MQTT, nên tiết kiệm băng thông và dễ mở rộng ra nhiều khu vực.
- **Suy luận theo lô (batch inference) dùng chung.** 1–2 luồng AI phục vụ mọi camera. Mỗi luồng chỉ có 1 YOLO và 1 MobileNetV2. Thêm camera chỉ làm lô lớn hơn, không tạo thêm model, nên RAM gần như không tăng.
- **Giảm tần suất nhận dạng.** AI chạy 5 lần/giây mỗi camera, đủ để phát hiện xâm nhập. Video hiển thị vẫn chạy theo fps gốc.
- **Ô nhớ "frame mới nhất".** Dùng `threading.Condition` và số phiên bản. Bên ghi luôn ghi đè, nên không tồn đọng frame và độ trễ ổn định.
- **Tách tracker khỏi model.** Model ngoại hình nặng thì dùng chung. Tracker DeepSORT nhẹ (chỉ giữ trạng thái) thì mỗi camera một cái, nên ID của các camera không bao giờ lẫn nhau.
- **Điểm chân + dwell + cooldown.**
  - Lấy điểm giữa cạnh dưới của box: đúng vị trí người đứng trên mặt đất hơn tâm box.
  - Phải đứng trong vùng đủ 1 giây mới báo.
  - Mỗi người chỉ báo lại sau 30 giây.
- **Xử lý bất đồng bộ.** Email, MQTT và ghi đĩa chạy ở luồng nền. Camera mất tín hiệu thì tự kết nối lại sau 3 giây. Mất kết nối MQTT thì tự nối lại, và có tin nhắn "last will" báo offline.
- **Bảo mật cấu hình.** Mật khẩu và email nằm trong `.env` (đã được gitignore). Email có chế độ giả lập để chạy thử an toàn.

## Thông tin khác

### Email cảnh báo

Mọi thông tin bí mật nằm trong `.env`:

```ini
EMAIL_SEND_REAL=false        # false: chỉ ghi "đã gửi (giả lập)"; true: gửi thật
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=...
SMTP_PASSWORD=...            # Gmail: dùng App Password
EMAIL_FROM=...
ALERT_EMAIL_TO=...           # email nhận mặc định, có thể đổi trên giao diện
```

Để gửi thật, đổi `EMAIL_SEND_REAL=true` rồi khởi động lại.

Mỗi sự kiện có một trạng thái thông báo:
- đã gửi,
- đã gửi (giả lập),
- gửi lỗi,
- thông báo đang tắt,
- ngoài khung giờ,
- bỏ qua vì camera vừa gửi trong vòng 1 phút.

### Gửi sự kiện về trung tâm qua MQTT

1. Ở máy trung tâm, cài broker Mosquitto: `brew install mosquitto && brew services start mosquitto` (Mac) hoặc `docker run -p 1883:1883 eclipse-mosquitto`. Bản Docker cần file cấu hình cho phép kết nối từ máy khác.
2. Ở máy trung tâm, chạy chương trình nhận: `python scripts/central_receiver.py --host <địa chỉ broker> --out central_data`. Ảnh lưu vào `central_data/<site_id>/<camera_id>/`, sự kiện ghi vào `central_data/events.jsonl`.
3. Ở máy edge, trong `configs/app.yaml` đặt:
   - `mqtt.enabled: true`
   - `mqtt.host` là địa chỉ broker
   - `mqtt.site_id` là tên khu vực

   Nếu broker có mật khẩu, đặt `MQTT_USERNAME` và `MQTT_PASSWORD` trong `.env`.

Topic:
- `security/<site_id>/<camera_id>/event`: JSON, ảnh JPEG mã hoá base64 trong trường `snapshot_jpeg_b64`.
- `security/<site_id>/status`: `online` hoặc `offline` (retained).

### Thêm camera thật

Thêm một mục vào `configs/cameras.yaml` (xem ví dụ 4 camera trong `configs/cameras.demo.yaml`). Trường `source` có thể là:
- URL MJPEG (`http://...`),
- RTSP (`rtsp://...`),
- số webcam (`0`),
- đường dẫn file video.

Với camera thật thì bỏ khối `simulator`.

### Cấu hình

| File | Nội dung |
|---|---|
| `configs/app.yaml` | Model, thiết bị (`auto`/`cpu`/`mps`/`cuda`), `imgsz`, ngưỡng, số luồng AI (`inference.workers`), fps nhận dạng, dwell/cooldown, MQTT |
| `configs/cameras.yaml` | Danh sách camera |
| `data/roi/<camera>/zones.json` | Chế độ và các vùng cấm (nên chỉnh qua giao diện) |
| `data/settings/alert.json` | Cài đặt cảnh báo (chỉnh qua giao diện) |

### Hiệu năng đo được

Điều kiện đo: máy ảo 4 nhân CPU, không GPU, 4 camera giả lập 848×480, YOLO11n 640px.

| Phiên bản | `workers` | Nhận dạng thực tế mỗi camera |
|---|---|---|
| 2.1: mỗi tracker một MobileNetV2 riêng | 1 | ~3.4 lần/giây |
| 2.1: mỗi tracker một MobileNetV2 riêng | 2 | ~5 lần/giây |
| **2.2: MobileNetV2 dùng chung, chạy theo lô** | **1** | **~4.4 lần/giây** (YOLO lô 4 frame ~160–240 ms, MobileNetV2 ~35–50 ms) |

Nếu FPS nhận dạng trên tab **Hệ thống** thấp hơn `fps_per_camera`, có hai cách:
- tăng `workers` lên 2,
- dùng `device: mps` (Mac Apple Silicon) hoặc `cuda` (GPU NVIDIA).

### Cấu trúc thư mục

```
├── main.py                     # điểm chạy chính
├── configs/                    # cấu hình YAML
├── security_camera/
│   ├── config.py               # đọc YAML + .env
│   ├── app.py                  # lắp ráp hệ thống
│   ├── pipeline.py             # phần nhẹ của một camera: đọc, vẽ, tracker, vùng cấm
│   ├── inference.py            # luồng AI dùng chung (batch nhiều camera)
│   ├── intrusion.py            # logic xâm nhập: điểm chân, dwell, cooldown
│   ├── zones.py                # vùng cấm
│   ├── schedule.py             # khung giờ
│   ├── vision/                 # detector (YOLO), embedder (MobileNetV2 dùng chung), tracker (DeepSORT)
│   ├── stream/                 # đọc camera, ô nhớ frame mới nhất
│   ├── alerts/                 # cài đặt, lịch sử SQLite, email, MQTT, event bus
│   └── web/api.py              # REST API, MJPEG, Server-Sent Events
├── scripts/simulate_cameras.py # camera giả lập
├── scripts/central_receiver.py # chương trình ở máy trung tâm nhận sự kiện MQTT
├── web/                        # giao diện React (Vite), bản build sẵn ở web/dist
├── assets/                     # ảnh demo và sơ đồ cho README
├── docs/                       # sơ đồ hệ thống (HTML)
├── tests/                      # pytest
└── data/                       # video, vùng cấm, sự kiện (dữ liệu khi chạy)
```

### Phát triển giao diện

Server phục vụ trực tiếp bản build sẵn ở `web/dist`. Khi muốn sửa giao diện (cần Node.js 20.19+):

```bash
cd web
npm install
npm run dev      # http://localhost:5173, tự chuyển /api sang server Python
npm run build    # build lại vào web/dist
```

### Kiểm thử

```bash
pytest
```

## Hướng phát triển

**Hiệu năng**
- Export YOLO sang định dạng tối ưu cho phần cứng: CoreML (Mac Apple Silicon), OpenVINO (CPU Intel), TensorRT (GPU NVIDIA). Thường nhanh hơn 2–3 lần.
- Lọc chuyển động trước khi gọi YOLO: bỏ qua các khung hình đứng yên. Đây là cách tiết kiệm nhiều nhất khi số camera tăng.
- Giảm chi phí phát MJPEG: chỉ nén khi có người xem, nén một lần dùng chung cho mọi người xem, giảm độ phân giải hiển thị.
- Nội suy hoặc dự đoán vị trí box giữa hai lần chạy AI (dùng vận tốc từ bộ lọc Kalman) để box bám người mượt hơn.
- Cho phép chỉnh `imgsz` theo từng camera: camera nhìn gần dùng ảnh nhỏ, camera nhìn xa dùng ảnh lớn.

**Mở rộng quy mô**
- Dùng media server (MediaMTX, go2rtc) và WebRTC/HLS thay MJPEG khi có nhiều camera hoặc xem từ xa.
- Dashboard trung tâm gom sự kiện từ nhiều máy edge qua MQTT, kèm bản đồ khu vực.
- Đóng gói Docker cho máy edge và máy trung tâm.

**Tính năng**
- Nhận diện khuôn mặt người quen (MTCNN + FaceNet) để không cảnh báo người trong danh sách. Phiên bản cũ có trong lịch sử git.
- Gửi thông báo qua Telegram, Zalo hoặc webhook.
- Ghi lại đoạn video ngắn quanh thời điểm xâm nhập.
- Đăng nhập cho dashboard trước khi mở ra mạng LAN hoặc Internet.
- Phát hiện thêm hành vi: đi lảng vảng lâu, vượt hàng rào ảo (đường kẻ), bỏ lại đồ vật.
