import { useEffect, useMemo, useState } from 'react'
import './App.css'

const initialItems = []

function Icon({ name, size = 18 }) {
  const paths = {
    grid: 'M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z',
    database: 'M12 3c4.4 0 8 1.3 8 3s-3.6 3-8 3-8-1.3-8-3 3.6-3 8-3Zm-8 3v12c0 1.7 3.6 3 8 3s8-1.3 8-3V6M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3',
    server: 'M4 4h16v6H4zM4 14h16v6H4zM7 7h.01M7 17h.01M11 7h6M11 17h6',
    activity: 'M3 12h4l2-5 4 10 2-5h6',
    shield: 'M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10Zm-3-10 2 2 4-4',
    plus: 'M12 5v14M5 12h14',
    search: 'M21 21l-4.2-4.2M19 11a8 8 0 1 1-16 0 8 8 0 0 1 16 0',
    trash: 'M3 6h18M8 6V3h8v3M19 6l-1 15H6L5 6M10 11v6M14 11v6',
    edit: 'M12 20h9M16.5 3.5a2.1 2.1 0 0 1 3 3L8 18l-4 1 1-4z',
    refresh: 'M20 11a8 8 0 1 0-2.3 5.7M20 4v7h-7',
    logout: 'M10 17l5-5-5-5M15 12H3M21 3v18',
    cube: 'M12 2l9 5-9 5-9-5 9-5Zm-9 5v10l9 5 9-5V7M12 12v10',
  }
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      {paths[name].split('M').filter(Boolean).map((part, index) => (
        <path key={index} d={`M${part}`} />
      ))}
    </svg>
  )
}

