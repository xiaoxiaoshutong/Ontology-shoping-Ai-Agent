"""WebSocket 通道：实时推送对话与任务状态更新。"""
import json
import uuid

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.agents.graph import run_agent

router = APIRouter(tags=["websocket"])


@router.websocket("/ws/{session_id}")
async def websocket_endpoint(websocket: WebSocket, session_id: str) -> None:
    await websocket.accept()
    task_id = str(uuid.uuid4())
    try:
        while True:
            raw = await websocket.receive_text()
            try:
                payload = json.loads(raw)
            except json.JSONDecodeError:
                payload = {"message": raw}

            message = payload.get("message", "")
            user_id = payload.get("user_id")

            await websocket.send_json(
                {
                    "type": "task_status",
                    "task_id": task_id,
                    "session_id": session_id,
                    "status": "created",
                    "message": "任务已创建",
                }
            )
            await websocket.send_json(
                {
                    "type": "task_status",
                    "task_id": task_id,
                    "session_id": session_id,
                    "status": "running",
                    "message": "Agent 正在处理",
                }
            )

            result = run_agent(message, session_id, user_id)

            for step in result.get("steps", []):
                await websocket.send_json(
                    {
                        "type": "task_status",
                        "task_id": task_id,
                        "session_id": session_id,
                        "status": "running",
                        "node": step.get("node"),
                        "action": step.get("action"),
                        "detail": step.get("detail"),
                        "message": step.get("result"),
                    }
                )

            await websocket.send_json(
                {
                    "type": "final",
                    "task_id": task_id,
                    "session_id": session_id,
                    "status": "escalated" if result.get("escalated") else "finished",
                    "answer": result.get("answer", ""),
                    "intent": result.get("intent"),
                    "tool_calls": result.get("tool_calls", []),
                }
            )
    except WebSocketDisconnect:
        return
