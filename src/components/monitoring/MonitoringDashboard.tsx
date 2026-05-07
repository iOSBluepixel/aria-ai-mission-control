'use client'

import { GpuMonitor } from './GpuMonitor'
import { TokenSpeed } from './TokenSpeed'
import { MemoryUsage } from './MemoryUsage'
import { SystemHealth } from './SystemHealth'
import { ActiveModels } from './ActiveModels'

export function MonitoringDashboard() {
  return (
    <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
      {/* GPU Monitor - top left */}
      <GpuMonitor />

      {/* Token Speed - top right */}
      <TokenSpeed />

      {/* Memory Usage - middle left */}
      <MemoryUsage />

      {/* System Health - middle right */}
      <SystemHealth />

      {/* Active Models - bottom full width on md, left column on sm */}
      <div className="md:col-span-2">
        <ActiveModels />
      </div>
    </div>
  )
}
