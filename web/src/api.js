// Các hàm gọi API của server Python

async function request(path, options = {}) {
  const res = await fetch(path, {
    headers: { 'Content-Type': 'application/json' },
    ...options,
  })
  const data = await res.json().catch(() => ({}))
  if (!res.ok) throw new Error(data.error || `Lỗi ${res.status}`)
  return data
}

export const api = {
  cameras: () => request('/api/cameras'),
  system: () => request('/api/system'),
  events: (limit = 30) => request(`/api/events?limit=${limit}`),
  zones: (cameraId) => request(`/api/cameras/${cameraId}/zones`),
  saveZones: (cameraId, zones, mode) =>
    request(`/api/cameras/${cameraId}/zones`, { method: 'PUT', body: JSON.stringify({ zones, mode }) }),
  alertSettings: () => request('/api/settings/alert'),
  saveAlertSettings: (data) => request('/api/settings/alert', { method: 'PUT', body: JSON.stringify(data) }),
  testEmail: () => request('/api/settings/alert/test', { method: 'POST' }),
}

export const streamUrl = (cameraId) => `/api/cameras/${cameraId}/stream`
export const snapshotUrl = (cameraId) => `/api/cameras/${cameraId}/snapshot?t=${Date.now()}`
export const eventImageUrl = (name) => `/api/snapshots/${encodeURIComponent(name)}`

// Trạng thái gửi thông báo của một sự kiện
export const NOTIFY_LABELS = {
  pending: { text: 'Đang gửi', tone: 'info' },
  sent: { text: 'Đã gửi email', tone: 'ok' },
  simulated: { text: 'Đã gửi (giả lập)', tone: 'ok' },
  failed: { text: 'Gửi lỗi', tone: 'danger' },
  no_recipient: { text: 'Chưa có email nhận', tone: 'warn' },
  disabled: { text: 'Thông báo đang tắt', tone: 'muted' },
  outside_schedule: { text: 'Ngoài khung giờ', tone: 'muted' },
  throttled: { text: 'Không gửi: vừa gửi email < 1 phút', tone: 'muted' },
}
