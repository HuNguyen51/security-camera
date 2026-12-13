import { useEffect, useState } from 'react'
import { Save, Send } from 'lucide-react'
import { api, NOTIFY_LABELS } from '../api'

export default function AlertSettings({ system }) {
  const [form, setForm] = useState(null)
  const [dirty, setDirty] = useState(false)
  const [message, setMessage] = useState(null)

  useEffect(() => {
    api.alertSettings().then(setForm).catch((err) => setMessage({ tone: 'danger', text: err.message }))
  }, [])

  if (!form) return <div className="panel">{message ? message.text : 'Đang tải cài đặt...'}</div>

  const change = (field, value) => {
    setForm((f) => ({ ...f, [field]: value }))
    setDirty(true)
  }

  const save = async () => {
    try {
      setForm(await api.saveAlertSettings(form))
      setDirty(false)
      setMessage({ tone: 'ok', text: 'Đã lưu cài đặt.' })
    } catch (err) {
      setMessage({ tone: 'danger', text: err.message })
    }
  }

  const test = async () => {
    try {
      const res = await api.testEmail()
      const label = NOTIFY_LABELS[res.status]?.text || res.status
      setMessage({ tone: res.status === 'failed' ? 'danger' : 'ok', text: `Kết quả gửi thử: ${label}` })
    } catch (err) {
      setMessage({ tone: 'danger', text: err.message })
    }
  }

  const realMode = system?.email_mode === 'real'

  return (
    <div className="panel settings">
      <h2>Cài đặt cảnh báo</h2>

      <div className={`notice ${realMode ? 'warn' : 'info'}`}>
        {realMode ? (
          <>Email đang ở chế độ <b>GỬI THẬT</b>.</>
        ) : (
          <>
            Email đang ở chế độ <b>giả lập</b>: hệ thống chỉ ghi nhận "đã gửi", không gửi thật. Để gửi thật, đặt{' '}
            <code>EMAIL_SEND_REAL=true</code> và thông tin SMTP trong file <code>.env</code> rồi khởi động lại.
          </>
        )}
      </div>

      <label className="toggle">
        <input
          type="checkbox"
          checked={form.enableNotifications}
          onChange={(e) => change('enableNotifications', e.target.checked)}
        />
        Gửi thông báo khi có xâm nhập
      </label>

      <label className="toggle">
        <input
          type="checkbox"
          checked={form.notifyAllDay}
          disabled={!form.enableNotifications}
          onChange={(e) => change('notifyAllDay', e.target.checked)}
        />
        Gửi cả ngày (bỏ qua khung giờ)
      </label>

      <div className={`time-range ${form.notifyAllDay || !form.enableNotifications ? 'disabled' : ''}`}>
        <span>Chỉ gửi từ</span>
        <input
          type="time"
          value={form.startTime}
          disabled={form.notifyAllDay || !form.enableNotifications}
          onChange={(e) => change('startTime', e.target.value)}
        />
        <span>đến</span>
        <input
          type="time"
          value={form.endTime}
          disabled={form.notifyAllDay || !form.enableNotifications}
          onChange={(e) => change('endTime', e.target.value)}
        />
        <span className="muted small">(ví dụ 22:00 đến 06:00 là khung giờ qua đêm)</span>
      </div>

      <label className="field">
        Email nhận cảnh báo
        <input
          type="email"
          placeholder="Để trống để dùng ALERT_EMAIL_TO trong .env"
          value={form.email}
          onChange={(e) => change('email', e.target.value)}
        />
      </label>

      <p className="muted small">
        Sự kiện xâm nhập luôn được lưu vào lịch sử. Các cài đặt trên chỉ quyết định có gửi thông báo hay không. Mỗi
        camera gửi tối đa một email mỗi phút để tránh spam.
      </p>

      <div className="toolbar">
        <button className="btn primary" onClick={save} disabled={!dirty}>
          <Save size={16} /> Lưu
        </button>
        <button className="btn ghost" onClick={test} disabled={dirty}>
          <Send size={16} /> Gửi email thử
        </button>
      </div>
      {message && <p className={`notice ${message.tone}`}>{message.text}</p>}
    </div>
  )
}
