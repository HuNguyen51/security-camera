import { useEffect, useState } from 'react'
import { api } from '../api'

const MAX_EVENTS = 50

// Nhận thông số camera và sự kiện xâm nhập theo thời gian thực qua Server-Sent Events.
// EventSource tự kết nối lại nếu server khởi động lại.
export function useLiveData() {
  const [cameras, setCameras] = useState([])
  const [events, setEvents] = useState([])
  const [connected, setConnected] = useState(false)

  useEffect(() => {
    api.cameras().then(setCameras).catch(() => {})
    api.events(MAX_EVENTS).then(setEvents).catch(() => {})

    const source = new EventSource('/api/stream')
    source.onopen = () => setConnected(true)
    source.onerror = () => setConnected(false)
    source.addEventListener('stats', (e) => setCameras(JSON.parse(e.data)))
    source.addEventListener('intrusion', (e) => {
      const ev = JSON.parse(e.data)
      setEvents((prev) => [ev, ...prev.filter((x) => x.id !== ev.id)].slice(0, MAX_EVENTS))
    })
    source.addEventListener('intrusion_update', (e) => {
      const ev = JSON.parse(e.data)
      setEvents((prev) => prev.map((x) => (x.id === ev.id ? ev : x)))
    })
    return () => source.close()
  }, [])

  return { cameras, events, connected }
}
