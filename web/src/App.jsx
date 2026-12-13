import { useEffect, useState } from 'react'
import { Bell, Map, Monitor, Settings2, ShieldAlert } from 'lucide-react'
import { api } from './api'
import { useLiveData } from './hooks/useLiveData'
import Dashboard from './components/Dashboard'
import ZoneEditor from './components/ZoneEditor'
import AlertSettings from './components/AlertSettings'
import SystemPanel from './components/SystemPanel'

const TABS = [
  { id: 'dashboard', label: 'Giám sát', icon: Monitor },
  { id: 'zones', label: 'Vùng cấm', icon: Map },
  { id: 'alerts', label: 'Cảnh báo', icon: Bell },
  { id: 'system', label: 'Hệ thống', icon: Settings2 },
]

export default function App() {
  const [tab, setTab] = useState('dashboard')
  const [system, setSystem] = useState(null)
  const { cameras, events, connected } = useLiveData()

  useEffect(() => {
    // thông tin hệ thống (luồng nhận dạng, MQTT) thay đổi theo thời gian nên làm mới mỗi 2 giây
    const load = () => api.system().then(setSystem).catch(() => {})
    load()
    const timer = setInterval(load, 2000)
    return () => clearInterval(timer)
  }, [])

  return (
    <div className="app">
      <header className="topbar">
        <div className="brand">
          <ShieldAlert size={22} />
          <span>Camera an ninh</span>
        </div>
        <nav className="tabs">
          {TABS.map(({ id, label, icon: Icon }) => (
            <button key={id} className={`tab ${tab === id ? 'active' : ''}`} onClick={() => setTab(id)}>
              <Icon size={16} />
              {label}
            </button>
          ))}
        </nav>
        <div className={`conn ${connected ? 'ok' : 'bad'}`}>
          <span className="dot" />
          {connected ? 'Đã kết nối server' : 'Mất kết nối server'}
        </div>
      </header>

      <main className="content">
        {tab === 'dashboard' && <Dashboard cameras={cameras} events={events} system={system} />}
        {tab === 'zones' && <ZoneEditor cameras={cameras} />}
        {tab === 'alerts' && <AlertSettings system={system} />}
        {tab === 'system' && <SystemPanel cameras={cameras} system={system} />}
      </main>
    </div>
  )
}
