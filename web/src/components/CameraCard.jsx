import { useState } from 'react'
import { Maximize2, Pause, Play, VideoOff } from 'lucide-react'
import { streamUrl } from '../api'

const STATUS = {
  online: 'Trực tuyến',
  connecting: 'Đang kết nối',
  offline: 'Mất tín hiệu',
  starting: 'Đang khởi động',
}

export default function CameraCard({ camera }) {
  const [playing, setPlaying] = useState(true)
  const alarm = camera.inside_count > 0

  const fullscreen = (e) => {
    const card = e.currentTarget.closest('.camera-card')
    card?.querySelector('img')?.requestFullscreen?.()
  }

  return (
    <div className={`camera-card ${alarm ? 'alarm' : ''}`}>
      <div className="camera-head">
        <h3>{camera.name}</h3>
        <span className={`badge ${camera.status === 'online' ? 'ok' : 'danger'}`}>
          {STATUS[camera.status] || camera.status}
        </span>
      </div>

      <div className="camera-view">
        {/* Luồng MJPEG: trình duyệt tự hiển thị, ngắt stream khi bấm tạm dừng (gỡ thẻ img) */}
        {playing && camera.status === 'online' ? (
          <img src={streamUrl(camera.id)} alt={camera.name} />
        ) : (
          <div className="camera-placeholder">
            <VideoOff size={40} />
            <span>{playing ? camera.error || 'Chưa có tín hiệu' : 'Đã tạm dừng'}</span>
          </div>
        )}
        {camera.full_frame && <div className="camera-warning">Vùng cấm: toàn khung hình</div>}
      </div>

      <div className="camera-foot">
        <span className="muted small">
          {camera.object_count} người · {camera.fps_inference} fps nhận dạng · {camera.alerts_today || 0} cảnh báo hôm nay
        </span>
        <div className="actions">
          <button className="icon-btn" onClick={() => setPlaying((p) => !p)} title={playing ? 'Tạm dừng' : 'Phát'}>
            {playing ? <Pause size={16} /> : <Play size={16} />}
          </button>
          <button className="icon-btn" onClick={fullscreen} title="Toàn màn hình">
            <Maximize2 size={16} />
          </button>
        </div>
      </div>
    </div>
  )
}
