import { useEffect, useMemo, useRef, useState } from 'react'
import TopologyPlayer from './components/TopologyPlayer'

const API_BASE = import.meta.env.VITE_API_URL || ''

const PRESET_CIRCUITS = {
  qft16: {
    label: 'QFT-16 (Default)',
    qasm: '',
  },
  ring8: {
    label: '8Q Entangled Ring',
    qasm: `OPENQASM 2.0;
include "qelib1.inc";

qreg q[8];
creg c[8];

h q[0]; h q[1]; h q[2]; h q[3];
h q[4]; h q[5]; h q[6]; h q[7];

cx q[0], q[1];
cx q[2], q[3];
cx q[4], q[5];
cx q[6], q[7];

cx q[1], q[2];
cx q[3], q[4];
cx q[5], q[6];
cx q[7], q[0];

rz(0.5) q[1]; rz(0.5) q[3]; rz(0.5) q[5]; rz(0.5) q[7];

cx q[0], q[1];
cx q[2], q[3];
cx q[4], q[5];
cx q[6], q[7];

measure q[0] -> c[0];
measure q[1] -> c[1];
measure q[2] -> c[2];
measure q[3] -> c[3];
measure q[4] -> c[4];
measure q[5] -> c[5];
measure q[6] -> c[6];
measure q[7] -> c[7];`,
  },
  qft4: {
    label: '4Q QFT',
    qasm: `OPENQASM 2.0;
include "qelib1.inc";

qreg q[4];
creg c[4];

h q[0];
cu1(pi/2) q[1], q[0];
cu1(pi/4) q[2], q[0];
cu1(pi/8) q[3], q[0];
h q[1];
cu1(pi/2) q[2], q[1];
cu1(pi/4) q[3], q[1];
h q[2];
cu1(pi/2) q[3], q[2];
h q[3];

measure q[0] -> c[0];
measure q[1] -> c[1];
measure q[2] -> c[2];
measure q[3] -> c[3];`,
  },
  ghz8: {
    label: '8Q GHZ',
    qasm: `OPENQASM 2.0;
include "qelib1.inc";

qreg q[8];
creg c[8];

h q[0];
cx q[0], q[1];
cx q[1], q[2];
cx q[2], q[3];
cx q[3], q[4];
cx q[4], q[5];
cx q[5], q[6];
cx q[6], q[7];

measure q[0] -> c[0];
measure q[7] -> c[7];`,
  },
}

function classifyLogLine(line) {
  if (line.includes('DEADLOCK')) return 'log-deadlock'
  if (line.includes('[Network]') || line.includes('=> Routing')) return 'log-network'
  if (line.includes('[Cycle')) return 'log-cycle'
  if (line.includes('[+]') || line.includes('Reduced by')) return 'log-success'
  if (line.includes('[!]')) return 'log-warn'
  return 'log-default'
}

