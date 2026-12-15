# 09 · 中间件、全局异常拦截与 AI Agent 流式输出 SSE（深度毕业终章）

恭喜来到最后一章！这一章直接把传统视频课里拖沓的 `P12~P16` 浓缩成 100 行精华，并且**一步跨越到 AI Agent 全栈最核心的「多事件流式输出（SSE / AG-UI 架构）」**。把这一章的原理和代码吃透，你的 `fastapi-learning` 就彻底圆满毕业，明天就能毫无阻碍地开发 `packflow-ai`！

运行方式：`cd 09_middleware_and_sse` 执行 `uvicorn main:app --reload`，**务必在浏览器打开 http://127.0.0.1:8000/demo 点一下按钮亲眼观察流式效果**，再回来对照读下面的拆解！

---

## 0. 零基础第 0 步：普通 JSON 接口 vs 大模型 SSE 流式接口到底差在哪？

假设用户让你的 Agent “分析咖啡品牌需求、改好右侧 3D 包装盒的 PBR 材质，再写一段 300 字的设计说明”，大模型总共要跑 **12 秒**。

```text
【传统普通接口 (return JSON) —— 像洗拍立得照片】：
  前端发请求 ──► [ 白屏转圈干等 12 秒... 用户以为网页卡死了直接关掉 ] ──► 第 12 秒啪一下吐出整坨 JSON

【AI Agent 流式接口 (StreamingResponse + SSE) —— 像戴同声传译耳机】：
  前端发请求 ──► HTTP 长管道保持打开 (Content-Type: text/event-stream)
     ├─ 第 0.2 秒：管道流出一小包 `{"type": "reasoning", "text": "正在拆解意图..."}` ─► 前端立刻弹出思考提示！
     ├─ 第 0.8 秒：管道流出一小包 `{"type": "tool_result", "payload": {"roughness": 0.82}}` ─► 右侧 3D 盒子当场变材质！
     ├─ 第 1.0 秒：管道流出 `"已为您"` ─► 对话框开始像打字机一样蹦字！
     ├─ 第 1.2 秒：管道流出 `"切换至哑光牛皮纸..."`
     └─ 第 3.0 秒：管道流出 `[DONE]` ─► 本轮对话优雅收尾！
```

看到区别了吗？**不仅不卡顿，而且同一条 SSE 管道里既能流文字，还能流 JSON 工具指令实时操控你的 Three.js 3D 场景**——这就是神光课里反复强调的 **AG-UI（Agent-User Interaction）生成式流式界面** 的全部底层秘密！

---

## 1. 跨域 CORS 与洋葱中间件：它和上一章的 `Depends` 有啥区别？

先看下面这张「洋葱切面嵌套与选型边界图」，一眼分清 `Middleware`、`@exception_handler` 和 `Depends` 各自站在哪一层：

![FastAPI 洋葱中间件模型与 Depends 选型对比图](./README.assets/diagram_middleware_onion.svg)

看 `main.py` 第 15~38 行的两个中间件：

1. **`CORSMiddleware`（跨域通行证）**：
   - 本地开发时，你的 `Next.js` 跑在 `localhost:3000`，`FastAPI` 跑在 `localhost:8000`。端口不同，浏览器就会触发同源策略拦截请求。配上 `allow_origins=["http://localhost:3000"]` 就放行了。
   - 细节：`expose_headers=["X-Process-Time-Ms"]` 的作用是让前端 JS 的 `res.headers.get("X-Process-Time-Ms")` 有权限读到我们自定义的耗时响应头。
2. **`@app.middleware("http")`（洋葱切面，100% 对应 Koa 的 `await next()`）**：
   ```text
     请求进来 ──► [1. start = time.perf_counter() 记录进门时间]
                       │
                       ▼  response = await call_next(request)  (放行去跑路由和业务逻辑)
                       │
     响应出去 ◄── [2. 算出耗时，往 response.headers 贴上 X-Process-Time-Ms 标签]
   ```

**高频疑问：中间件和 `Depends` 都能在进路由前干活，平时该用谁？**
- **90% 的业务场景（查当前登录用户、拿数据库 Session、校验某几个接口的权限）用 `Depends`**！因为 `Depends` 可以精准挂在需要的接口上，还能把算出来的结果直接作为参数注入给路由函数。
- **只有全站所有 URL 无差别生效的底层基础设施（CORS 跨域、全站请求耗时日志、TraceID 注入）才用 `Middleware`**。

---

## 2. 全局异常拦截器 `@app.exception_handler`：告别满屏 `try...except`

看 `main.py` 第 44~63 行：
当你写一个深达 5 层调用的 LangGraph 节点时，如果第 5 层发现用户积分用光了（`remaining_credits == 0`），你不需要一层层往外传错误码，只需直接扔出一个自定义异常：
```python
raise AgentQuotaExceededError(remaining_credits=0)
```
只要你在 `app` 上登记了 `@app.exception_handler(AgentQuotaExceededError)`，FastAPI 就会在最外层像安全网一样稳稳接住它，自动打包成 `HTTP 429` 和整整齐齐的前端约定 JSON `{ "error_code": "CREDITS_EXHAUSTED", "retryable": false }` 返回！

---

## 3. 核心重头戏：逐行拆穿 SSE 流式协议的「前后端暗号」

