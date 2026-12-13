import { Activity, AlertTriangle, Mail, Users } from 'lucide-react'
import CameraCard from './CameraCard'
import EventList from './EventList'

function StatCard({ icon: Icon, label, value, tone }) {
  return (
    <div className={`stat ${tone || ''}`}>
      <Icon size={22} />
      <div>
        <div className="stat-label">{label}</div>
        <div className="stat-value">{value}</div>
      </div>
    </div>
  )
}

export default function Dashboard({ cameras, events, system }) {
  const online = cameras.filter((c) => c.status === 'online').length
  const people = cameras.reduce((s, c) => s + c.object_count, 0)
  const inside = cameras.reduce((s, c) => s + c.inside_count, 0)
  const today = cameras.reduce((s, c) => s + (c.alerts_today || 0), 0)

  return (
    <div className="dashboard">
      <section className="stats">
        <StatCard icon={Activity} label="Camera hoạt động" value={`${online}/${cameras.length}`} />
        <StatCard icon={Users} label="Người đang thấy" value={people} />
        <StatCard
          icon={AlertTriangle}
          label="Xâm nhập hôm nay"
          value={inside > 0 ? `${today} (đang có ${inside})` : today}
          tone={inside > 0 ? 'danger' : ''}
        />
        <StatCard
          icon={Mail}
          label="Chế độ email"
          value={system ? (system.email_mode === 'real' ? 'Gửi thật' : 'Giả lập') : '...'}
        />
      </section>

      <div className="dashboard-body">
        <section className="camera-grid">
          {cameras.length === 0 && <p className="muted">Đang tải danh sách camera...</p>}
          {cameras.map((cam) => (
            <CameraCard key={cam.id} camera={cam} />
          ))}
        </section>
        <EventList events={events} />
      </div>
    </div>
  )
}
