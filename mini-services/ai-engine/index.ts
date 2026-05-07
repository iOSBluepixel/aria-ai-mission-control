import { spawn } from 'child_process'
import { readdirSync } from 'fs'
import { join } from 'path'

const PORT = 8080
const APP_DIR = join(import.meta.dir, 'app')

console.log(`[AI Engine] Starting FastAPI server on port ${PORT}...`)
console.log(`[AI Engine] App directory: ${APP_DIR}`)

// Start the Python FastAPI server
const python = spawn('python3', ['-m', 'uvicorn', 'app.main:app', '--host', '0.0.0.0', '--port', String(PORT), '--reload'], {
  cwd: join(import.meta.dir),
  env: {
    ...process.env,
    PYTHONPATH: join(import.meta.dir),
    AI_ENGINE_PORT: String(PORT),
  },
  stdio: ['pipe', 'pipe', 'pipe'],
})

python.stdout.on('data', (data: Buffer) => {
  const lines = data.toString().trim().split('\n')
  lines.forEach((line: string) => {
    if (line.trim()) console.log(`[AI Engine] ${line}`)
  })
})

python.stderr.on('data', (data: Buffer) => {
  const lines = data.toString().trim().split('\n')
  lines.forEach((line: string) => {
    if (line.trim()) console.error(`[AI Engine] ${line}`)
  })
})

python.on('close', (code: number) => {
  console.log(`[AI Engine] Process exited with code ${code}`)
  process.exit(code || 0)
})

python.on('error', (err: Error) => {
  console.error(`[AI Engine] Failed to start: ${err.message}`)
  process.exit(1)
})

// Graceful shutdown
process.on('SIGINT', () => {
  console.log('[AI Engine] Shutting down...')
  python.kill('SIGINT')
})

process.on('SIGTERM', () => {
  console.log('[AI Engine] Shutting down...')
  python.kill('SIGTERM')
})
