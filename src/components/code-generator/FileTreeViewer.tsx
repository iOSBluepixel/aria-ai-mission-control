'use client'

import { useState, useMemo } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { ChevronRight, ChevronDown, File, Folder, FolderOpen, Copy, Check } from 'lucide-react'
import { cn } from '@/lib/utils'

// ── File icon colors by extension ────────────────────────────────────────────

const EXT_COLORS: Record<string, string> = {
  py: 'text-blue-400', ts: 'text-blue-400', tsx: 'text-cyan-400',
  js: 'text-yellow-400', jsx: 'text-yellow-400', json: 'text-amber-400',
  md: 'text-slate-300', yml: 'text-rose-400', yaml: 'text-rose-400',
  sql: 'text-emerald-400', css: 'text-violet-400', scss: 'text-violet-400',
  html: 'text-orange-400', env: 'text-amber-300', toml: 'text-amber-400',
  txt: 'text-slate-400', sh: 'text-emerald-300',
}

function getExtColor(path: string) {
  const ext = path.split('.').pop()?.toLowerCase() ?? ''
  return EXT_COLORS[ext] ?? 'text-slate-300'
}

// ── Build a tree from flat paths ──────────────────────────────────────────────

interface TreeNode {
  name: string
  path: string
  isDir: boolean
  children: TreeNode[]
}

function buildTree(files: string[]): TreeNode[] {
  const root: TreeNode[] = []
  const map: Record<string, TreeNode> = {}

  for (const filePath of files) {
    const parts = filePath.split('/')
    let current = root

    for (let i = 0; i < parts.length; i++) {
      const part = parts[i]
      const partPath = parts.slice(0, i + 1).join('/')
      const isDir = i < parts.length - 1

      if (!map[partPath]) {
        const node: TreeNode = { name: part, path: partPath, isDir, children: [] }
        map[partPath] = node
        current.push(node)
      }
      current = map[partPath].children
    }
  }

  // Sort: dirs first, then files, both alphabetically
  const sort = (nodes: TreeNode[]) => {
    nodes.sort((a, b) => {
      if (a.isDir !== b.isDir) return a.isDir ? -1 : 1
      return a.name.localeCompare(b.name)
    })
    nodes.forEach(n => { if (n.isDir) sort(n.children) })
  }
  sort(root)
  return root
}

// ── Single tree node ──────────────────────────────────────────────────────────

function TreeNodeRow({
  node,
  depth,
  selected,
  onSelect,
}: {
  node: TreeNode
  depth: number
  selected: string | null
  onSelect: (path: string) => void
}) {
  const [open, setOpen] = useState(depth < 2)

  if (node.isDir) {
    return (
      <div>
        <button
          onClick={() => setOpen(o => !o)}
          className="flex items-center gap-1.5 w-full text-left px-2 py-0.5 rounded hover:bg-white/5 text-muted-foreground hover:text-foreground transition-colors"
          style={{ paddingLeft: `${depth * 12 + 8}px` }}
        >
          {open ? <ChevronDown className="w-3 h-3 shrink-0" /> : <ChevronRight className="w-3 h-3 shrink-0" />}
          {open ? <FolderOpen className="w-3.5 h-3.5 shrink-0 text-amber-400" /> : <Folder className="w-3.5 h-3.5 shrink-0 text-amber-400/70" />}
          <span className="text-[11px] font-mono truncate">{node.name}</span>
        </button>
        <AnimatePresence>
          {open && (
            <motion.div
              initial={{ height: 0, opacity: 0 }}
              animate={{ height: 'auto', opacity: 1 }}
              exit={{ height: 0, opacity: 0 }}
              transition={{ duration: 0.15 }}
              className="overflow-hidden"
            >
              {node.children.map(child => (
                <TreeNodeRow key={child.path} node={child} depth={depth + 1} selected={selected} onSelect={onSelect} />
              ))}
            </motion.div>
          )}
        </AnimatePresence>
      </div>
    )
  }

  const isSelected = selected === node.path
  return (
    <button
      onClick={() => onSelect(node.path)}
      className={cn(
        'flex items-center gap-1.5 w-full text-left px-2 py-0.5 rounded transition-colors text-[11px] font-mono truncate',
        isSelected
          ? 'bg-cyan-glow/15 text-cyan-glow border-l-2 border-cyan-glow'
          : 'text-muted-foreground hover:bg-white/5 hover:text-foreground'
      )}
      style={{ paddingLeft: `${depth * 12 + 8}px` }}
    >
      <File className={cn('w-3 h-3 shrink-0', getExtColor(node.path))} />
      <span className="truncate">{node.name}</span>
    </button>
  )
}