function App() {
  const [status, setStatus] = useState(null)
  const [items, setItems] = useState(initialItems)
  const [events, setEvents] = useState([])
  const [metrics, setMetrics] = useState({ backend_up: 0, request_rate: 0, cpu_usage: 0, memory_usage: 0 })
  const [operations, setOperations] = useState({ containers: [], replica_target: 2 })
  const [services, setServices] = useState([])
  const [expandedService, setExpandedService] = useState(null)
  const [auth, setAuth] = useState({ authenticated: false, username: null })
  const [loginOpen, setLoginOpen] = useState(false)
  const [loginForm, setLoginForm] = useState({ username: '', password: '' })
  const [loginError, setLoginError] = useState('')
  const [activeTab, setActiveTab] = useState('Overview')
  const [search, setSearch] = useState('')
  const [modal, setModal] = useState(null)
  const [form, setForm] = useState({ title: '', description: '' })
  const [toast, setToast] = useState(null)
  const [loading, setLoading] = useState(true)
  const [apiError, setApiError] = useState('')
  const [loadHosts, setLoadHosts] = useState([])
  const [runningLoad, setRunningLoad] = useState(false)

  function notify(message, type = 'success') {
    setToast({ message, type })
  }

  async function refresh() {
    try {
      setApiError('')
      const [statusResponse, itemsResponse, eventsResponse, metricsResponse, operationsResponse, servicesResponse, authResponse] = await Promise.all([
        fetch('/api/status', { credentials: 'include' }),
        fetch('/api/items', { credentials: 'include' }),
        fetch('/api/events', { credentials: 'include' }),
        fetch('/api/metrics/summary', { credentials: 'include' }),
        fetch('/api/operations/summary', { credentials: 'include' }),
        fetch('/api/operations/services', { credentials: 'include' }),
        fetch('/api/auth/session', { credentials: 'include' }),
      ])
      if (!statusResponse.ok || !itemsResponse.ok) throw new Error('API unavailable')
      setStatus(await statusResponse.json())
      setItems(await itemsResponse.json())
      setEvents(await eventsResponse.json())
      setMetrics(await metricsResponse.json())
      setOperations(await operationsResponse.json())
      setServices(await servicesResponse.json())
      setAuth(await authResponse.json())
      setLoading(false)
    } catch (error) {
      setApiError(error.message)
      setLoading(false)
    }
  }

  useEffect(() => {
    refresh()
    const timer = window.setInterval(refresh, 4000)
    return () => window.clearInterval(timer)
  }, [])

  useEffect(() => {
    if (!toast) return
    const timer = window.setTimeout(() => setToast(null), 3200)
    return () => window.clearTimeout(timer)
  }, [toast])

  async function submitLogin(event) {
    event.preventDefault()
    setLoginError('')
    const response = await fetch('/api/auth/login', {
      method: 'POST',
      credentials: 'include',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(loginForm),
    })
    if (!response.ok) {
      setLoginError('Invalid administrator credentials')
      return
    }
    await response.json()
    setAuth({ authenticated: true, username: loginForm.username })
    setLoginOpen(false)
    setLoginForm({ username: '', password: '' })
    notify('Administrator session opened')
  }

  async function logout() {
    await fetch('/api/auth/logout', { method: 'POST', credentials: 'include' })
    setAuth({ authenticated: false, username: null })
    notify('Signed out')
  }

  async function saveItem(event) {
    event.preventDefault()
    const method = modal?.kind === 'edit' ? 'PUT' : 'POST'
    const url = modal?.kind === 'edit' ? `/api/items/${modal.item.id}` : '/api/items'
    const response = await fetch(url, {
      method,
      credentials: 'include',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(form),
    })
    if (!response.ok) {
      notify('Could not save the record', 'error')
      return
    }
    setModal(null)
    setForm({ title: '', description: '' })
    notify(modal?.kind === 'edit' ? 'Record updated' : 'Record created')
    refresh()
  }

  async function deleteItem(item) {
    if (!window.confirm(`Delete "${item.title}"?`)) return
    const response = await fetch(`/api/items/${item.id}`, { method: 'DELETE', credentials: 'include' })
    if (response.ok) {
      notify('Record deleted')
      refresh()
    }
  }

  async function resetDemo() {
    if (!auth.authenticated) {
      setLoginOpen(true)
      return
    }
    if (!window.confirm('Reset demo records to the five presentation scenarios?')) return
    const response = await fetch('/api/demo/reset', { method: 'POST', credentials: 'include' })
    if (response.ok) {
      notify('Demo data restored')
      refresh()
    } else {
      notify('Administrator authentication required', 'error')
      setLoginOpen(true)
    }
  }

  async function scaleBackend(replicas) {
    if (!auth.authenticated) {
      setLoginOpen(true)
      return
    }
    if (!window.confirm(`Request ${replicas} backend replicas?`)) return
    try {
      const response = await fetch(`/api/operations/scale?replicas=${replicas}`, {
        method: 'POST',
        credentials: 'include',
      })
      const result = await response.json().catch(() => null)
      if (!response.ok) {
        notify(result?.detail || `Scaling failed (HTTP ${response.status})`, 'error')
        return
      }
      notify(`Backend scaled to ${result.replicas} replicas`)
      await refresh()
    } catch (error) {
      notify(error.message || 'Could not reach the scaling API', 'error')
    }
  }

  async function recoverBackend() {
    if (!auth.authenticated) {
      setLoginOpen(true)
      return
    }
    if (!window.confirm('Stop one backend container to demonstrate automatic recovery?')) return
    try {
      const response = await fetch('/api/operations/recover', { method: 'POST', credentials: 'include' })
      const result = await response.json().catch(() => null)
      if (!response.ok) {
        notify(result?.detail || `Recovery failed (HTTP ${response.status})`, 'error')
        return
      }
      notify(`Recovered backend after stopping ${result.container}; ${result.replicas} replicas running`)
      await refresh()
    } catch (error) {
      notify(error.message || 'Could not reach the recovery API', 'error')
    }
  }

  async function runLoadTest() {
    if (runningLoad) return
    setRunningLoad(true)
    setLoadHosts([])
    const hostSet = new Set()
    try {
      for (let index = 0; index < 24; index += 1) {
        const response = await fetch('/api/status', { cache: 'no-store', credentials: 'include' })
        if (response.ok) {
          const payload = await response.json()
          hostSet.add(payload.hostname)
          setLoadHosts([...hostSet])
        }
        await new Promise((resolve) => window.setTimeout(resolve, 80))
      }
      notify(`Load test completed across ${hostSet.size} backend instance${hostSet.size === 1 ? '' : 's'}`)
    } finally {
      setRunningLoad(false)
      refresh()
    }
  }

  const filteredItems = useMemo(() => {
    const value = search.toLowerCase()
    return items.filter((item) =>
      (item.title + ' ' + item.description).toLowerCase().includes(value)
    )
  }, [items, search])

  const memoryMb = metrics.memory_usage / 1024 / 1024
  const onlineServices = services.filter((service) => service.status === 'online').length
  const serviceProgress = services.length ? (onlineServices / services.length) * 360 : 0
  const selectedService = services.find((service) => service.id === expandedService)
  const serviceActionLabels = {
    prometheus: 'Open scrape targets ↗',
    grafana: 'Open project dashboard ↗',
    database: 'Browse records →',
    cadvisor: 'View container metrics ↗',
    backend: 'Open API status ↗',
    nginx: 'Open health route ↗',
    frontend: 'Open application ↗',
  }

  function showService(serviceId) {
    setExpandedService((current) => current === serviceId ? null : serviceId)
  }

  function openServiceConsole(serviceId) {
    const destinations = {
      prometheus: 'http://localhost:9091/targets',
      grafana: 'http://localhost:3001/d/ag7d5ejwo51q8c/vss-resilient-stack',
      backend: 'http://localhost:8080/api/status',
      nginx: 'http://localhost:8080/health',
      frontend: 'http://localhost:8080',
      cadvisor: 'http://localhost:9091/graph?g0.expr=container_memory_usage_bytes',
    }
    if (serviceId === 'database') {
      setActiveTab('Records')
      return
    }
    if (destinations[serviceId]) window.open(destinations[serviceId], '_blank', 'noopener,noreferrer')
  }

  if (!auth.authenticated) {
    return (
      <div className="gate">
        <div className="gate-panel">
          <div className="gate-brand">
            <span className="brand-mark">V</span>
            <span><strong>VSS</strong><small>CONTROL CENTER</small></span>
          </div>
          <div className="gate-copy">
            <p className="section-label">SECURE ACCESS</p>
            <h1>Sign in to continue</h1>
            <p>Use your administrator credentials to access the VSS operations dashboard.</p>
          </div>
          <form className="gate-form" onSubmit={submitLogin}>
            <label>
              Username
              <input
                value={loginForm.username}
                onChange={(event) => setLoginForm({ ...loginForm, username: event.target.value })}
                autoComplete="username"
                autoFocus
                required
              />
            </label>
            <label>
              Password
              <input
                type="password"
                value={loginForm.password}
                onChange={(event) => setLoginForm({ ...loginForm, password: event.target.value })}
                autoComplete="current-password"
                required
              />
            </label>
            {loginError && <p className="form-error">{loginError}</p>}
            <button className="gate-submit" type="submit">Sign in</button>
          </form>
          <div className="gate-footer">
            <span><i /> Protected VSS environment</span>
            <span>Docker · FastAPI · PostgreSQL</span>
          </div>
        </div>
      </div>
    )
  }

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <button className="brand" onClick={() => setActiveTab('Overview')} aria-label="VSS overview">
          <span className="brand-mark">V</span>
          <span><strong>VSS</strong><small>CONTROL CENTER</small></span>
        </button>
        <nav>
          {[
            ['Overview', 'grid'],
            ['Records', 'database'],
            ['Operations', 'server'],
            ['Activity', 'activity'],
          ].map(([label, icon]) => (
            <button key={label} className={activeTab === label ? 'active' : ''} onClick={() => setActiveTab(label)}>
              <Icon name={icon} /><span>{label}</span>
            </button>
          ))}
        </nav>
        <div className="sidebar-footer">
          {auth.authenticated ? (
            <button className="account" onClick={logout}>
              <span className="avatar">{auth.username?.[0]?.toUpperCase()}</span>
              <span><strong>{auth.username}</strong><small>Administrator</small></span>
              <Icon name="logout" />
            </button>
          ) : (
            <button className="login-button" onClick={() => setLoginOpen(true)}>Administrator login</button>
          )}
        </div>
      </aside>

      <main>
        <header className="topbar">
          <div>
            <p className="breadcrumb">VSS LAB / {activeTab.toUpperCase()}</p>
            <h1>{activeTab}</h1>
          </div>
          <div className="top-actions">
            <span className={`live-status ${apiError ? 'offline' : ''}`}><i />{apiError ? 'API OFFLINE' : 'SYSTEM LIVE'}</span>
            <button className="icon-button" onClick={refresh} title="Refresh"><Icon name="refresh" /></button>
            {activeTab === 'Records' && (
              <button className="primary" onClick={() => { setForm({ title: '', description: '' }); setModal({ kind: 'create' }) }}>
                <Icon name="plus" /> New record
              </button>
            )}
          </div>
        </header>

        {apiError && (
          <div className="offline-banner">The API is currently unavailable. The system will retry automatically.</div>
        )}

        {activeTab === 'Overview' && (
          <div className="content">
            <section className="hero-card">
              <div>
                <p className="section-label">PLATFORM STATUS</p>
                <h2>Resilient service platform</h2>
                <p>{apiError ? 'The API is unavailable. Check the service status below.' : `${onlineServices} of ${services.length || 7} services are responding to live health checks.`}</p>
                <div className="hero-actions">
                  <button className="primary" onClick={() => setActiveTab('Operations')}><Icon name="server" /> Open operations</button>
                  <button className="quiet-button" onClick={() => setActiveTab('Records')}>Browse records <span>→</span></button>
                </div>
              </div>
              <div className="health-ring" style={{ '--progress': `${serviceProgress}deg` }}>
                <div><strong>{services.length ? `${onlineServices}/${services.length}` : '—'}</strong><span>services online</span></div>
              </div>
            </section>

            <section className="stats-grid">
              <button className="stat-card interactive-card" onClick={() => setActiveTab('Operations')} title="Open backend operations">
                <div className="stat-icon blue"><Icon name="server" /></div>
                <div><p>Backend replicas</p><strong>{operations.containers.length || Math.round(metrics.backend_up || 0)}</strong></div>
                <span className="trend good">manage →</span>
              </button>
              <button className="stat-card interactive-card" onClick={() => setActiveTab('Activity')} title="Open request and activity data">
                <div className="stat-icon teal"><Icon name="activity" /></div>
                <div><p>Request rate</p><strong>{metrics.request_rate.toFixed(1)}<small> req/s</small></strong></div>
                <span className="trend">activity →</span>
              </button>
              <button className="stat-card interactive-card" onClick={() => setActiveTab('Records')} title="Open stored records">
                <div className="stat-icon amber"><Icon name="database" /></div>
                <div><p>Stored records</p><strong>{status?.item_count ?? items.length}</strong></div>
                <span className="trend">browse →</span>
              </button>
              <button className="stat-card interactive-card" onClick={() => openServiceConsole('grafana')} title="View resource metrics in Grafana">
                <div className="stat-icon violet"><Icon name="cube" /></div>
                <div><p>Backend memory</p><strong>{metrics.memory_usage ? memoryMb.toFixed(0) : '—'}<small>{metrics.memory_usage ? ' MB' : ''}</small></strong></div>
                <span className="trend">Grafana ↗</span>
              </button>
            </section>

            <section className="dashboard-grid">
              <article className="panel traffic-panel">
                <div className="panel-head"><div><p className="section-label">TRAFFIC DISTRIBUTION</p><h3>Backend replicas</h3></div><button onClick={runLoadTest} disabled={runningLoad}>{runningLoad ? 'Running...' : 'Run load test'}</button></div>
                {operations.containers.length > 0 ? (
                  <div className="replica-list">
                    {operations.containers.map((container) => (
                      <div className="replica-row" key={container.id}>
                        <span className="replica-dot" />
                        <div><strong>{container.name}</strong><small>{container.status}</small></div>
                        <span className="replica-badge">RUNNING</span>
                      </div>
                    ))}
                  </div>
                ) : (
                  <div className="replica-list">
                    <div className="replica-row"><span className="replica-dot" /><div><strong>Backend replica A</strong><small>Waiting for live container data</small></div><span className="replica-badge">CHECKING</span></div>
                    <div className="replica-row"><span className="replica-dot" /><div><strong>Backend replica B</strong><small>Waiting for live container data</small></div><span className="replica-badge">CHECKING</span></div>
                  </div>
                )}
                {loadHosts.length > 0 && <div className="load-result"><strong>{loadHosts.length}</strong> unique instance{loadHosts.length === 1 ? '' : 's'} served during test</div>}
              </article>

              <article className="panel activity-panel">
                <div className="panel-head"><div><p className="section-label">LIVE ACTIVITY</p><h3>Recent events</h3></div></div>
                <div className="event-list">
                  {events.slice(0, 5).map((event) => (
                    <div className="event-row" key={event.id}>
                      <span className="event-dot" />
                      <div><strong>{event.action}</strong><small>{event.detail}</small></div>
                      <time>{new Date(event.timestamp * 1000).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}</time>
                    </div>
                  ))}
                  {events.length === 0 && <p className="empty-copy">No recent events.</p>}
                </div>
              </article>
            </section>

            <section className="service-section">
              <div className="service-section-heading">
                <div><p className="section-label">LIVE HEALTH CHECKS</p><h3>Project services</h3></div>
                <button onClick={refresh}><Icon name="refresh" /> Refresh checks</button>
              </div>
              <div className="service-strip">
              {services.map((service) => (
                <button key={service.id} className={`service-tile ${service.status} ${expandedService === service.id ? 'selected' : ''}`} onClick={() => showService(service.id)}>
                  <span className="service-state" />
                  <div><strong>{service.name}</strong><small>{service.status === 'online' ? 'Online' : 'Unavailable'}</small></div>
                  <span className="tile-arrow">↗</span>
                </button>
              ))}
              </div>
              {selectedService && (
                <article className="service-detail">
                  <div className={`service-state ${selectedService.status}`} />
                  <div><strong>{selectedService.name}</strong><span>{selectedService.detail}</span></div>
                  <button onClick={() => openServiceConsole(selectedService.id)}>
                    {serviceActionLabels[selectedService.id]}
                  </button>
                </article>
              )}
            </section>
          </div>
        )}

        {activeTab === 'Records' && (
          <div className="content">
            <section className="toolbar">
              <label className="search"><Icon name="search" /><input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search records..." /></label>
              <button onClick={resetDemo}>Reset demo data</button>
            </section>
            <section className="table-panel">
              <div className="table-head"><span>Record</span><span>Description</span><span>Status</span><span>Actions</span></div>
              {filteredItems.map((item) => (
                <div className="table-row" key={item.id}>
                  <div><span className="record-icon"><Icon name="database" size={16} /></span><strong>{item.title}</strong></div>
                  <span>{item.description || 'No description'}</span>
                  <span><b className="record-status">Stored</b></span>
                  <div className="row-actions">
                    <button title="Edit" onClick={() => { setForm({ title: item.title, description: item.description }); setModal({ kind: 'edit', item }) }}><Icon name="edit" /></button>
                    <button title="Delete" onClick={() => deleteItem(item)}><Icon name="trash" /></button>
                  </div>
                </div>
              ))}
              {filteredItems.length === 0 && <div className="empty-state"><Icon name="database" size={28} /><strong>No records found</strong><span>Create a record or change the search.</span></div>}
            </section>
          </div>
        )}

        {activeTab === 'Operations' && (
          <div className="content">
            <section className="operations-grid">
              <article className="panel">
                <p className="section-label">RESILIENCE TEST</p><h3>Container recovery</h3>
                <p>Stop one backend container and show Docker reschedule or restart behavior.</p>
                <button className="danger-button" onClick={recoverBackend}>Stop one backend container</button>
              </article>
              <article className="panel">
                <p className="section-label">HORIZONTAL SCALING</p><h3>Backend replicas</h3>
                <p>Request a replica count and observe Grafana update.</p>
                <div className="scale-buttons">{[1, 2, 3, 5].map((count) => <button key={count} onClick={() => scaleBackend(count)}>{count}×</button>)}</div>
              </article>
              <article className="panel">
                <p className="section-label">LOAD TEST</p><h3>Traffic distribution</h3>
                <p>Send 24 consecutive API requests and identify every replica that responds.</p>
                <button className="primary" onClick={runLoadTest} disabled={runningLoad}>{runningLoad ? 'Testing...' : 'Run 24 requests'}</button>
                {loadHosts.length > 0 && <div className="host-chips">{loadHosts.map((host) => <span key={host}>{host.slice(0, 12)}</span>)}</div>}
              </article>
              <article className="panel">
                <p className="section-label">OBSERVABILITY</p><h3>Monitoring consoles</h3>
                <p>Open live metrics and dashboards for the presentation.</p>
                <div className="external-links">
                  <a href="http://localhost:9091" target="_blank" rel="noreferrer">Prometheus <span>↗</span></a>
                  <a href="http://localhost:3001" target="_blank" rel="noreferrer">Grafana <span>↗</span></a>
                </div>
              </article>
            </section>
          </div>
        )}

        {activeTab === 'Activity' && (
          <div className="content">
            <section className="panel timeline-panel">
              <div className="panel-head"><div><p className="section-label">SYSTEM LOG</p><h3>Application activity</h3></div><button onClick={refresh}>Refresh</button></div>
              <div className="timeline">
                {events.map((event) => (
                  <div className="timeline-row" key={event.id}>
                    <span />
                    <div><strong>{event.action}</strong><p>{event.detail}</p></div>
                    <time>{new Date(event.timestamp * 1000).toLocaleString()}</time>
                  </div>
                ))}
                {events.length === 0 && <p className="empty-copy">No events have been recorded.</p>}
              </div>
            </section>
          </div>
        )}
      </main>

      {loginOpen && (
        <div className="modal-backdrop" onMouseDown={() => setLoginOpen(false)}>
          <form className="modal login-modal" onSubmit={submitLogin} onMouseDown={(event) => event.stopPropagation()}>
            <div className="modal-icon"><Icon name="shield" size={24} /></div>
            <p className="section-label">ADMINISTRATOR ACCESS</p>
            <h2>Sign in to operations</h2>
            <label>Username<input value={loginForm.username} onChange={(event) => setLoginForm({ ...loginForm, username: event.target.value })} autoFocus /></label>
            <label>Password<input type="password" value={loginForm.password} onChange={(event) => setLoginForm({ ...loginForm, password: event.target.value })} /></label>
            {loginError && <p className="form-error">{loginError}</p>}
            <button className="primary" type="submit">Open secure session</button>
          </form>
        </div>
      )}

      {modal && (
        <div className="modal-backdrop" onMouseDown={() => setModal(null)}>
          <form className="modal" onSubmit={saveItem} onMouseDown={(event) => event.stopPropagation()}>
            <p className="section-label">{modal.kind === 'edit' ? 'EDIT RECORD' : 'NEW RECORD'}</p>
            <h2>{modal.kind === 'edit' ? 'Update record' : 'Create record'}</h2>
            <label>Title<input value={form.title} onChange={(event) => setForm({ ...form, title: event.target.value })} required /></label>
            <label>Description<textarea value={form.description} onChange={(event) => setForm({ ...form, description: event.target.value })} rows="4" /></label>
            <div className="modal-actions"><button type="button" onClick={() => setModal(null)}>Cancel</button><button className="primary" type="submit">{modal.kind === 'edit' ? 'Save changes' : 'Create record'}</button></div>
          </form>
        </div>
      )}

      {toast && <div className={`toast ${toast.type}`}>{toast.message}</div>}
    </div>
  )
}

export default App
