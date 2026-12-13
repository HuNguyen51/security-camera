import { useEffect, useRef, useState } from 'react'
import { Camera, Check, Maximize, PenTool, RotateCcw, Save, Trash2, Undo2 } from 'lucide-react'
import { api, snapshotUrl } from '../api'

// Vẽ vùng cấm trực tiếp trên ảnh chụp của camera.
// Toạ độ được lưu theo kích thước gốc của khung hình, không phụ thuộc kích thước hiển thị.
export default function ZoneEditor({ cameras }) {
  const [cameraId, setCameraId] = useState(null)
  const [zones, setZones] = useState([])
  const [mode, setMode] = useState('full_frame') // 'full_frame' | 'zones'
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
      setMode(data.mode)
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

  const drawing = mode === 'zones'
  const fullFrameActive = mode === 'full_frame' || zones.length === 0

  const changeMode = (value) => {
    setMode(value)
    setDraft([])
    setDirty(true)
  }

  const addPoint = (e) => {
    if (!image.w || !drawing) return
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
      const data = await api.saveZones(cameraId, zones, mode)
      setZones(data.zones)
      setMode(data.mode)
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
        <div className="mode-switch">
          <button className={`mode-option ${mode === 'full_frame' ? 'active' : ''}`} onClick={() => changeMode('full_frame')}>
            <Maximize size={18} />
            <div>
              <strong>Toàn khung hình</strong>
              <span>Bất kỳ ai xuất hiện trong camera đều bị cảnh báo</span>
            </div>
          </button>
          <button className={`mode-option ${mode === 'zones' ? 'active' : ''}`} onClick={() => changeMode('zones')}>
            <PenTool size={18} />
            <div>
              <strong>Vùng tự vẽ</strong>
              <span>Chỉ cảnh báo khi điểm chân của người nằm trong vùng đã vẽ</span>
            </div>
          </button>
        </div>

        {drawing ? (
          <p className="muted small">
            Bấm lên ảnh để thêm từng điểm, sau đó bấm <b>Hoàn thành vùng</b> (cần ít nhất 3 điểm).
          </p>
        ) : (
          <p className="muted small">
            Đang dùng toàn khung hình. Các vùng đã vẽ (nếu có) vẫn được giữ lại và sẽ dùng khi bạn chuyển sang "Vùng tự
            vẽ".
          </p>
        )}
        {drawing && zones.length === 0 && (
          <p className="notice warn">Chưa có vùng nào: cho tới khi bạn vẽ và lưu, hệ thống vẫn dùng toàn khung hình.</p>
        )}

        <div className="zone-canvas">
          {image.url && <img ref={imgRef} src={image.url} alt="" onLoad={onImageLoad} />}
          {image.w > 0 && (
            <svg
              viewBox={`0 0 ${image.w} ${image.h}`}
              preserveAspectRatio="none"
              onClick={addPoint}
              className={drawing ? '' : 'readonly'}
            >
              {fullFrameActive && <rect x={0} y={0} width={image.w} height={image.h} className="zone-full" />}
              {drawing && zones.map((z, i) => (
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
          <button className="btn" onClick={finishZone} disabled={!drawing || draft.length < 3}>
            <Check size={16} /> Hoàn thành vùng
          </button>
          <button className="btn ghost" onClick={() => setDraft((d) => d.slice(0, -1))} disabled={!drawing || !draft.length}>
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
        <p className="muted small">
          Đang áp dụng: <b>{fullFrameActive ? 'Toàn khung hình' : `${zones.length} vùng tự vẽ`}</b>
        </p>
        {zones.length === 0 && <p className="muted">Chưa vẽ vùng nào.</p>}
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
