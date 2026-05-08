// Color utility to avoid dynamic Tailwind class names (which don't work with JIT)
// Always use this instead of `text-${color}-glow` patterns

export const glowColors = {
  cyan: {
    text: 'text-cyan-glow',
    bg: 'bg-cyan-glow',
    border: 'border-cyan-glow',
    bgMuted: 'bg-cyan-glow/10',
    bgSubtle: 'bg-cyan-glow/5',
    borderMuted: 'border-cyan-glow/30',
    borderSubtle: 'border-cyan-glow/10',
    hex: '#22d3ee',
    oklch: 'oklch(0.75 0.15 195)',
  },
  emerald: {
    text: 'text-emerald-glow',
    bg: 'bg-emerald-glow',
    border: 'border-emerald-glow',
    bgMuted: 'bg-emerald-glow/10',
    bgSubtle: 'bg-emerald-glow/5',
    borderMuted: 'border-emerald-glow/30',
    borderSubtle: 'border-emerald-glow/10',
    hex: '#34d399',
    oklch: 'oklch(0.7 0.18 155)',
  },
  amber: {
    text: 'text-amber-glow',
    bg: 'bg-amber-glow',
    border: 'border-amber-glow',
    bgMuted: 'bg-amber-glow/10',
    bgSubtle: 'bg-amber-glow/5',
    borderMuted: 'border-amber-glow/30',
    borderSubtle: 'border-amber-glow/10',
    hex: '#fbbf24',
    oklch: 'oklch(0.78 0.15 80)',
  },
  rose: {
    text: 'text-rose-glow',
    bg: 'bg-rose-glow',
    border: 'border-rose-glow',
    bgMuted: 'bg-rose-glow/10',
    bgSubtle: 'bg-rose-glow/5',
    borderMuted: 'border-rose-glow/30',
    borderSubtle: 'border-rose-glow/10',
    hex: '#fb7185',
    oklch: 'oklch(0.7 0.2 20)',
  },
  violet: {
    text: 'text-violet-glow',
    bg: 'bg-violet-glow',
    border: 'border-violet-glow',
    bgMuted: 'bg-violet-glow/10',
    bgSubtle: 'bg-violet-glow/5',
    borderMuted: 'border-violet-glow/30',
    borderSubtle: 'border-violet-glow/10',
    hex: '#a78bfa',
    oklch: 'oklch(0.7 0.2 300)',
  },
} as const

export type GlowColor = keyof typeof glowColors

export function getGlowColor(color: string) {
  return glowColors[(color as GlowColor)] || glowColors.cyan
}
