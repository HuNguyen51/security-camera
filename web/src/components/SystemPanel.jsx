export default function SystemPanel({ cameras, system }) {
  return (
    <div className="system">
      <div className="panel">
        <h2>Cấu hình nhận dạng</h2>
        {!system ? (
          <p className="muted">Đang tải...</p>
        ) : (
          <dl className="kv">
            <dt>Phiên bản</dt>
            <dd>{system.version}</dd>
            <dt>Model</dt>
            <dd>{system.model}</dd>
            <dt>Thiết bị chạy model</dt>
            <dd>{system.device}</dd>
            <dt>Kích thước ảnh vào model</dt>
            <dd>{system.imgsz}px</dd>
            <dt>Ngưỡng tin cậy</dt>
            <dd>{system.confidence}</dd>
            <dt>Thời gian ở trong vùng trước khi báo</dt>
            <dd>{system.min_dwell_seconds}s</dd>
            <dt>Thời gian chờ giữa 2 cảnh báo cùng người</dt>
            <dd>{system.cooldown_seconds}s</dd>
            <dt>Tần suất nhận dạng</dt>
            <dd>{system.inference_fps_per_camera} lần/giây mỗi camera</dd>
            <dt>Email</dt>
            <dd>{system.email_mode === 'real' ? 'Gửi thật' : 'Giả lập'}</dd>
            <dt>MQTT về trung tâm</dt>
            <dd>
              {!system.mqtt.enabled
                ? 'Tắt'
                : `${system.mqtt.connected ? 'Đã kết nối' : 'Mất kết nối'} ${system.mqtt.broker} · site ${system.mqtt.site_id} · đã gửi ${system.mqtt.sent}`}
            </dd>
          </dl>
        )}
        <p className="muted small">
          Các thông số này chỉnh trong <code>configs/app.yaml</code> và có hiệu lực sau khi khởi động lại.
        </p>
      </div>

      <div className="panel">
        <h2>Luồng nhận dạng dùng chung</h2>
        {system && (
          <table className="table">
            <thead>
              <tr>
                <th>Luồng</th>
                <th>Camera phụ trách</th>
                <th>Frame trong lô</th>
                <th>Ảnh người cắt ra</th>
                <th>YOLO</th>
                <th>MobileNetV2</th>
              </tr>
            </thead>
            <tbody>
              {system.inference_workers.map((w) => (
                <tr key={w.name}>
                  <td>{w.name}</td>
                  <td>{w.cameras.join(', ')}</td>
                  <td>{w.batch_size}</td>
                  <td>{w.crops}</td>
                  <td>{w.detect_ms} ms</td>
                  <td>{w.embed_ms} ms</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
        <p className="muted small">
          Tất cả camera dùng chung các luồng này. Mỗi luồng có một YOLO (phát hiện người) và một MobileNetV2 (đặc
          trưng ngoại hình cho DeepSORT). Frame của nhiều camera được gom thành một lô cho YOLO, rồi ảnh người cắt từ
          mọi camera được gom thành một lô cho MobileNetV2. Đổi số luồng và tần suất trong{' '}
          <code>configs/app.yaml</code>.
        </p>

        <h2 style={{ marginTop: 20 }}>Hiệu năng từng camera</h2>
        <table className="table">
          <thead>
            <tr>
              <th>Camera</th>
              <th>Trạng thái</th>
              <th>Độ phân giải</th>
              <th>FPS camera</th>
              <th>FPS nhận dạng</th>
              <th>FPS hiển thị</th>
              <th>Vùng cấm</th>
            </tr>
          </thead>
          <tbody>
            {cameras.map((c) => (
              <tr key={c.id}>
                <td>{c.name}</td>
                <td>{c.status}</td>
                <td>{c.frame_size ? `${c.frame_size[0]}×${c.frame_size[1]}` : '-'}</td>
                <td>{c.fps_input}</td>
                <td>{c.fps_inference}</td>
                <td>{c.fps_output}</td>
                <td>{c.full_frame ? 'Toàn khung hình' : `${c.zones} vùng`}</td>
              </tr>
            ))}
          </tbody>
        </table>
        <p className="muted small">
          FPS nhận dạng thấp hơn FPS camera là bình thường: video vẫn hiển thị mượt theo FPS camera, khung nhận dạng
          được vẽ lại từ kết quả mới nhất.
        </p>
      </div>
    </div>
  )
}
