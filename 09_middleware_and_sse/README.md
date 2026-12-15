# 09 - 中间件、全局异常处理与 AI 流式输出（SSE 毕业终章）

> **本章定位**：一次性浓缩原视频课 `P12~P16` 剩余核心知识点，并直接衔接到 **AI Agent 全栈流式生成式 UI（AG-UI / SSE）**。跑通本章，你的 FastAPI 基础即可宣布**正式毕业**，无缝进入 `packflow-ai` 主项目实战！

---

## 本章四大生产级模块

1. **`CORSMiddleware` 跨域配置**：允许本地 `Next.js (localhost:3000)` 跨域访问 `FastAPI (localhost:8000)` 并读取自定义响应头。
2. **`@app.middleware("http")` 洋葱模型（对标 Koa `await next()`）**：
   - `response = await call_next(request)` 之前是请求进入切面（记录起始高精度时间）；
   - 之后是响应返回切面（自动注入 `X-Process-Time-Ms` 耗时头，方便前端监控接口性能）。
3. **`@app.exception_handler` 全局业务异常拦截**：
   - 自定义 `AgentToolError` 等业务异常类，在业务代码深处随时 `raise`，由全局拦截器统一转换成前端约定的标准 JSON 错误结构 `{ error_code, message, retryable }`，告别满屏 `try...except`。
4. **`StreamingResponse` 实现类 ChatGPT / Cursor 多事件流（SSE）**：
   - 使用 `async def` + `yield` 持续推送 `data: {...}\n\n` 格式事件（依次推送 `reasoning` 思考状态 → `tool_call` 工具卡片数据 → `text_delta` 逐词打字流）；
   - **生产必背响应头**：`"X-Accel-Buffering": "no"` —— 告诉线上 Nginx 严禁攒够缓冲区再发，必须每生成一个字立刻推给浏览器！

---

## 运行与可视化打字机体验

```bash
cd 09_middleware_and_sse
uvicorn main:app --reload
```

启动后直接用浏览器打开 **http://127.0.0.1:8000/demo** —— 内置了一个零依赖的前端流式调试页，点击按钮即可直观看到后端实时推送**思考过程 → 3D 材质工具调用卡片 → 逐字流式回复**！
