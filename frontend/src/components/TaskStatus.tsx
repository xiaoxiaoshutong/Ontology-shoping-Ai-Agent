import type { TaskEvent } from '../types'

const NODE_META: Record<string, { label: string; color: string; dot: string }> = {
  supervisor: { label: 'Supervisor', color: 'text-violet-700', dot: 'bg-violet-500' },
  product_agent: { label: '商品 Agent', color: 'text-emerald-700', dot: 'bg-emerald-500' },
  order_agent: { label: '订单 Agent', color: 'text-blue-700', dot: 'bg-blue-500' },
  aftersales_agent: { label: '售后 Agent', color: 'text-amber-700', dot: 'bg-amber-500' },
  finalize: { label: '汇总', color: 'text-slate-700', dot: 'bg-slate-500' },
}

export function TaskStatus({ events, pending }: { events: TaskEvent[]; pending: boolean }) {
  if (!pending && events.length === 0) return null

  // 前两条是固定的系统事件；真正体现执行差异的是带 action 的结构化步骤
  const steps = events.filter((e) => e.action || e.node)
  const systemEvents = events.filter((e) => !e.action && !e.node)

  return (
    <div className="rounded-xl border border-slate-200 bg-white p-3 shadow-sm">
      <div className="mb-3 flex items-center gap-2 text-xs font-medium text-slate-500">
        <span className={`h-2 w-2 rounded-full ${pending ? 'animate-pulse bg-blue-500' : 'bg-slate-300'}`} />
        任务流转
        {steps.length > 0 && <span className="text-slate-400">· {steps.length} 个执行步骤</span>}
      </div>

      {systemEvents.length > 0 && (
        <div className="mb-2 flex gap-4 text-[11px] text-slate-400">
          {systemEvents.map((e, i) => (
            <span key={i}>{e.message ?? e.status}</span>
          ))}
        </div>
      )}

      <div className="space-y-2">
        {steps.map((event, i) => {
          const meta = NODE_META[event.node ?? ''] ?? {
            label: event.node ?? '系统',
            color: 'text-slate-700',
            dot: 'bg-slate-400',
          }
          return (
            <div key={i} className="flex gap-2.5">
              <div className="flex flex-col items-center">
                <span className={`mt-1 h-2 w-2 shrink-0 rounded-full ${meta.dot}`} />
                {i < steps.length - 1 && <span className="mt-1 h-full w-px flex-1 bg-slate-200" />}
              </div>
              <div className="min-w-0 flex-1 pb-1">
                <div className="flex items-baseline gap-2">
                  <span className="text-[10px] tabular-nums text-slate-400">{String(i + 1).padStart(2, '0')}</span>
                  <span className={`text-xs font-semibold ${meta.color}`}>{meta.label}</span>
                  <span className="text-xs font-medium text-slate-700">{event.action}</span>
                </div>
                {event.detail && (
                  <div className="mt-0.5 break-words text-[11px] leading-relaxed text-slate-500">
                    依据：{event.detail}
                  </div>
                )}
                {event.message && (
                  <div className="mt-0.5 break-words rounded bg-slate-50 px-2 py-1 text-[11px] leading-relaxed text-slate-700">
                    → {event.message}
                  </div>
                )}
              </div>
            </div>
          )
        })}
        {pending && steps.length === 0 && (
          <div className="text-xs text-slate-400">Agent 正在处理…</div>
        )}
      </div>
    </div>
  )
}
