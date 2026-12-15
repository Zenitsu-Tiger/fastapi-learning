# 01 · FastAPI 运行机制、协程铁律与生命周期（深度图解版）

很多教程第 1 章只甩给你 5 行 `Hello World`，导致后面一写异步业务就遇到“整个服务莫名其妙卡死”或者“不知道该写 `def` 还是 `async def`”。这一章我们花 15 分钟把 **FastAPI 和 `uvicorn` 的分工、主线程事件循环 vs 线程池铁律，以及 `lifespan` 连接池托管** 一次彻底看穿！

运行方式：在根目录激活 `.venv` 后，`cd 01_basics` 执行 `uvicorn main:app --reload`，浏览器打开 http://127.0.0.1:8000/docs 。

---

## 0. 零基础第 0 步：`uvicorn main:app --reload` 这句命令里每个词到底是啥？

你在终端敲下这句启动命令时，其实唤醒了两个人配合干活：

```text
  浏览器 HTTP 请求 ──► 【 uvicorn 】(ASGI 高性能网络服务器：负责监听 8000 端口、收发原始 TCP/HTTP 字节流)
                           │
                           ▼ 把解析好的请求交给
                     【 main:app 】(main.py 文件里名叫 app 的 FastAPI 实例：负责路由匹配、参数校验、跑你的业务代码)
```

- **`uvicorn`**：相当于 Node.js 底层的 `http.createServer` 引擎。
- **`main:app`**：冒号左边 `main` 指的是 `main.py` 文件名；冒号右边 `app` 指的是代码第 17 行 `app = FastAPI(...)` 那个变量名。
- **`--reload`**：热更新开关（本地开发专用，等同于前端的 `nodemon / vite HMR`，一保存 `.py` 文件自动重启；线上生产环境去掉 `--reload`）。

---

## 1. FastAPI 工程第一铁律：`async def` 和普通 `def` 到底什么时候用哪个？

**一句话结论**　函数内部用的是 **`await` 异步非阻塞调用**（或纯内存秒算），一律写 **`async def`**；函数内部不得不调用**没有 `await` 的慢速同步阻塞库**（如 `time.sleep`、重度同步本地文件解析），**必须去掉 `async` 写成普通 `def`**！

### 为什么？看下面这张「双车道并发调度与生命周期全图」就永久记住了！

![FastAPI 双车道并发调度与 lifespan 生命周期图](./README.assets/diagram_event_loop_vs_threadpool.svg)

和 Node.js 一样，Python 的异步核心（`asyncio`）也是**单线程事件循环（Event Loop）**。但 FastAPI 做了一个比 Express 贴心得多的双车道设计：

```text
【车道 A：你写了 async def 的路由】 ──► 直接开上【主线程单车道 (Event Loop)】
  - 正常情况：遇到 await client.post(...) 等大模型回复的那 5 秒钟，await 会主动把车停进服务区让路，
             主车道瞬间继续接待第 2、第 3...第 1000 个并发用户！（极高并发）
  - 灾难情况（新手最爱犯的错！）：你在 async def 里写了一句同步死等代码（比如 time.sleep(5) 或同步读大 PDF），
             它没有 await，不会让路，相当于在唯一的主单车道上熄火拉手刹停了 5 秒！
             后果：这 5 秒内，其他所有用户哪怕只访问一个 "/" 健康检查，全都会被彻底卡死转圈！

【车道 B：你写了普通 def（不带 async）的路由】 ──► FastAPI 识别到它不是协程，自动把它派给【旁边的外部线程池 (默认 40 条备用车道)】
  - 哪怕里面写了 time.sleep(5) 或同步解析 50MB 的 PDF，它也只是占用了 40 个工人线程里的 1 个，
    【主线程单车道 Event Loop 丝毫不受影响】，照样丝滑响应其他用户的流式请求！
```

**实战速查口诀（以后写 `packflow-ai` 照这个无脑选）**：
1. 调 `AsyncOpenAI`、`httpx.AsyncClient`、`asyncpg` 数据库、`redis.asyncio`（全都能 `await`） ──► **写 `async def`**。
2. 调 `PyMuPDF (fitz)` 解析大型本地 PDF、跑 CPU 密集计算、或调没有异步版的第三方老 SDK（不能 `await`） ──► **写普通 `def`**（见 `main.py` 第 30 行示范）。

---

## 2. `lifespan` 生命周期：为什么一个 `yield` 就能管住「开机」和「关机」？

在真实项目里，我们不可能每来一个用户请求就重新建一次数据库连接池或重新 new 一个 HTTP 客户端（太慢且会把端口耗尽），而是希望：
- **服务刚启动（还没开始接客）时**：建好全局共享的数据库连接池 / Redis 客户端；
- **服务按 `Ctrl+C` 关闭时**：把连接池干干净净关掉。

以前老教程教 `@app.on_event("startup")`，现在官方已废弃，统一用 `main.py` 第 8~15 行的 **`lifespan` 异步上下文管理器**：

```python
@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    # ① 【开机阶段】uvicorn 启动时，先跑 yield 上面的代码
    app.state.started_at = time.time()
    print("[Lifespan] 服务启动，连接池就绪")

    yield  # ⏸️ 代码在这里原地暂停！大门口挂牌“开始营业”，期间成千上万个 HTTP 请求正常进出...

    # ② 【关机阶段】当你按下 Ctrl+C 停止服务时，代码从 yield 处醒来，跑下面的收尾清理！
    print("[Lifespan] 服务关闭，连接池已安全释放")
```

你看，利用我们在 `00` 章刚学的 `yield`“暂停与恢复”特性，开机初始化和关机清理被写在了**同一个函数作用域里**——上面建的变量 `pool = ...`，下面关机时直接 `await pool.close()`，连全局变量都不用到处乱声明！需要跨路由共享的对象，挂在 `app.state.xxx` 上即可。

---

## 🎯 本章通关自检

1. 如果你在第 4 周用 `PyMuPDF` 写一个同步解析 100 页 PDF 的接口（无 `await`），路由函数该定义成 `async def parse_pdf()` 还是 `def parse_pdf()`？为什么？
2. `uvicorn app.main:gateway --port 8000` 这句命令表示去哪个文件里找叫什么名字的 `FastAPI` 实例？
3. 在 `lifespan` 函数里，写在 `yield` 前面和后面的代码分别在什么时候执行？

<details>
<summary>👉 点击核对答案</summary>

1. 必须定义成普通 `def parse_pdf()`！因为同步耗时操作如果写在 `async def` 里会直接阻塞主线程 Event Loop 卡死整个服务器；写成普通 `def` 时 FastAPI 会自动将它放到外部线程池执行。
2. 去 `app/main.py` 文件里找变量名为 `gateway` 的 `FastAPI` 实例。
3. `yield` 之前的代码在服务启动、正式接收第一个 HTTP 请求前执行一次；`yield` 之后的代码在服务收到停止信号、即将退出前执行一次。
</details>
