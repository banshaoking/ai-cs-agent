"""AI 智能客服 Agent 系统 - FastAPI 主入口"""
import json
import base64
import traceback
from contextlib import asynccontextmanager
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, UploadFile, File, Form
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from typing import Optional
from agent import CustomerServiceAgent
import config

# 全局 Agent 实例
agent: Optional[CustomerServiceAgent] = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期：启动时初始化 Agent"""
    global agent
    agent = CustomerServiceAgent()
    await agent.init()
    print(f"[系统] AI 智能客服启动 http://{config.HOST}:{config.PORT}")
    print(f"[系统] 模型: {config.OPENAI_MODEL} | API: {config.OPENAI_BASE_URL}")
    yield
    print("[系统] 关闭")


app = FastAPI(
    title="AI 智能客服 Agent",
    version="1.0.0",
    lifespan=lifespan,
)

# 静态文件
app.mount("/static", StaticFiles(directory="static"), name="static")


@app.get("/")
async def root():
    """返回聊天页面"""
    return FileResponse("static/index.html")


@app.get("/health")
async def health():
    """健康检查"""
    return {"status": "ok", "model": config.OPENAI_MODEL}


@app.post("/api/chat")
async def chat_api(
    message: str = Form(""),
    image: Optional[UploadFile] = File(None),
):
    """HTTP 聊天接口（支持图片上传）"""
    image_base64 = None
    if image:
        raw = await image.read()
        image_base64 = base64.b64encode(raw).decode("utf-8")

    result = await agent.chat(
        user_message=message,
        image_base64=image_base64,
    )
    return result


@app.websocket("/ws/chat")
async def websocket_chat(websocket: WebSocket):
    """
    WebSocket 实时聊天

    收到的 JSON 格式:
    {
        "message": "用户文本",
        "image": "base64图片（可选）",
        "history": [...]  // 历史对话（可选）
    }
    """
    await websocket.accept()
    print("[WS] 客户端已连接")

    history = []

    try:
        while True:
            raw_text = await websocket.receive_text()

            # 解析 JSON
            try:
                data = json.loads(raw_text)
            except json.JSONDecodeError:
                await websocket.send_json({"type": "error", "content": "消息格式错误，请发送 JSON"})
                continue

            user_message = data.get("message", "").strip()
            image_base64 = data.get("image", None)
            history = data.get("history", [])

            # 空消息检查
            if not user_message and not image_base64:
                await websocket.send_json({"type": "error", "content": "请发送消息或图片"})
                continue

            # 通知前端"正在思考"
            await websocket.send_json({"type": "status", "content": "thinking"})

            try:
                # 调用 Agent 处理
                result = await agent.chat(
                    user_message=user_message,
                    image_base64=image_base64,
                    history=history,
                )

                # 更新历史
                history.append({"role": "user", "content": user_message or "[图片消息]"})
                history.append({"role": "assistant", "content": result["reply"]})

                # 返回结果
                await websocket.send_json({
                    "type": "reply",
                    "content": result["reply"],
                    "skills_used": result["skills_used"],
                    "image_analyzed": result["image_analyzed"],
                    "history": history,
                })

            except Exception as e:
                traceback.print_exc()
                await websocket.send_json({
                    "type": "error",
                    "content": f"处理出错：{str(e)}"
                })

    except WebSocketDisconnect:
        print("[WS] 客户端断开")
    except Exception as e:
        print(f"[WS] 异常: {e}")
        traceback.print_exc()


@app.get("/api/tickets")
async def list_tickets():
    """查询工单列表"""
    result = await agent.ticket_skill.list_tickets()
    return {"tickets": result}


@app.get("/api/knowledge/stats")
async def knowledge_stats():
    """知识库统计"""
    return agent.knowledge_skill.get_stats()


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host=config.HOST, port=config.PORT, reload=False)