对照下面这张「AI Agent 流式输出全链路解剖图」，从后端 `yield` 到线上 Nginx 再到前端左右双屏联动，整条数据管道一目了然：

![AI Agent SSE 多事件流全链路协议与双屏联动解剖图](./README.assets/diagram_sse_stream_protocol.svg)

很多教程只贴一段 `StreamingResponse` 代码，却不讲**为什么字符串长那样、为什么前端不能用 `EventSource`、为什么上了服务器会卡顿**。把下面 3 个真相看懂，面试官问流式传输你就能对答如流！

### 真相 ①：为什么后端每句 `yield` 都必须写成 `f"data: {...}\n\n"`？（注意末尾两个 `\n\n`！）

这是 W3C 制定的 **SSE（Server-Sent Events）标准报文格式**：
- 每一帧消息通常以 `data: ` 开头；
- **最关键的是末尾必须连续敲两个换行符 `\n\n`！** 因为 TCP 网络传输是“粘包”的（可能一次把两帧粘在一起送达，也可能把半帧拆成两次送达），**双换行符 `\n\n` 就是告诉前端“这一条完整 JSON 消息到这里结束了”的唯一分界线**！

### 真相 ②：为什么前端代码用 `fetch POST + res.body.getReader()`，而不用浏览器自带的 `new EventSource()`？（面试高频必考！）

打开 `main.py` 第 130~155 行看我们内置的前端 JS 代码：
1. **为什么不用浏览器原生 `new EventSource(url)`？**
   - 因为古老的 `EventSource` API **有一个致命残废：它只支持发 `GET` 请求，不支持发 `POST` 请求体（没法传几千字的对话历史和大段 JSON），也不支持自定义 `Authorization: Bearer xxx` 请求头**！
2. **现代 AI 应用（ChatGPT / Vercel AI SDK）统一用的标准写法（就 4 步）**：
   - 第 1 步：正常发 `await fetch('/agent/chat/stream', { method: 'POST', body: JSON.stringify(...) })`；
   - 第 2 步：拿到底层字节流读取器 `const reader = res.body.getReader()` 和 UTF-8 解码器 `new TextDecoder()`；
   - 第 3 步：`while (true)` 循环 `await reader.read()`，把收到的二进制碎片解码拼进缓冲区字符串 `buf`；
   - 第 4 步：按我们刚说的暗号 **`buf.split('\n\n')`** 切出完整的事件块，去掉开头的 `data: `，`JSON.parse` 解析出 `{ type: "tool_result" | "text_delta" }` 实时更新 UI 或 Three.js 场景！
   *（注：到了 `packflow-ai` 里，`@ai-sdk/react` 已经帮你把这 20 行粘包切分逻辑封装好了，但你现在亲眼看懂了它的底层原理，以后调任何流式 Bug 都不会抓瞎！）*

### 真相 ③：救命响应头 `"X-Accel-Buffering": "no"` 是干嘛的？（`main.py` 第 109 行）

这是无数人部署上线腾讯云服务器时踩过的天坑：
- 本地 `localhost:8000` 跑得好好的，一个词一个词丝滑蹦出来；
- 一放到腾讯云 `XANA` 服务器用 **Nginx** 反向代理后，突然变成**卡住 10 秒不动、最后啪一下全吐出来**！
- **原因**：Nginx 默认开启了 `proxy_buffering on`（为了省性能，默认要把后端吐的小碎片攒够 4KB 或 8KB 才肯往外发一次）。
- **解法**：后端 `StreamingResponse` 加上响应头 **`"X-Accel-Buffering": "no"`**（同时 Nginx 配置加上 `proxy_buffering off;`），强制命令 Nginx **关闭缓冲，收到 1 个字节也立刻透传给浏览器**！

---

## 🎯 终章毕业自检（答对这 3 题，恭喜你从 `fastapi-learning` 正式毕业！）

1. 在 SSE 协议中，后端 `yield` 出的每一条事件字符串末尾为什么必须带两个换行符 `\n\n`？
2. 面试官问：“前端对接大模型流式对话接口时，为什么不用浏览器原生的 `EventSource`，而要用 `fetch + ReadableStream`？”怎么一句话满分回答？
3. 线上通过 Nginx 反向代理 FastAPI 的 SSE 接口时，发现打字机效果消失了（变成等很久一次性蹦出一大段），原因和解决办法是什么？

<details>
<summary>👉 点击核对答案</summary>

1. 因为 TCP 流式传输存在粘包/拆包，`\n\n`（空行）是 SSE 协议规定的消息帧边界分隔符，前端依靠 `split('\n\n')` 才能准确切分出每一条完整的 JSON 事件。
2. 原生 `EventSource` 仅支持 `GET` 请求，无法携带大体积的对话上下文 JSON `POST` 请求体，也无法原生附加自定义 `Authorization` 鉴权请求头；而 `fetch + res.body.getReader()` 同时支持 `POST` JSON、自定义 Header 以及手动 `AbortController` 中断生成。
3. 原因是 Nginx 默认开启了响应缓冲区（`proxy_buffering on`），会把小块流数据攒满缓冲区才下发。解决办法是在 FastAPI `StreamingResponse` 返回头中加入 `"X-Accel-Buffering": "no"` 并在 Nginx 对应路由配置 `proxy_buffering off;`。
</details>
