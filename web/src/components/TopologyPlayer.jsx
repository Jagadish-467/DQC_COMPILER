import { useEffect, useState } from 'react'

const QPU_COORDS = {
  0: { x: 145, y: 105 },
  1: { x: 395, y: 105 },
  2: { x: 145, y: 275 },
  3: { x: 395, y: 275 },
}

const RING_LINKS = [
  [0, 1],
  [1, 3],
  [3, 2],
  [2, 0],
]

function getArcPath(srcPos, dstPos, idx = 0) {
  const dx = dstPos.x - srcPos.x
  const dy = dstPos.y - srcPos.y
  const mx = (srcPos.x + dstPos.x) / 2
  const my = (srcPos.y + dstPos.y) / 2
  const len = Math.hypot(dx, dy) || 1
  const offset = 36 + idx * 14
  const cx = mx - (dy / len) * offset
  const cy = my + (dx / len) * offset
  return {
    d: `M ${srcPos.x} ${srcPos.y} Q ${cx} ${cy} ${dstPos.x} ${dstPos.y}`,
    labelX: 0.25 * srcPos.x + 0.5 * cx + 0.25 * dstPos.x,
    labelY: 0.25 * srcPos.y + 0.5 * cy + 0.25 * dstPos.y,
  }
}

export default function TopologyPlayer({ history = [] }) {
  const [frameIdx, setFrameIdx] = useState(0)
  const [playing, setPlaying] = useState(history.length > 1)
  const [speedMs, setSpeedMs] = useState(320)

  useEffect(() => {
    if (!playing || history.length <= 1) return
    const timer = setInterval(() => {
      setFrameIdx((prev) => (prev + 1) % history.length)
    }, speedMs)
    return () => clearInterval(timer)
  }, [playing, history.length, speedMs])

  if (!history.length) {
    return (
      <div className="empty-state">
        <span>No routing cycles recorded for this circuit.</span>
      </div>
    )
  }

  const safeIdx = Math.min(frameIdx, history.length - 1)
  const state = history[safeIdx]
  const capacities = state.capacities || {}
  const teleports = state.teleports || []

  const radius = 44
  const circumference = 2 * Math.PI * radius

  return (
    <div className="topology-player">
      <div className="topology-stage">
        <svg viewBox="0 0 540 380" className="topology-svg" role="img" aria-label="4-QPU Ring Topology">
          <defs>
            <marker id="tele-arrow" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
              <path d="M 0 1 L 10 5 L 0 9 z" fill="#a78bfa" />
            </marker>
          </defs>

          {/* Macro Ring Interconnect Links */}
          {RING_LINKS.map(([u, v]) => (
            <line
              key={`${u}-${v}`}
              x1={QPU_COORDS[u].x}
              y1={QPU_COORDS[u].y}
              x2={QPU_COORDS[v].x}
              y2={QPU_COORDS[v].y}
              className="ring-link"
            />
          ))}

          {/* Active TeleData Routing Arcs */}
          {teleports.map(([qId, src, dst], idx) => {
            const srcPos = QPU_COORDS[src]
            const dstPos = QPU_COORDS[dst]
            if (!srcPos || !dstPos) return null
            const { d, labelX, labelY } = getArcPath(srcPos, dstPos, idx)
            return (
              <g key={`${qId}-${src}-${dst}-${idx}`}>
                <path
                  d={d}
                  fill="none"
                  stroke="#a78bfa"
                  strokeWidth="2.5"
                  strokeDasharray="6 4"
                  markerEnd="url(#tele-arrow)"
                  className="tele-arc"
                />
                <rect x={labelX - 18} y={labelY - 11} width="36" height="22" rx="6" fill="#1e1b4b" stroke="#a78bfa" strokeWidth="1.2" />
                <text x={labelX} y={labelY + 4} textAnchor="middle" fill="#ddd6fe" fontSize="11" fontWeight="600" fontFamily="JetBrains Mono, monospace">
                  Q{qId}
                </text>
              </g>
            )
          })}

          {/* QPU Nodes */}
          {Object.entries(QPU_COORDS).map(([idStr, pos]) => {
            const qpuId = Number(idStr)
            const density = capacities[qpuId] ?? capacities[idStr] ?? 0
            const pct = Math.round(density * 100)
            const isSaturated = density >= 0.85
            const isWarn = density >= 0.65 && !isSaturated
            const strokeColor = isSaturated ? '#ef4444' : isWarn ? '#f59e0b' : '#06b6d4'
            const dashOffset = circumference * (1 - Math.min(density, 1))

            return (
              <g key={qpuId} transform={`translate(${pos.x}, ${pos.y})`}>
                <circle r={radius + 6} fill="#0b0f17" stroke="rgba(255,255,255,0.06)" strokeWidth="1" />
                <circle r={radius} fill="none" stroke="rgba(255,255,255,0.08)" strokeWidth="6" />
                <circle
                  r={radius}
                  fill="none"
                  stroke={strokeColor}
                  strokeWidth="6"
                  strokeLinecap="round"
                  strokeDasharray={circumference}
                  strokeDashoffset={dashOffset}
                  transform="rotate(-90)"
                  style={{ transition: 'stroke-dashoffset 0.2s ease, stroke 0.2s ease' }}
                />
                <text y="-6" textAnchor="middle" fill="#e2e8f0" fontSize="13" fontWeight="700">
                  QPU {qpuId}
                </text>
                <text y="14" textAnchor="middle" fill={strokeColor} fontSize="15" fontWeight="700" fontFamily="JetBrains Mono, monospace">
                  {pct}%
                </text>
                {isSaturated && (
                  <text y={radius + 20} textAnchor="middle" fill="#f87171" fontSize="10" fontWeight="600">
                    SATURATED
                  </text>
                )}
              </g>
            )
          })}
        </svg>

        <div className="cycle-teleports-strip">
          <span className="strip-label">Cycle {state.cycle} TeleData:</span>
          {teleports.length === 0 ? (
            <span className="strip-empty">Local execution only (0 EPR)</span>
          ) : (
            teleports.map(([qId, src, dst], idx) => (
              <span key={idx} className="tele-chip">
                Q{qId}: QPU {src} → QPU {dst}
              </span>
            ))
          )}
        </div>
      </div>

      {/* Playback Controls */}
      <div className="player-controls">
        <div className="player-buttons">
          <button
            type="button"
            className="icon-btn"
            onClick={() => {
              setPlaying(false)
              setFrameIdx((prev) => (prev - 1 + history.length) % history.length)
            }}
            title="Previous Cycle"
          >
            ◀
          </button>
          <button
            type="button"
            className="btn-secondary play-btn"
            onClick={() => setPlaying((p) => !p)}
          >
            {playing ? 'Pause' : 'Play'}
          </button>
          <button
            type="button"
            className="icon-btn"
            onClick={() => {
              setPlaying(false)
              setFrameIdx((prev) => (prev + 1) % history.length)
            }}
            title="Next Cycle"
          >
            ▶
          </button>
        </div>

        <input
          type="range"
          min={0}
          max={Math.max(0, history.length - 1)}
          value={safeIdx}
          onChange={(e) => {
            setPlaying(false)
            setFrameIdx(Number(e.target.value))
          }}
          className="cycle-scrubber"
          aria-label="Cycle Scrubber"
        />

        <div className="player-meta">
          <span>
            {safeIdx + 1} / {history.length}
          </span>
          <select
            value={speedMs}
            onChange={(e) => setSpeedMs(Number(e.target.value))}
            className="speed-select"
            aria-label="Playback Speed"
          >
            <option value={600}>0.5x</option>
            <option value={320}>1x</option>
            <option value={160}>2x</option>
            <option value={80}>4x</option>
          </select>
        </div>
      </div>
    </div>
  )
}