export default function App() {
  const [qasm, setQasm] = useState('')
  const [benchmark, setBenchmark] = useState(true)
  const [verbose, setVerbose] = useState(true)
  const [animate, setAnimate] = useState(false)

  const [apiStatus, setApiStatus] = useState('checking')
  const [loading, setLoading] = useState(false)
  const [compileMs, setCompileMs] = useState(null)
  const [result, setResult] = useState(null)
  const [error, setError] = useState(null)

  const [activeTab, setActiveTab] = useState('topology')
  const [logFilter, setLogFilter] = useState('all')
  const [copied, setCopied] = useState(false)

  const fileInputRef = useRef(null)
  const gutterRef = useRef(null)

  useEffect(() => {
    let active = true
    const checkHealth = async () => {
      try {
        const res = await fetch(`${API_BASE}/api/health`)
        if (active) setApiStatus(res.ok ? 'online' : 'offline')
      } catch {
        if (active) setApiStatus('offline')
      }
    }
    checkHealth()
    const timer = setInterval(checkHealth, 15000)
    return () => {
      active = false
      clearInterval(timer)
    }
  }, [])

  const lineCount = useMemo(() => {
    const count = (qasm || '// Default 16-qubit QFT').split('\n').length
    return Math.max(count, 16)
  }, [qasm])

  const filteredLogLines = useMemo(() => {
    if (!result?.logs) return []
    const lines = result.logs.split('\n')
    if (logFilter === 'network') {
      return lines.filter(
        (l) => l.includes('[Network]') || l.includes('=> Routing') || l.includes('[Cycle') || l.includes('DEADLOCK')
      )
    }
    if (logFilter === 'deadlock') {
      return lines.filter((l) => l.includes('DEADLOCK') || l.includes('[!]'))
    }
    return lines
  }, [result, logFilter])

  const handleCompile = async () => {
    setLoading(true)
    setError(null)
    setCopied(false)
    const t0 = performance.now()
    try {
      const response = await fetch(`${API_BASE}/api/compile`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ qasm, benchmark, verbose, animate }),
      })
      const data = await response.json()
      if (!response.ok) {
        throw new Error(data.detail || 'Failed to compile circuit')
      }
      setCompileMs(Math.round(performance.now() - t0))
      setResult(data)
      setApiStatus('online')
    } catch (err) {
      setError(err.message || 'Unable to reach compiler backend')
    } finally {
      setLoading(false)
    }
  }

  const handleEditorKeyDown = (e) => {
    if ((e.metaKey || e.ctrlKey) && e.key === 'Enter') {
      e.preventDefault()
      if (!loading) handleCompile()
    }
  }

  const handleFileUpload = (e) => {
    const file = e.target.files?.[0]
    if (!file) return
    const reader = new FileReader()
    reader.onload = (ev) => {
      if (typeof ev.target?.result === 'string') {
        setQasm(ev.target.result)
        setError(null)
      }
    }
    reader.readAsText(file)
    e.target.value = ''
  }

  const handleCopyLogs = async () => {
    if (!result?.logs) return
    await navigator.clipboard.writeText(result.logs)
    setCopied(true)
    setTimeout(() => setCopied(false), 2000)
  }

  const handleDownloadGif = () => {
    if (!result?.animation) return
    const link = document.createElement('a')
    link.href = `data:image/gif;base64,${result.animation}`
    link.download = 'execution_trace.gif'
    link.click()
  }

  const metrics = result?.metrics

  return (
    <div className="workbench">
      {/* Top Command Bar */}
      <header className="topbar">
        <div className="brand">
          <div className="brand-mark">DQC</div>
          <div>
            <h1>Distributed Quantum Compiler</h1>
            <p className="brand-sub">4×16 QPU Ring · Lookahead Greedy Scheduler · Max 64 Qubits</p>
          </div>
        </div>

        <div className="topbar-actions">
          <span className={`status-badge status-${apiStatus}`}>
            <span className="status-dot" />
            {apiStatus === 'online' ? 'Engine Online' : apiStatus === 'offline' ? 'Engine Offline' : 'Connecting'}
          </span>
          <button className="btn-compile-top" onClick={handleCompile} disabled={loading}>
            {loading ? (
              <>
                <span className="loader" /> Compiling...
              </>
            ) : (
              <>
                <span>▶</span> Compile <kbd>⌘↵</kbd>
              </>
            )}
          </button>
        </div>
      </header>

      {/* Main Split Workbench */}
      <main className="workspace-grid">
        {/* Left Pane: Circuit Studio */}
        <section className="panel studio-panel">
          <div className="panel-header">
            <div className="panel-title">
              <span className="title-accent">&lt;/&gt;</span> OpenQASM Circuit Studio
            </div>
            <div className="panel-actions">
              <button type="button" className="btn-secondary" onClick={() => fileInputRef.current?.click()}>
                Upload .qasm
              </button>
              <input
                ref={fileInputRef}
                type="file"
                accept=".qasm,.txt"
                style={{ display: 'none' }}
                onChange={handleFileUpload}
              />
            </div>
          </div>

          <div className="preset-bar">
            {Object.entries(PRESET_CIRCUITS).map(([key, preset]) => (
              <button
                key={key}
                type="button"
                className={`preset-btn ${qasm === preset.qasm ? 'active' : ''}`}
                onClick={() => {
                  setQasm(preset.qasm)
                  setError(null)
                }}
              >
                {preset.label}
              </button>
            ))}
          </div>

          <div className="editor-wrapper">
            <div className="line-gutter" ref={gutterRef} aria-hidden="true">
              {Array.from({ length: lineCount }, (_, i) => (
                <div key={i + 1}>{i + 1}</div>
              ))}
            </div>
            <textarea
              className="code-editor"
              spellCheck={false}
              placeholder="// Paste OpenQASM 2.0 or 3.0 code here...&#10;// Leave blank to compile the default 16-qubit QFT benchmark."
              value={qasm}
              onChange={(e) => setQasm(e.target.value)}
              onKeyDown={handleEditorKeyDown}
              onScroll={(e) => {
                if (gutterRef.current) gutterRef.current.scrollTop = e.target.scrollTop
              }}
            />
          </div>

          <div className="studio-footer">
            <div className="options-row">
              <label className="toggle-item">
                <input type="checkbox" checked={benchmark} onChange={(e) => setBenchmark(e.target.checked)} />
                <span>Baseline Compare</span>
              </label>
              <label className="toggle-item">
                <input type="checkbox" checked={verbose} onChange={(e) => setVerbose(e.target.checked)} />
                <span>Verbose Trace</span>
              </label>
              <label className="toggle-item" title="Slower: renders Matplotlib GIF on server">
                <input type="checkbox" checked={animate} onChange={(e) => setAnimate(e.target.checked)} />
                <span>Export GIF</span>
              </label>
            </div>

            <button className="btn-primary" onClick={handleCompile} disabled={loading}>
              {loading ? (
                <>
                  <span className="loader" /> Running Scheduler...
                </>
              ) : (
                'Run Topology-Aware Compilation'
              )}
            </button>

            {error && <div className="error-banner">{error}</div>}
          </div>
        </section>

        {/* Right Pane: Telemetry & Interactive Visualizer */}
        <section className="panel telemetry-panel">
          {/* 4-Card KPI Strip */}
          <div className="kpi-strip">
            <div className="kpi-card">
              <span className="kpi-label">Latency Makespan</span>
              <div className="kpi-main">
                <strong className="kpi-val cyan">
                  {metrics ? `${metrics.smart_latency.toLocaleString()} ns` : '—'}
                </strong>
                {metrics?.latency_reduction != null && (
                  <span className="kpi-delta positive">-{metrics.latency_reduction.toFixed(1)}%</span>
                )}
              </div>
              <span className="kpi-sub">
                {metrics?.base_latency != null ? `Baseline: ${metrics.base_latency.toLocaleString()} ns` : 'Run with Baseline to compare'}
              </span>
            </div>

            <div className="kpi-card">
              <span className="kpi-label">EPR Consumption</span>
              <div className="kpi-main">
                <strong className="kpi-val violet">
                  {metrics ? `${metrics.smart_epr} pairs` : '—'}
                </strong>
                {metrics?.epr_reduction != null && (
                  <span className="kpi-delta positive">-{metrics.epr_reduction.toFixed(1)}%</span>
                )}
              </div>
              <span className="kpi-sub">
                {metrics?.base_epr != null ? `Baseline: ${metrics.base_epr} pairs` : 'Cross-QPU Bell pairs'}
              </span>
            </div>

            <div className="kpi-card">
              <span className="kpi-label">Circuit Profile</span>
              <div className="kpi-main">
                <strong className="kpi-val">
                  {metrics ? `${metrics.num_qubits}Q · ${metrics.gate_count}G` : '—'}
                </strong>
              </div>
              <span className="kpi-sub">
                {metrics ? `${metrics.cycles} routing cycles` : 'DAGOpNodes'}
              </span>
            </div>

            <div className="kpi-card">
              <span className="kpi-label">Compile Time</span>
              <div className="kpi-main">
                <strong className="kpi-val">
                  {compileMs != null ? `${compileMs} ms` : '—'}
                </strong>
              </div>
              <span className="kpi-sub">End-to-end roundtrip</span>
            </div>
          </div>

          {/* Tab Navigation */}
          <div className="tabs-bar">
            <div className="tabs-list">
              <button
                type="button"
                className={`tab-btn ${activeTab === 'topology' ? 'active' : ''}`}
                onClick={() => setActiveTab('topology')}
              >
                Topology Trace
              </button>
              <button
                type="button"
                className={`tab-btn ${activeTab === 'benchmark' ? 'active' : ''}`}
                onClick={() => setActiveTab('benchmark')}
              >
                Benchmark Comparison
              </button>
              <button
                type="button"
                className={`tab-btn ${activeTab === 'logs' ? 'active' : ''}`}
                onClick={() => setActiveTab('logs')}
              >
                Execution Log
              </button>
            </div>

            {result?.animation && (
              <button type="button" className="btn-secondary" onClick={handleDownloadGif}>
                Download GIF
              </button>
            )}
          </div>

          {/* Tab Body */}
          <div className="tab-body">
            {!result && !loading && (
              <div className="empty-state">
                <div className="empty-icon">◈</div>
                <p>Select a preset or paste OpenQASM, then press <strong>Compile</strong> to inspect live QPU routing.</p>
              </div>
            )}

            {result && activeTab === 'topology' && (
              <TopologyPlayer key={compileMs} history={result.history} />
            )}

            {result && activeTab === 'benchmark' && (
              <div className="benchmark-view">
                {metrics?.base_latency == null ? (
                  <div className="empty-state">
                    <span>Enable <strong>Baseline Compare</strong> and recompile to view side-by-side comparison bars.</span>
                  </div>
                ) : (
                  <>
                    <div className="chart-block">
                      <div className="chart-header">
                        <span>Total Latency Makespan (ns)</span>
                        <span className="kpi-delta positive">{metrics.latency_reduction.toFixed(1)}% faster</span>
                      </div>
                      <div className="bar-row">
                        <span className="bar-label">Network-Blind Baseline</span>
                        <div className="bar-track">
                          <div className="bar-fill base" style={{ width: '100%' }} />
                        </div>
                        <span className="bar-val">{metrics.base_latency.toLocaleString()} ns</span>
                      </div>
                      <div className="bar-row">
                        <span className="bar-label">Topology-Aware</span>
                        <div className="bar-track">
                          <div
                            className="bar-fill smart-cyan"
                            style={{
                              width: `${Math.max(4, (metrics.smart_latency / Math.max(metrics.base_latency, 1)) * 100)}%`,
                            }}
                          />
                        </div>
                        <span className="bar-val">{metrics.smart_latency.toLocaleString()} ns</span>
                      </div>
                    </div>

                    <div className="chart-block">
                      <div className="chart-header">
                        <span>EPR Entanglement Pairs Consumed</span>
                        <span className="kpi-delta positive">{metrics.epr_reduction.toFixed(1)}% saved</span>
                      </div>
                      <div className="bar-row">
                        <span className="bar-label">Network-Blind Baseline</span>
                        <div className="bar-track">
                          <div className="bar-fill base" style={{ width: metrics.base_epr > 0 ? '100%' : '0%' }} />
                        </div>
                        <span className="bar-val">{metrics.base_epr} pairs</span>
                      </div>
                      <div className="bar-row">
                        <span className="bar-label">Topology-Aware</span>
                        <div className="bar-track">
                          <div
                            className="bar-fill smart-violet"
                            style={{
                              width:
                                metrics.base_epr > 0
                                  ? `${Math.max(4, (metrics.smart_epr / metrics.base_epr) * 100)}%`
                                  : '0%',
                            }}
                          />
                        </div>
                        <span className="bar-val">{metrics.smart_epr} pairs</span>
                      </div>
                    </div>

                    {result.animation && (
                      <div className="gif-preview-card">
                        <div className="chart-header">
                          <span>Rendered GIF Artifact</span>
                          <button type="button" className="btn-secondary" onClick={handleDownloadGif}>
                            Download GIF
                          </button>
                        </div>
                        <img src={`data:image/gif;base64,${result.animation}`} alt="Execution Trace GIF" className="gif-img" />
                      </div>
                    )}
                  </>
                )}
              </div>
            )}

            {result && activeTab === 'logs' && (
              <div className="logs-view">
                <div className="logs-toolbar">
                  <div className="filter-pills">
                    <button
                      type="button"
                      className={`preset-btn ${logFilter === 'all' ? 'active' : ''}`}
                      onClick={() => setLogFilter('all')}
                    >
                      All
                    </button>
                    <button
                      type="button"
                      className={`preset-btn ${logFilter === 'network' ? 'active' : ''}`}
                      onClick={() => setLogFilter('network')}
                    >
                      Network & TeleData
                    </button>
                    <button
                      type="button"
                      className={`preset-btn ${logFilter === 'deadlock' ? 'active' : ''}`}
                      onClick={() => setLogFilter('deadlock')}
                    >
                      Deadlocks
                    </button>
                  </div>
                  <button type="button" className="btn-secondary" onClick={handleCopyLogs}>
                    {copied ? 'Copied!' : 'Copy Logs'}
                  </button>
                </div>

                <div className="logs-container">
                  {filteredLogLines.length === 0 ? (
                    <div className="log-default">No log lines match the selected filter.</div>
                  ) : (
                    filteredLogLines.map((line, i) => (
                      <div key={i} className={`log-line ${classifyLogLine(line)}`}>
                        {line || '\u00A0'}
                      </div>
                    ))
                  )}
                </div>
              </div>
            )}
          </div>
        </section>
      </main>
    </div>
  )
}
