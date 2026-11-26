import { useCallback, useEffect, useRef, useState } from 'react'
import type { TaskEvent } from '../types'

const WS_BASE = import.meta.env.VITE_WS_URL || '/ws'
const SESSION_KEY = 'ecommerce-agent-session'

export function useWebSocket() {
  const [sessionId] = useState<string>(() => {
    const saved = localStorage.getItem(SESSION_KEY)
    if (saved) return saved
    const id = `s-${crypto.randomUUID().slice(0, 8)}`
    localStorage.setItem(SESSION_KEY, id)
    return id
  })
  const [connected, setConnected] = useState(false)
  const [events, setEvents] = useState<TaskEvent[]>([])
  const [finalAnswer, setFinalAnswer] = useState<string | null>(null)
  const [pending, setPending] = useState(false)
  const wsRef = useRef<WebSocket | null>(null)

  useEffect(() => {
    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
    const url = WS_BASE.startsWith('ws')
      ? `${WS_BASE}/${sessionId}`
      : `${protocol}//${window.location.host}${WS_BASE}/${sessionId}`
    const ws = new WebSocket(url)
    wsRef.current = ws

    ws.onopen = () => setConnected(true)
    ws.onclose = () => setConnected(false)
    ws.onerror = () => setConnected(false)
    ws.onmessage = (e) => {
      const event = JSON.parse(e.data) as TaskEvent
      if (event.type === 'final') {
        setFinalAnswer(event.answer ?? '')
        setPending(false)
      } else {
        setEvents((prev) => [...prev, event])
      }
    }

    return () => ws.close()
  }, [sessionId])

  const send = useCallback((message: string) => {
    if (wsRef.current?.readyState !== WebSocket.OPEN) {
      setFinalAnswer('连接未就绪，请稍后重试')
      return
    }
    setEvents([])
    setFinalAnswer(null)
    setPending(true)
    wsRef.current.send(JSON.stringify({ message }))
  }, [])

  const reset = useCallback(() => {
    setEvents([])
    setFinalAnswer(null)
    setPending(false)
  }, [])

  return { sessionId, connected, events, finalAnswer, pending, send, reset }
}
