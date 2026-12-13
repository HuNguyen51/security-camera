import { useEffect, useRef, useState } from 'react'
import { Camera, Check, RotateCcw, Save, Trash2, Undo2 } from 'lucide-react'
import { api, snapshotUrl } from '../api'

// Vẽ vùng cấm trực tiếp trên ảnh chụp của camera.
// Toạ độ được lưu theo kích thước gốc của khung hình, không phụ thuộc kích thước hiển thị.
export default function ZoneEditor({ cameras }) {
  const [cameraId, setCameraId] = useState(null)
  const [zones, setZones] = useState([])
  const [draft, setDraft] = useState([]) // các điểm của vùng đang vẽ
  const [image, setImage] = useState({ url: null, w: 0, h: 0 })
  const [dirty, setDirty] = useState(false)
  const [message, setMessage] = useState(null)
  const imgRef = useRef(null)

  useEffect(() => {
    if (!cameraId && cameras.length) setCameraId(cameras[0].id)
  }, [cameras, cameraId])

  const loadCamera = async (id) => {
    setDraft([])
    setDirty(false)
    setMessage(null)
    setImage({ url: snapshotUrl(id), w: 0, h: 0 })
    try {
      const data = await api.zones(id)
      setZones(data.zones)
    } catch (err) {
      setMessage({ tone: 'danger', text: err.message })
    }
  }

  useEffect(() => {
    if (cameraId) loadCamera(cameraId)
  }, [cameraId])

  const onImageLoad = (e) => {
    const { naturalWidth: w, naturalHeight: h } = e.currentTarget
    setImage((img) => ({ ...img, w, h }))
  }

  const addPoint = (e) => {
    if (!image.w) return
    const rect = e.currentTarget.getBoundingClientRect()
    const x = Math.round(((e.clientX - rect.left) / rect.width) * image.w)
    const y = Math.round(((e.clientY - rect.top) / rect.height) * image.h)
    setDraft((d) => [...d, [x, y]])
  }

  const finishZone = () => {
    if (draft.length < 3) return
    setZones((z) => [...z, { name: `Vùng ${z.length + 1}`, points: draft }])
    setDraft([])
    setDirty(true)
  }

  const removeZone = (index) => {
    setZones((z) => z.filter((_, i) => i !== index))
    setDirty(true)
  }

  const renameZone = (index, name) => {
    setZones((z) => z.map((zone, i) => (i === index ? { ...zone, name } : zone)))
    setDirty(true)
  }

  const save = async () => {
    try {
      const data = await api.saveZones(cameraId, zones)
      setZones(data.zones)
      setDirty(false)
      setMessage({ tone: 'ok', text: 'Đã lưu. Vùng cấm mới có hiệu lực ngay.' })
    } catch (err) {
      setMessage({ tone: 'danger', text: err.message })
    }
  }

  const toPoints = (pts) => pts.map((p) => p.join(',')).join(' ')

  return (
    <div className="zone-editor">
      <div className="panel">
        <div className="panel-head">
          <h2>Vẽ vùng cấm</h2>
          <select value={cameraId || ''} onChange={(e) => setCameraId(e.target.value)}>
            {cameras.map((c) => (
              <option key={c.id} value={c.id}>
                {c.name}
              </option>
            ))}
          </select>
        </div>
        <p className="muted small">
          Bấm lên ảnh để thêm từng điểm, sau đó bấm <b>Hoàn thành vùng</b> (cần ít nhất 3 điểm). Một người bị tính là
          xâm nhập khi <b>điểm chân</b> của họ nằm trong vùng.
        </p>

        <div className="zone-canvas">
          {image.url && <img ref={imgRef} src={image.url} alt="" onLoad={onImageLoad} />}
          {image.w > 0 && (
            <svg viewBox={`0 0 ${image.w} ${image.h}`} preserveAspectRatio="none" onClick={addPoint}>
              {zones.map((z, i) => (
                <g key={i}>
                  <polygon points={toPoints(z.points)} className="zone-poly" />
                  <text x={z.points[0][0] + 6} y={z.points[0][1] + 18} className="zone-label">
                    {z.name}
                  </text>
                </g>
              ))}
              {draft.length > 0 && <polyline points={toPoints(draft)} className="zone-draft" />}
              {draft.map(([x, y], i) => (
                <circle key={i} cx={x} cy={y} r={5} className="zone-point" />
              ))}
            </svg>
          )}
        </div>

        <div className="toolbar">
          <button className="btn" onClick={finishZone} disabled={draft.length < 3}>
            <Check size={16} /> Hoàn thành vùng
          </button>
          <button className="btn ghost" onClick={() => setDraft((d) => d.slice(0, -1))} disabled={!draft.length}>
            <Undo2 size={16} /> Bỏ điểm vừa vẽ
          </button>
          <button className="btn ghost" onClick={() => setImage({ url: snapshotUrl(cameraId), w: image.w, h: image.h })}>
            <Camera size={16} /> Chụp lại ảnh
          </button>
          <button className="btn ghost" onClick={() => loadCamera(cameraId)} disabled={!dirty}>
            <RotateCcw size={16} /> Huỷ thay đổi
          </button>
          <button className="btn primary" onClick={save} disabled={!dirty}>
            <Save size={16} /> Lưu
          </button>
        </div>
        {message && <p className={`notice ${message.tone}`}>{message.text}</p>}
      </div>

      <div className="panel zone-list">
        <h2>Danh sách vùng</h2>
        {zones.length === 0 && <p className="muted">Camera này chưa có vùng cấm nên sẽ không cảnh báo.</p>}
        {zones.map((z, i) => (
          <div key={i} className="zone-item">
            <input value={z.name} onChange={(e) => renameZone(i, e.target.value)} />
            <span className="muted small">{z.points.length} điểm</span>
            <button className="icon-btn danger" onClick={() => removeZone(i)} title="Xoá vùng">
              <Trash2 size={16} />
            </button>
          </div>
        ))}
        {dirty && <p className="notice warn">Có thay đổi chưa lưu.</p>}
      </div>
    </div>
  )
}
