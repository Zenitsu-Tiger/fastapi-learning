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

## 1. FastAPI 并发核心：进程、主线程、协程、线程池与进程池一次彻底理清！

先记最直白的 **3 档选型结论**，再看下面的海底捞门店全景图把底层原理彻底打通：
1. **能用 `await` 的慢操作（异步查库、调大模型）或秒回接口** 👉 **写 `async def`**（跑在主线程事件循环）。
2. **不能 `await` 的同步 I/O 慢活（读大文件、老旧同步 SDK、`time.sleep`）** 👉 **写普通 `def`**（FastAPI 自动丢进**同进程的线程池**）。
3. **连续几秒不喘气的纯 CPU 死算（十万面 3D 网格运算、重度图像视频转码）** 👉 **派给独立进程池 `ProcessPoolExecutor`（或后台任务进程）**！

### 对照这张全景图，把「进程 vs 线程 vs 协程 vs 调用池」彻底焊死在脑子里！

![FastAPI 进程、主线程、线程池与进程池三车道全景调度图](./README.assets/diagram_event_loop_vs_threadpool.svg)

### 🔬 逐层剥开你以前学过但容易忘的 4 个核心底层概念：

#### ① 进程、主线程、协程到底是谁包着谁？（海底捞门店模型）
- **进程（Process）= 一整家独立的海底捞门店**（拥有独立的内存空间）。你敲 `uvicorn main:app` 默认就开了 **1 个 Python 进程**（就像打开了 1 个独立的浏览器标签页）。
- **主线程（Main Thread）+ 事件循环（Event Loop）= 大堂里唯一的那 1 个金牌传菜员**。
- **协程（Coroutine = `async def`）= 传菜员手里拿着的一张张桌号任务单**（注意：协程不是新招的人，全靠这 1 个传菜员轮流切单子处理！）。
  - 为什么 1 个传菜员能同时服务 1000 桌？因为查数据库、调 DeepSeek API 时，干活的是远端服务器（这叫 **I/O 等待**）。只要写 **`await`**（如 `await asyncio.sleep(5)`），传菜员把单子递进窗口说“满 5 秒叫我”，**0.01 毫秒都不停，立刻转身去接待第 2 桌、第 3 桌**！

#### ② 灵魂拷问：在 `async def` 里写了 `time.sleep(5)`，到底卡死的是「线程」还是「进程」？
- **精准物理真相**：
  - `time.sleep(5)` 是操作系统级的同步休眠指令，它直接把执行它的**主线程（大堂唯一那个传菜员）当场敲晕在原地睡死 5 秒**！
  - 而因为单进程模式下整家店全靠这 **唯一 1 条主线程** 开门迎客——主线程睡死了，没人接新请求，结果就是**当前这整个 Python 进程在外界看来彻底假死卡住 5 秒钟**，全站所有用户都堵在门外转圈！

#### ③ 什么叫「线程池（ThreadPool）」？为什么普通 `def` 就不卡主线程了？
- **“池（Pool）”的核心思想**：向操作系统临时招一个新线程、用完就销毁非常耗时。所以 FastAPI 在当前进程后院**提前养好 40 个子线程工人（线程池，对标前端预创建好的 `Web Worker` 池）**——有活领走干，干完活不销毁，退回池子里接下一单循环复用！
- **自动避险机制**：看 `main.py` 第 31~38 行：
  ```python
  @app.get("/sync-blocking-demo")
  def sync_task_in_threadpool() -> dict[str, str]:
      time.sleep(0.05)   # 睡死的只是后院 40 个子线程工人里的 1 个，主线程传菜员毫发无损！
      return {"mode": "threadpool", "note": "普通 def 自动丢进后台线程池执行"}
  ```
  FastAPI 一看你没写 `async`，绝不让大堂主线程冒险，自动把它扔进后院**线程池**！（如果你外层必须是 `async def`，也可以用 `await asyncio.to_thread(同步慢函数, 参数)` 手动把某句同步代码扔进线程池跑。）

#### ④ 什么时候连「线程池」都救不了，必须调「另外一条独立进程（进程池）」？（Python `GIL` 全局锁真相！）
你记忆里“要调用另外一条进程”正是 Python 最著名的考点 —— **GIL（全局解释器锁）**！
- **Python 的紧箍咒**：在**同一个进程**内部，有一把叫 **GIL** 的唯一算力麦克风——就算后院开了 40 个子线程，**同一微秒也只允许 1 个线程拿 CPU 算数**！
  - **如果是等文件读写 / 老旧网络请求 / `time.sleep`（I/O 型慢活）**：子线程在等待期间会**自动交出 GIL 麦克风**，所以主线程完全不卡 👉 **用普通 `def`（线程池）完美搞定！**（比如轻量读取 PDF 文本）。
  - **如果是连续几秒不撒手的纯 CPU 狂算（CPU 密集型，如算十万面 3D 网格碰撞、视频压缩）**：那个子线程会死死霸占当前进程唯一的 GIL 麦克风不松手，连主线程传菜员想接客都抢不到 CPU！
  - **破局大招 ──► 开新进程（进程池 `ProcessPoolExecutor` 或 Celery 队列进程）**：跨出当前进程再开一家分店！**每一个独立的 Python 进程都拥有自己独立的物理 CPU 核心和独立的 GIL 麦克风**，在服务器的第 2、第 3 颗 CPU 核上全速狂算，跟接客的 FastAPI 主进程彻底物理隔离！（同理，生产部署敲 `uvicorn main:app --workers 4` 也是直接启动 4 个独立 Web 进程把 4 核 CPU 吃满。）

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
