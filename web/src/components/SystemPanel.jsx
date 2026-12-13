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
            <dt>Email</dt>
            <dd>{system.email_mode === 'real' ? 'Gửi thật' : 'Giả lập'}</dd>
          </dl>
        )}
        <p className="muted small">
          Các thông số này chỉnh trong <code>configs/app.yaml</code> và có hiệu lực sau khi khởi động lại.
        </p>
      </div>

      <div className="panel">
        <h2>Hiệu năng từng camera</h2>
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