// ── Code Viewer ───────────────────────────────────────────────────────────────

function CodeViewer({ path, content }: { path: string; content: string }) {
  const [copied, setCopied] = useState(false)

  const handleCopy = () => {
    navigator.clipboard.writeText(content)
    setCopied(true)
    setTimeout(() => setCopied(false), 2000)
  }

  const lines = content.split('\n')

  return (
    <div className="flex flex-col h-full overflow-hidden">
      {/* Header */}
      <div className="flex items-center justify-between px-4 py-2 border-b border-white/5 bg-white/3 shrink-0">
        <span className={cn('text-[11px] font-mono font-bold', getExtColor(path))}>{path}</span>
        <button
          onClick={handleCopy}
          className="flex items-center gap-1.5 text-[10px] font-mono text-muted-foreground hover:text-foreground transition-colors px-2 py-1 rounded hover:bg-white/5"
        >
          {copied ? <Check className="w-3 h-3 text-emerald-400" /> : <Copy className="w-3 h-3" />}
          {copied ? 'Copied!' : 'Copy'}
        </button>
      </div>
      {/* Code */}
      <div className="flex-1 overflow-auto custom-scrollbar">
        <table className="w-full border-collapse">
          <tbody>
            {lines.map((line, i) => (
              <tr key={i} className="hover:bg-white/3 group">
                <td className="select-none text-right pr-4 pl-4 text-[10px] font-mono text-white/20 group-hover:text-white/30 w-10 shrink-0 align-top pt-0.5">
                  {i + 1}
                </td>
                <td className="pr-4 pb-0 font-mono text-[11px] text-slate-300 whitespace-pre leading-5 align-top">
                  {line || ' '}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}

// ── Main Export ───────────────────────────────────────────────────────────────

interface FileTreeViewerProps {
  files: Record<string, string>
  isGenerating?: boolean
  projectName?: string
}

export function FileTreeViewer({ files, isGenerating, projectName }: FileTreeViewerProps) {
  const [selectedFile, setSelectedFile] = useState<string | null>(null)

  const filePaths = useMemo(() => Object.keys(files), [files])
  const tree = useMemo(() => buildTree(filePaths), [filePaths])

  // Auto-select first file
  const displayFile = selectedFile && files[selectedFile] ? selectedFile : filePaths[0] ?? null
  const displayContent = displayFile ? files[displayFile] : null

  if (filePaths.length === 0) {
    return (
      <div className="absolute inset-0 bg-black/95 flex flex-col items-center justify-center gap-3 text-center p-8">
        {isGenerating ? (
          <>
            <div className="w-10 h-10 rounded-full border-2 border-emerald-400/20 border-t-emerald-400 animate-spin" />
            <p className="text-xs font-mono text-muted-foreground">
              Agents are writing code...<br />
              Files will appear here as each module is completed.
            </p>
          </>
        ) : (
          <p className="text-xs font-mono text-muted-foreground/40 italic">
            Start a build to see generated files here.
          </p>
        )}
      </div>
    )
  }

  return (
    <div className="absolute inset-0 bg-black/95 flex overflow-hidden">
      {/* File Tree Panel */}
      <div className="w-56 shrink-0 border-r border-white/5 flex flex-col overflow-hidden">
        <div className="px-3 py-2 border-b border-white/5 bg-white/3 shrink-0">
          <p className="text-[10px] font-mono font-bold text-muted-foreground uppercase tracking-wider">
            {projectName ?? 'Project Files'}
          </p>
          <p className="text-[9px] font-mono text-muted-foreground/50 mt-0.5">
            {filePaths.length} files generated
          </p>
        </div>
        <div className="flex-1 overflow-y-auto py-1 custom-scrollbar">
          {tree.map(node => (
            <TreeNodeRow
              key={node.path}
              node={node}
              depth={0}
              selected={displayFile}
              onSelect={setSelectedFile}
            />
          ))}
          {isGenerating && (
            <div className="flex items-center gap-2 px-3 py-1.5 text-[10px] font-mono text-emerald-400/60">
              <div className="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-pulse" />
              Generating...
            </div>
          )}
        </div>
      </div>

      {/* Code Viewer Panel */}
      <div className="flex-1 overflow-hidden">
        {displayContent !== null ? (
          <CodeViewer path={displayFile!} content={displayContent} />
        ) : (
          <div className="h-full flex items-center justify-center text-muted-foreground/30 text-xs font-mono italic">
            Select a file to view its contents
          </div>
        )}
      </div>
    </div>
  )
}
