import { useState } from 'react'
import { X } from 'lucide-react'
import { eventImageUrl, NOTIFY_LABELS } from '../api'

export default function EventList({ events }) {
  const [preview, setPreview] = useState(null)

  return (
    <aside className="events">
      <h2>Sự kiện gần đây</h2>
      {events.length === 0 && <p className="muted">Chưa có sự kiện xâm nhập nào.</p>}
      <ul>
        {events.map((ev) => {
          const notify = NOTIFY_LABELS[ev.notify_status] || { text: ev.notify_status, tone: 'muted' }
          return (
            <li key={ev.id} className="event">
              {ev.snapshot ? (
                <img src={eventImageUrl(ev.snapshot)} alt="" onClick={() => setPreview(ev)} loading="lazy" />
              ) : (
                <div className="event-noimg" />
              )}
              <div className="event-info">
                <strong>{ev.camera_name}</strong>
                <span className="muted small">
                  {ev.time} · ID {ev.track_id} · {(ev.confidence * 100).toFixed(0)}%
                </span>
                <span className={`badge ${notify.tone}`}>{notify.text}</span>
              </div>
            </li>
          )
        })}
      </ul>

      {preview && (
        <div className="modal" onClick={() => setPreview(null)}>
          <div className="modal-body" onClick={(e) => e.stopPropagation()}>
            <button className="icon-btn modal-close" onClick={() => setPreview(null)}>
              <X size={18} />
            </button>
            <img src={eventImageUrl(preview.snapshot)} alt="" />
            <p>
              {preview.camera_name} · {preview.time} · ID {preview.track_id}
            </p>
          </div>
        </div>
      )}
    </aside>
  )
}
