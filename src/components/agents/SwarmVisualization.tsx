'use client'

import { useMemo } from 'react'
import { motion } from 'framer-motion'
import { useMissionStore, type AgentStatus } from '@/stores/mission-store'

// Color map for SVG stroke / fill
const colorMap: Record<string, string> = {
  cyan: '#22d3ee',
  emerald: '#34d399',
  amber: '#fbbf24',
  rose: '#fb7185',
  violet: '#a78bfa',
}

const colorMapDim: Record<string, string> = {
  cyan: 'rgba(34,211,238,0.15)',
  emerald: 'rgba(52,211,153,0.15)',
  amber: 'rgba(251,191,36,0.15)',
  rose: 'rgba(251,113,133,0.15)',
  violet: 'rgba(167,139,250,0.15)',
}

const statusActive: Record<AgentStatus, boolean> = {
  idle: false,
  thinking: true,
  working: true,
  complete: false,
  error: true,
}

interface NodePosition {
  x: number
  y: number
  label: string
  color: string
  status: AgentStatus
  icon: string
}

export function SwarmVisualization() {
  const agents = useMissionStore((s) => s.agents)

  // Layout parameters
  const cx = 300
  const cy = 250
  const radius = 170

  // Compute agent node positions
  const nodes: NodePosition[] = useMemo(() => {
    return agents.map((agent, i) => {
      const angle = (2 * Math.PI * i) / agents.length - Math.PI / 2
      return {
        x: cx + radius * Math.cos(angle),
        y: cy + radius * Math.sin(angle),
        label: agent.name,
        color: agent.color,
        status: agent.status,
        icon: agent.icon,
      }
    })
  }, [agents])

  return (
    <div className="w-full flex items-center justify-center">
      <svg
        viewBox="0 0 600 500"
        className="w-full max-w-3xl h-auto"
        xmlns="http://www.w3.org/2000/svg"
      >
        <defs>
          {/* Glow filters */}
          <filter id="glow-cyan" x="-50%" y="-50%" width="200%" height="200%">
            <feGaussianBlur stdDeviation="4" result="blur" />
            <feFlood floodColor={colorMap.cyan} floodOpacity="0.6" />
            <feComposite in2="blur" operator="in" />
            <feMerge>
              <feMergeNode />
              <feMergeNode in="SourceGraphic" />
            </feMerge>
          </filter>
          <filter id="glow-emerald" x="-50%" y="-50%" width="200%" height="200%">
            <feGaussianBlur stdDeviation="4" result="blur" />
            <feFlood floodColor={colorMap.emerald} floodOpacity="0.6" />
            <feComposite in2="blur" operator="in" />
            <feMerge>
              <feMergeNode />
              <feMergeNode in="SourceGraphic" />
            </feMerge>
          </filter>
          <filter id="glow-amber" x="-50%" y="-50%" width="200%" height="200%">
            <feGaussianBlur stdDeviation="4" result="blur" />
            <feFlood floodColor={colorMap.amber} floodOpacity="0.6" />
            <feComposite in2="blur" operator="in" />
            <feMerge>
              <feMergeNode />
              <feMergeNode in="SourceGraphic" />
            </feMerge>
          </filter>
          <filter id="glow-rose" x="-50%" y="-50%" width="200%" height="200%">
            <feGaussianBlur stdDeviation="4" result="blur" />
            <feFlood floodColor={colorMap.rose} floodOpacity="0.6" />
            <feComposite in2="blur" operator="in" />
            <feMerge>
              <feMergeNode />
              <feMergeNode in="SourceGraphic" />
            </feMerge>
          </filter>
          <filter id="glow-violet" x="-50%" y="-50%" width="200%" height="200%">
            <feGaussianBlur stdDeviation="4" result="blur" />
            <feFlood floodColor={colorMap.violet} floodOpacity="0.6" />
            <feComposite in2="blur" operator="in" />
            <feMerge>
              <feMergeNode />
              <feMergeNode in="SourceGraphic" />
            </feMerge>
          </filter>

          {/* Central node glow */}
          <filter id="glow-center" x="-50%" y="-50%" width="200%" height="200%">
            <feGaussianBlur stdDeviation="8" result="blur" />
            <feFlood floodColor="#22d3ee" floodOpacity="0.5" />
            <feComposite in2="blur" operator="in" />
            <feMerge>
              <feMergeNode />
              <feMergeNode in="SourceGraphic" />
            </feMerge>
          </filter>

          {/* Radial gradient for background ambience */}
          <radialGradient id="bg-gradient" cx="50%" cy="50%" r="50%">
            <stop offset="0%" stopColor="rgba(34,211,238,0.05)" />
            <stop offset="100%" stopColor="transparent" />
          </radialGradient>
        </defs>

        {/* Background ambience */}
        <circle cx={cx} cy={cy} r={radius + 60} fill="url(#bg-gradient)" />

        {/* Connection lines with animated data flow */}
        {nodes.map((node, i) => {
          const isActive = statusActive[node.status]
          return (
            <g key={`line-${i}`}>
              {/* Base connection line */}
              <motion.line
                x1={cx}
                y1={cy}
                x2={node.x}
                y2={node.y}
                stroke={colorMap[node.color]}
                strokeWidth={1}
                strokeOpacity={0.2}
                initial={{ pathLength: 0 }}
                animate={{ pathLength: 1 }}
                transition={{ duration: 1, delay: i * 0.1 }}
              />
              {/* Animated data flow line */}
              {isActive && (
                <motion.line
                  x1={cx}
                  y1={cy}
                  x2={node.x}
                  y2={node.y}
                  stroke={colorMap[node.color]}
                  strokeWidth={2}
                  strokeOpacity={0.6}
                  strokeDasharray="6 14"
                  initial={{ strokeDashoffset: 20 }}
                  animate={{ strokeDashoffset: 0 }}
                  transition={{
                    duration: 1,
                    repeat: Infinity,
                    ease: 'linear',
                  }}
                />
              )}
            </g>
          )
        })}

        {/* Outer ring decoration */}
        <circle
          cx={cx}
          cy={cy}
          r={radius + 20}
          fill="none"
          stroke="rgba(34,211,238,0.08)"
          strokeWidth={1}
          strokeDasharray="4 8"
        />
        <circle
          cx={cx}
          cy={cy}
          r={radius - 20}
          fill="none"
          stroke="rgba(34,211,238,0.05)"
          strokeWidth={1}
          strokeDasharray="2 6"
        />

        {/* Agent nodes */}
        {nodes.map((node, i) => {
          const isActive = statusActive[node.status]
          return (
            <motion.g
              key={`node-${i}`}
              initial={{ opacity: 0, scale: 0 }}
              animate={{ opacity: 1, scale: 1 }}
              transition={{ duration: 0.5, delay: i * 0.1 + 0.3 }}
            >
              {/* Pulse ring for active agents */}
              {isActive && (
                <motion.circle
                  cx={node.x}
                  cy={node.y}
                  r={20}
                  fill="none"
                  stroke={colorMap[node.color]}
                  strokeWidth={1.5}
                  initial={{ r: 16, opacity: 0.6 }}
                  animate={{ r: 28, opacity: 0 }}
                  transition={{
                    duration: 1.5,
                    repeat: Infinity,
                    ease: 'easeOut',
                  }}
                />
              )}

              {/* Node background circle */}
              <motion.circle
                cx={node.x}
                cy={node.y}
                r={16}
                fill={colorMapDim[node.color]}
                stroke={colorMap[node.color]}
                strokeWidth={1.5}
                filter={`url(#glow-${node.color})`}
                animate={isActive ? { scale: [1, 1.1, 1] } : {}}
                transition={{
                  repeat: Infinity,
                  duration: 2,
                  ease: 'easeInOut',
                }}
              />

              {/* Node icon */}
              <text
                x={node.x}
                y={node.y + 5}
                textAnchor="middle"
                fontSize="14"
                style={{ pointerEvents: 'none' }}
              >
                {node.icon}
              </text>

              {/* Node label */}
              <text
                x={node.x}
                y={node.y + 34}
                textAnchor="middle"
                fontSize="9"
                fontFamily="monospace"
                fontWeight="bold"
                letterSpacing="0.1em"
                fill={colorMap[node.color]}
              >
                {node.label}
              </text>
            </motion.g>
          )
        })}

        {/* Central ORCHESTRATOR node */}
        <motion.g
          initial={{ opacity: 0, scale: 0 }}
          animate={{ opacity: 1, scale: 1 }}
          transition={{ duration: 0.6, delay: 0.1 }}
        >
          {/* Outer pulse ring */}
          <motion.circle
            cx={cx}
            cy={cy}
            r={32}
            fill="none"
            stroke="#22d3ee"
            strokeWidth={1}
            initial={{ r: 32, opacity: 0.4 }}
            animate={{ r: 46, opacity: 0 }}
            transition={{
              duration: 2,
              repeat: Infinity,
              ease: 'easeOut',
            }}
          />

          {/* Center node */}
          <motion.circle
            cx={cx}
            cy={cy}
            r={28}
            fill="rgba(34,211,238,0.08)"
            stroke="#22d3ee"
            strokeWidth={2}
            filter="url(#glow-center)"
            animate={{ scale: [1, 1.04, 1] }}
            transition={{
              repeat: Infinity,
              duration: 3,
              ease: 'easeInOut',
            }}
          />

          {/* Inner decorative ring */}
          <circle
            cx={cx}
            cy={cy}
            r={18}
            fill="none"
            stroke="rgba(34,211,238,0.3)"
            strokeWidth={0.5}
            strokeDasharray="3 3"
          >
            <animateTransform
              attributeName="transform"
              type="rotate"
              from={`0 ${cx} ${cy}`}
              to={`360 ${cx} ${cy}`}
              dur="20s"
              repeatCount="indefinite"
            />
          </circle>

          {/* Hexagon icon in center */}
          <text
            x={cx}
            y={cy + 1}
            textAnchor="middle"
            dominantBaseline="central"
            fontSize="16"
            fontFamily="monospace"
            fontWeight="bold"
            fill="#22d3ee"
          >
            ⬡
          </text>

          {/* ORCHESTRATOR label */}
          <text
            x={cx}
            y={cy + 50}
            textAnchor="middle"
            fontSize="10"
            fontFamily="monospace"
            fontWeight="bold"
            letterSpacing="0.15em"
            fill="#22d3ee"
          >
            ORCHESTRATOR
          </text>
        </motion.g>
      </svg>
    </div>
  )
}
