import { ChatPanel } from './components/ChatPanel'

export default function App() {
  return (
    <div className="mx-auto max-w-4xl px-4 py-6">
      <header className="mb-5">
        <h1 className="text-2xl font-semibold text-slate-900">电商 AI Agent</h1>
        <p className="mt-1 text-sm text-slate-500">
          Supervisor + 商品 / 订单 / 售后三 Agent · LangGraph 编排 · 脚手架演示（Mock 数据）
        </p>
      </header>
      <ChatPanel />
      <footer className="mt-4 text-center text-xs text-slate-400">
        演示订单：A1024（可退）· A1025（未签收）· A1026（超期）· A1027（特殊商品）· A1028（大额审批）
      </footer>
    </div>
  )
}
