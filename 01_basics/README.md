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
- **`main:app`**：冒号左边 `main` 指的是 `main.py` 文件名；冒号右边 `app` 指的是代码第 18 行 `app = FastAPI(...)` 那个实例变量名（注意 Python 实例化类不写 `new`）。
- **`--reload`**：热更新开关（本地开发专用，等同于前端的 `nodemon / vite HMR`，一保存 `.py` 文件自动重启；线上生产环境去掉 `--reload`）。

### 🔬 语法显微镜：为什么整个 `main.py` 没人调用 `root()`，浏览器一访问却能跑？

先直接看 [main.py](file:///c:/MyProject/fastapi-learning/01_basics/main.py) 第 25~28 行原始代码：
```python
@app.get("/")
async def root() -> dict[str, str]:
    """纯内存或含 await 异步 I/O 的接口 -> 标准 async def"""
    return {"message": "Hello FastAPI", "docs_url": "/docs"}
```

#### ① 先把最基础的名词破冰：`root` 到底是什么？
- **`root` 既不是 Python 关键字，也不是 FastAPI 内置对象！它就是你自己随便起的一个普通接口处理函数名！**
- 之所以起名叫 `root`，纯粹是因为上面路径 `"/"` 是网站根目录（英文叫 root）。你把它改名叫 `home`、`index`、`say_hello`，程序功能 **100% 一模一样**！

#### ② 什么叫“启动那一刻 `root` 内部一行代码都没跑”？（1:1 对标前端 `addEventListener`！）

直接对照你写了 6 年的前端按钮点击事件，2 秒钟彻底明白：
```javascript
// 【前端 DOM 事件绑定】
function handleClick() {
  console.log("按钮被点了！");             // 👈 页面刚打开加载这段 JS 时，这行跑了吗？【一行都没跑！】
}
btn.addEventListener("click", handleClick); // 👈 页面启动时只做“登记绑定”（注意没加 ()！）
```

**FastAPI 的 `@app.get("/")` + `async def root():` 跟 `btn.addEventListener("click", handleClick)` 100% 是同一个逻辑！**
- 试想：如果你的接口函数里写着“扣用户 10 元余额”或“往数据库插一条订单”，如果服务器刚敲下 `uvicorn main:app` 启动还没任何用户访问就自己把函数跑了，那岂不是重启一次服务器就平白无故乱扣钱？
- 所以在程序里，**「把函数登记进路由表」** 和 **「真正加 `()` 调用执行函数」** 被严格拆成了两个完全独立的阶段：

#### ③ 彻底看懂“两阶段运行流程”与图示里的 `app.routes["GET /"] = root`

对照下面这张全景图的**上半部分**（注：图里的 `app.routes["GET /"] = root` 是为了方便你理解画出的**概念等价字典模型**，FastAPI 真实源码里 `app.routes` 是一个存放路由对象的列表，本质都是“URL 路径 ──► 处理函数”的映射查找表）：

![第 01 章路由装饰器登记机制与 lifespan 托管闭环图](./README.assets/diagram_route_decorator_and_lifespan.svg)

1. **阶段一：开机登记阶段（你在终端敲下 `uvicorn main:app --reload` 的那 0.1 秒）**：
   - Python 从第 1 行往下读取 `main.py`，第 18 行创建了 `app = FastAPI(...)`（相当于在内存里准备了一本空白的“接口登记本”）。
   - 读到第 25~28 行 `@app.get("/")` 戴在 `async def root():` 头顶时，拆掉语法糖相当于两步：
     1. 先执行 `app.get("/")` 生成一个专门登记 `GET /` 的小装饰器；
     2. 把下面刚定义好的函数本体 **`root`（不带 `()`！）** 传进去，往 `app` 的接口登记本里记下一条映射关系：**`“以后收到 GET / 请求 ──► 就去调用 root 函数”`**（概念上就是 `app.routes["GET /"] = root`，1:1 等价于 Express 的 `app.get("/", root)`）。
   - **此时此刻**：`root` 里面的 `return {"message": ...}` **根本还没执行（还没启动运行）**！哪怕你在 `root` 里加一句 `print("有人访问首页了")`，启动终端里也绝对不会打印！登记完所有路由后，`uvicorn` 就静静守在 `8000` 端口等浏览器上门。
2. **阶段二：接客执行阶段（你在浏览器输入 `http://127.0.0.1:8000/` 按回车的那一刻）**：
   - 浏览器发来一条 `GET /` HTTP 请求（相当于用户真正点击了按钮！）。
   - `uvicorn` 在 `8000` 端口接到请求，转交给 `app`。
   - `app` 翻开开机时记好的接口登记本，查到 `"GET /"` 绑定的函数是 `root`，**这时候才真正替你给 `root` 加上括号调用：`result = await root()`**！
   - `root` 内部代码这才第一次真正跑起来，吐出字典 `{"message": "Hello FastAPI", "docs_url": "/docs"}`，FastAPI 自动把它转成 JSON 发回浏览器！（浏览器刷新 5 次，`root()` 就会被调用跑 5 次；一直没人访问，`root` 就永远一行都不跑。）

---

## 1. FastAPI 工程第一铁律：`async def` 和普通 `def` 到底怎么选？

先说大白话结论（不用记绕口令，只看这两条）：
- **情况 A（90% 的日常接口）👉 写 `async def`**：函数里用到了 `await`（比如异步查数据库、调大模型接口），或者只是简单拼个数据瞬间返回。
- **情况 B（又慢、又不能加 `await` 的重活）👉 去掉 `async`，只写普通 `def`**：比如解析一个 50MB 的本地 PDF，第三方库不支持 `await`，一跑就要硬卡好几秒。

### 为什么“又慢又不能 `await`”的函数，反而不该加 `async`？（用前端 `Web Worker` 一秒秒懂！）

很多写惯 JS / Node.js 的前端第一次看这条规则会觉得反直觉。对照下面这张图和浏览器主线程一比，立刻通透：

![FastAPI 双车道并发调度与 lifespan 生命周期图](./README.assets/diagram_event_loop_vs_threadpool.svg)

和浏览器 / Node.js 一样，Python 的异步核心也是**单线程事件循环（主线程只有 1 条道）**，但 FastAPI 比 Node.js 多做了一件超贴心的事：
1. **如果你写了 `async def`（直接跑在唯一的主线程上）**：
   - FastAPI 默认信任你是个“懂礼貌的异步函数”——遇到慢操作你会写 `await` 主动把主线程让给别人。
   - **惨案是怎么发生的**：如果你明明写了 `async def`，却在里面跑了个硬卡 5 秒的死活（比如 `time.sleep(5)` 或重度算 PDF，没法 `await` 让路），**唯一的主线程当场就被你卡死 5 秒**！就像你在前端页面主线程跑了个 5 秒死循环，整个网页按钮全冻住，全站其他所有用户的请求全堵在门外进不来！
2. **如果你不写 `async`，只写普通 `def`（FastAPI 自动帮你开 `Web Worker`！）**：
   - 看 `main.py` 第 31~38 行：
     ```python
     @app.get("/sync-blocking-demo")
     def sync_task_in_threadpool() -> dict[str, str]:
         time.sleep(0.05)   # 模拟一个不支持 await、会硬卡住的老库或重活
         return {"mode": "threadpool", "note": "普通 def 自动丢进后台子线程跑，绝不卡主线程"}
     ```
   - FastAPI 一看这个函数没写 `async`，就知道：“小心！这家伙里面可能会硬卡！” 于是 **FastAPI 自动把它丢进后台线程池（默认有 40 个后台工人子线程，就像前端自动帮你丢进了 `Web Worker`）**！哪怕它在子线程里慢慢啃 3 秒钟的 PDF，外面的主线程依然丝滑接待其他 1000 个用户！

**以后写代码 2 秒选型口诀**：
- 能 `await` 的（`AsyncOpenAI`、`httpx`、异步数据库/Redis）或简单秒回接口 ──► **`async def`**
- 不能 `await` 又耗时的重活（`PyMuPDF` 解析大 PDF、老旧同步 SDK、重度 CPU 计算） ──► **普通 `def`**

---

## 2. `lifespan` 生命周期：为什么一个 `yield` 就能管住「开机」和「关机」？

在真实项目里，我们不可能每来一个用户请求就重新建一次数据库连接池或重新 new 一个 HTTP 客户端（太慢且会把端口耗尽），而是希望：
- **服务刚启动（还没开始接客）时**：建好全局共享的数据库连接池 / Redis 客户端；
- **服务按 `Ctrl+C` 关闭时**：把连接池干干净净关掉。

以前老教程教 `@app.on_event("startup")`，现在官方已废弃，统一用 `main.py` 第 8~22 行的 **`lifespan` 异步上下文管理器**：

```python
@asynccontextmanager                                      # ① 把 yield 函数升级成 async with 管家
async def lifespan(app: FastAPI) -> AsyncIterator[None]:  # ② yield 没往外吐值，所以写 [None]
    # 【上半场：开机阶段】uvicorn 启动时，先跑 yield 上面的代码
    app.state.started_at = time.time()                    # ③ app.state 全局储物柜 & 真实日历时间戳
    print("[Lifespan] 服务启动，连接池就绪")

    yield  # ⏸️ 代码在这里原地暂停！大门口挂牌“开始营业”，期间成千上万个 HTTP 请求正常进出...

    # 【下半场：关机阶段】当你按下 Ctrl+C 停止服务时，代码从 yield 处醒来，跑下面的收尾清理！
    print("[Lifespan] 服务关闭，连接池已安全释放")

app = FastAPI(
    title="01 - FastAPI 基础与协程模型",
    lifespan=lifespan,                                    # ④ 传函数引用本身，千万别加括号 ()！
)
```

### 🔬 逐字符拆解上面这段代码里的 4 个陌生符号（拒绝黑盒！）

1. **`@asynccontextmanager` 与 `AsyncIterator[None]` 是啥？**
   - 在 `00` 章第 4 节我们见过 `async with`（自动化的 `try...finally`）。标准库 `from contextlib import asynccontextmanager` 这个装饰器的唯一作用，就是**把一个写了 `yield` 的简单异步函数，一键改造成标准生命周期管家**：`uvicorn` 开机时自动跑 `yield` 上半场，关机时自动唤醒跑 `yield` 下半场！
   - 为什么返回类型写 `AsyncIterator[None]`？因为这里的 `yield` 后面空空如也（只起“暂停分界线”作用，没有往外吐具体数据），所以方括号里填 `None`。
2. **`app.state.started_at` 里的 `app.state` 是什么对象？**
   - `app.state` 是 FastAPI 实例天生自带的一个**“全局公共储物柜对象”**（类实例，所以用**点号 `.`** 读写属性！）。
   - 你在 `lifespan` 开机阶段建好的 `AsyncOpenAI` 客户端、Redis 连接池，直接往上挂：`app.state.redis = ...`，后面任何路由函数都能随时从这个储物柜里拿出来复用，再也不用写满天飞的 `global` 全局变量！
3. **为什么这里写 `time.time()`，而第 `00` 章写 `time.perf_counter()`？（双表辨析）**
   - **`time.time()` = 墙上的日历钟（对标 JS `Date.now() / 1000`）**：返回从 `1970-01-01` 到现在的真实 Unix 秒数（如 `1797415000.12`），适合记录“服务是几点几分启动的”、“订单创建时间”。
   - **`time.perf_counter()` = 体育老师手里的掐表秒表（对标 JS `performance.now() / 1000`）**：基准点不固定，但精度极高且不受系统联网校时影响，专门用来 `end - start` 算一段代码跑了多少毫秒！
4. **`lifespan=lifespan` 左右两个 `lifespan` 分别代表什么？**
   - 等号**左边** `lifespan=` 是 `FastAPI(...)` 接收的**具名关键字参数名**；
   - 等号**右边** `=lifespan` 是我们刚定义的函数变量本身——**注意千万不能加括号写成 `lifespan()`**！它是把函数引用交给框架，让 `uvicorn` 在开机那一刻替你传入 `app` 去调用！

---

## 🎯 本章通关自检（5 题全量验收）

1. 如果你在第 4 周用 `PyMuPDF` 写一个同步解析 100 页 PDF 的接口（无 `await`），路由函数该定义成 `async def parse_pdf()` 还是 `def parse_pdf()`？为什么？
2. `uvicorn app.main:gateway --port 8000` 这句命令表示去哪个文件里找叫什么名字的 `FastAPI` 实例？
3. 在 `lifespan` 函数里，写在 `yield` 前面和后面的代码分别在什么时候执行？注册时该写 `FastAPI(lifespan=lifespan)` 还是 `FastAPI(lifespan=lifespan())`？
4. 想记录“服务启动的真实日历时间戳”和“某次工具执行的微秒级耗时差”，分别该用 `time.time()` 还是 `time.perf_counter()`？
5. 在 `lifespan` 开机时初始化了一个全局客户端 `client`，不想用散乱的全局变量，应该挂在 `app` 的哪个内置储物柜属性上？用点号还是方括号？

<details>
<summary>👉 点击核对答案</summary>

1. 必须定义成普通 `def parse_pdf()`！因为同步耗时操作如果写在 `async def` 里会直接阻塞主线程 Event Loop 卡死整个服务器；写成普通 `def` 时 FastAPI 会自动将它派往外部线程池执行。
2. 去 `app/main.py` 文件里找变量名为 `gateway` 的 `FastAPI` 实例。
3. `yield` 之前的代码在服务启动、正式接收第一个 HTTP 请求前执行一次；`yield` 之后的代码在服务收到停止信号（如 `Ctrl+C`）即将退出前执行一次。注册时必须写 **`FastAPI(lifespan=lifespan)`（不带括号传函数引用）**。
4. 真实日历时间戳用 `time.time()`（= `Date.now() / 1000`）；测代码耗时差用 `time.perf_counter()`（= `performance.now() / 1000`）。
5. 挂在 `app.state` 上（如 `app.state.client = client`）；因为 `app.state` 是类实例对象，所以用**点号 `.`** 读写。
</details>
