import asyncio
from collections.abc import AsyncGenerator, Awaitable, Callable
import json
import time

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse, StreamingResponse
from pydantic import BaseModel, Field

app = FastAPI(title="09 - 中间件、全局异常与 AI Agent SSE 流式终章")

# =====================================================================
# 1. CORS 跨域中间件 (前后端分离 Next.js :3000 -> FastAPI :8000 必配)
# =====================================================================
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Process-Time-Ms"],
)


# =====================================================================
# 2. HTTP 洋葱模型中间件 (对标 Koa: await next())
# =====================================================================
@app.middleware("http")
async def add_process_time_header(
    request: Request,
    call_next: Callable[[Request], Awaitable[Response]],
) -> Response:
    start = time.perf_counter()
    response = await call_next(request)
    elapsed_ms = (time.perf_counter() - start) * 1000
    response.headers["X-Process-Time-Ms"] = f"{elapsed_ms:.2f}"
    return response


# =====================================================================
# 3. 自定义业务异常 + 全局异常处理器 (@app.exception_handler)
# =====================================================================
class AgentQuotaExceededError(Exception):
    def __init__(self, remaining_credits: int) -> None:
        self.remaining_credits = remaining_credits


@app.exception_handler(AgentQuotaExceededError)
async def quota_exception_handler(
    request: Request,
    exc: AgentQuotaExceededError,
) -> JSONResponse:
    return JSONResponse(
        status_code=429,
        content={
            "error_code": "CREDITS_EXHAUSTED",
            "path": request.url.path,
            "message": f"当前剩余积分 ({exc.remaining_credits}) 不足，请升级订阅或等待明日刷新",
            "retryable": False,
        },
    )


@app.get("/test-quota-error")
async def trigger_quota_error() -> dict[str, str]:
    """测试全局异常捕获：访问此接口将被统一转换为 429 结构化 JSON"""
    raise AgentQuotaExceededError(remaining_credits=0)


# =====================================================================
# 4. AI Agent 多事件流式输出 (StreamingResponse + SSE)
# =====================================================================
class AgentPromptRequest(BaseModel):
    prompt: str = Field(default="把咖啡包装盒调成哑光牛皮纸质感并核算尺寸", min_length=1)


async def simulate_agent_event_stream(prompt: str) -> AsyncGenerator[str, None]:
    """模拟真实 Agent (AG-UI 风格) 依次输出：思考流 -> 工具调用结果 -> 增量文本打字机"""
    # 事件 1: 思考状态
    yield f"data: {json.dumps({'type': 'reasoning', 'text': f'正在拆解用户意图: {prompt}'}, ensure_ascii=False)}\n\n"
    await asyncio.sleep(0.25)

    # 事件 2: 工具调用结构化卡片 (前端可据此实时驱动右侧 Three.js PBR 参数!)
    tool_event = {
        "type": "tool_result",
        "tool": "update_3d_pbr_material",
        "payload": {"roughness": 0.82, "metalness": 0.0, "clearcoat": 0.05},
    }
    yield f"data: {json.dumps(tool_event, ensure_ascii=False)}\n\n"
    await asyncio.sleep(0.25)

    # 事件 3: 逐词流式文本 (Text Delta)
    tokens = ["已为您切换至", "**哑光牛皮纸 (Matte Kraft)** ", "PBR 材质，", "粗糙度已同步至 `0.82`，", "右侧 3D 视口已实时生效。"]
    for token in tokens:
        yield f"data: {json.dumps({'type': 'text_delta', 'delta': token}, ensure_ascii=False)}\n\n"
        await asyncio.sleep(0.12)

    yield "data: [DONE]\n\n"


@app.post("/agent/chat/stream")
async def stream_agent_chat(req: AgentPromptRequest) -> StreamingResponse:
    return StreamingResponse(
        simulate_agent_event_stream(req.prompt),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",  # 生产环境防 Nginx 缓冲卡顿的救命头！
        },
    )


# =====================================================================
# 5. 内置可视化流式联调台 (浏览器打开 http://127.0.0.1:8000/demo 直接体验)
# =====================================================================
DEMO_HTML = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8" />
  <title>FastAPI × AI Agent SSE 流式调试台</title>
  <style>
    body { font-family: system-ui, sans-serif; max-width: 680px; margin: 40px auto; padding: 0 16px; background: #0f172a; color: #e2e8f0; }
    button { background: #3b82f6; color: #fff; border: none; padding: 10px 18px; border-radius: 6px; cursor: pointer; font-weight: 600; }
    .box { margin-top: 16px; padding: 14px; border-radius: 8px; background: #1e293b; border: 1px solid #334155; min-height: 40px; }
    .tag { font-size: 12px; color: #94a3b8; margin-bottom: 6px; }
    pre { margin: 6px 0; color: #38bdf8; font-size: 13px; }
  </style>
</head>
<body>
  <h2>🚀 FastAPI × Agent SSE 多事件流调试台</h2>
  <button onclick="runStream()">发送自然语言 3D 材质操控指令</button>
  <div class="box"><div class="tag">1. Reasoning & Tool Call 状态卡片</div><pre id="toolLog">等待触发...</pre></div>
  <div class="box"><div class="tag">2. Streaming Text 打字机输出</div><div id="answer"></div></div>
  <script>
    async function runStream() {
      document.getElementById('toolLog').textContent = '';
      document.getElementById('answer').textContent = '';
      const res = await fetch('/agent/chat/stream', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ prompt: '把咖啡包装盒调成哑光牛皮纸质感' })
      });
      const reader = res.body.getReader();
      const decoder = new TextDecoder();
      let buf = '';
      while (true) {
        const { value, done } = await reader.read();
        if (done) break;
        buf += decoder.decode(value, { stream: true });
        const lines = buf.split('\\n\\n');
        buf = lines.pop() || '';
        for (const block of lines) {
          const raw = block.replace(/^data:\\s*/, '').trim();
          if (!raw || raw === '[DONE]') continue;
          const evt = JSON.parse(raw);
          if (evt.type === 'reasoning') document.getElementById('toolLog').textContent += '💭 ' + evt.text + '\\n';
          if (evt.type === 'tool_result') document.getElementById('toolLog').textContent += '🔧 Tool [' + evt.tool + '] => ' + JSON.stringify(evt.payload) + '\\n';
          if (evt.type === 'text_delta') document.getElementById('answer').textContent += evt.delta;
        }
      }
    }
  </script>
</body>
</html>"""


@app.get("/demo", response_class=HTMLResponse)
async def sse_visual_demo() -> str:
    return DEMO_HTML
