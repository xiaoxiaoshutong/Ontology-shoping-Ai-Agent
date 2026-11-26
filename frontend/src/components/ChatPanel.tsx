import { useEffect, useRef, useState } from 'react'
import { useWebSocket } from '../hooks/useWebSocket'
import type { ChatMessage } from '../types'
import { MessageBubble } from './MessageBubble'
import { TaskStatus } from './TaskStatus'

const SUGGESTIONS = [
  '订单 A1024 可以退货吗？',
  '查一下订单 A1024 的状态',
  'SKU-1001 的库存和销售趋势，要不要补货',
  '我要转人工客服',
]

export function ChatPanel() {
  const { connected, events, finalAnswer, pending, send } = useWebSocket()
  const [messages, setMessages] = useState<ChatMessage[]>([])
  const [input, setInput] = useState('')
  const bottomRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages, events, finalAnswer])

  useEffect(() => {
    if (!finalAnswer) return
    setMessages((prev) => {
      if (prev[prev.length - 1]?.role === 'assistant') return prev
      return [
        ...prev,
        {
          id: crypto.randomUUID(),
          role: 'assistant',
          content: finalAnswer,
          time: new Date().toLocaleTimeString('zh-CN', { hour12: false }),
        },
      ]
    })
  }, [finalAnswer])

  const submit = (text: string) => {
    const value = text.trim()
    if (!value || pending) return
    setMessages((prev) => [
      ...prev,
      {
        id: crypto.randomUUID(),
        role: 'user',
        content: value,
        time: new Date().toLocaleTimeString('zh-CN', { hour12: false }),
      },
    ])
    setInput('')
    send(value)
  }

  return (
    <div className="flex h-[calc(100vh-8rem)] flex-col rounded-2xl border border-slate-200 bg-slate-50 shadow-sm">
      <div className="flex items-center justify-between border-b border-slate-200 px-5 py-3">
        <div className="text-sm font-semibold text-slate-700">对话</div>
        <div className="flex items-center gap-1.5 text-xs text-slate-500">
          <span className={`h-2 w-2 rounded-full ${connected ? 'bg-emerald-500' : 'bg-rose-400'}`} />
          {connected ? '已连接' : '连接中'}
        </div>
      </div>

      <div className="flex-1 space-y-3 overflow-y-auto px-5 py-4">
        {messages.length === 0 && (
          <div className="pt-6 text-center text-sm text-slate-400">
            试试下面的问题，观察 Agent 如何分派任务
          </div>
        )}
        {messages.map((m) => (
          <MessageBubble key={m.id} message={m} />
        ))}
        <TaskStatus events={events} pending={pending} />
        <div ref={bottomRef} />
      </div>

      <div className="border-t border-slate-200 px-5 py-3">
        <div className="mb-2 flex flex-wrap gap-1.5">
          {SUGGESTIONS.map((s) => (
            <button
              key={s}
              onClick={() => submit(s)}
              disabled={pending}
              className="rounded-full border border-slate-200 bg-white px-3 py-1 text-xs text-slate-600 transition hover:border-blue-400 hover:text-blue-600 disabled:opacity-50"
            >
              {s}
            </button>
          ))}
        </div>
        <form
          onSubmit={(e) => {
            e.preventDefault()
            submit(input)
          }}
          className="flex gap-2"
        >
          <input
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="输入问题，例如：订单 A1024 可以退货吗？"
            className="flex-1 rounded-xl border border-slate-200 bg-white px-4 py-2.5 text-sm outline-none transition focus:border-blue-400"
          />
          <button
            type="submit"
            disabled={pending || !input.trim()}
            className="rounded-xl bg-blue-600 px-5 py-2.5 text-sm font-medium text-white transition hover:bg-blue-700 disabled:opacity-50"
          >
            发送
          </button>
        </form>
      </div>
    </div>
  )
}
