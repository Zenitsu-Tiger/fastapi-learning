# 06 · 依赖注入系统：`Depends` 与 `yield` 资源托管（深度图解版）

半年前你学到这里刚建了文件就停下了，所以看到 **`Depends`（依赖注入）** 这个词可能会觉得抽象。其实它是整个 FastAPI 最爽、最省代码的设计——用前端话语翻译，它就是 **「后端路由版的 React Custom Hook + NestJS 路由守卫 + 自动数据库连接管家」**！

运行方式：`cd 06_dependencies` 执行 `uvicorn main:app --reload`，打开 http://127.0.0.1:8000/docs 实操验证。

---

## 0. 零基础第 0 步：到底什么叫「依赖注入（`Depends`）」？

先看没有 `Depends` 时，普通后端是怎么写代码的：
假设你有 30 个 AI Agent 接口，**每一个接口**开头都要重复写下面这 3 段胶水代码：
1. 从请求头掏出 `X-API-Key`，查数据库看这个用户存不存在、积分够不够（没权限报 401/403）；
2. 从数据库连接池借一个连接 `db = open_db()`；
3. 从 URL 问号后掏出 `page` 和 `page_size`，算出数据库偏移量 `offset = (page - 1) * page_size`；
4. 最后还得小心翼翼套一层 `try...finally` 把 `db.close()` 关掉！

30 个接口复制粘贴 30 遍，改一处鉴权逻辑要改 30 个文件！

**FastAPI 的 `Depends` 怎么解决？**
你把上面那几件准备工作写成几个独立的普通小函数（比如 `get_current_user`、`get_db_session`、`pagination_params`），然后在业务路由参数里喊一声 **`Depends(小函数名)`**：

```text
  HTTP 请求到达 /agent/tasks?page=2&page_size=5  (Header 带了 X-API-Key)
        │
        ▼ FastAPI 看到你的路由签名要 3 个依赖，在进你业务函数前，全自动先跑这 3 个帮手：
  ┌─────────────────────────────────────────────────────────────────────┐
  │ 帮手 1: get_current_user  ──► 自动验票，查出用户字典塞进参数 user     │
  │ 帮手 2: get_db_session    ──► 自动借好数据库连接塞进参数 db           │
  │ 帮手 3: pagination_params ──► 自动算出 offset=5 塞进参数 page_cfg     │
  └─────────────────────────────────────────────────────────────────────┘
        │ (如果上面任何一步抛了 HTTPException，当场打回浏览器，根本不进下面业务代码！)
        ▼
  你的业务函数 list_agent_tasks(user, db, page_cfg) ──► 拿现成的干净数据，只写 3 行核心业务！
```

这就是“依赖注入”的全部真相：**你只管在参数列表里“点菜（声明依赖谁）”，FastAPI 负责在后台把菜炒好端到你嘴边（自动调用并注入返回值）**！

### 🔬 语法显微镜：为什么整个 `main.py` 搜不到一处 `get_db_session()` 调用？`self` 又是干嘛的？

读本章 `main.py` 时，有两个地方最容易让前端老手满头问号：① 全篇定义了 4 个依赖函数，却没有任何一行代码加括号 `()` 去调用它们；② 第 52~64 行 `class MockAsyncDBSession:` 里每个方法第 1 个参数都写了个 `self`，调用时却不传它！

先看这张解剖图，把这两个底层机关彻底看穿：

![第 06 章 Depends 后台自动代调机制与 Python class 显式 self 显微镜图](./README.assets/diagram_ioc_and_python_class.svg)

1. **谁在调用依赖函数？（控制反转 IoC）**：
   - 你写 `Depends(pagination_params)` 时，传进去的是**不带括号的函数本体**（就像给餐厅递菜单）。
   - 每当有浏览器请求打到 `/agent/tasks`，FastAPI 引擎看到你的参数列表里有 `Depends(...)`，就会**在后台替你自动加上括号调用 `await pagination_params(...)`、`await get_current_user(...)`**，再把跑出来的结果塞进你的 `page_cfg` 和 `user` 参数里！
2. **第 20、46、76 行的 `XxxDep = Annotated[...]` 是什么语法？**
   - 它叫**类型别名（Type Alias）**，**1:1 等于你在 TypeScript 里写的 `type PaginationDep = ...`**！把一长串 `Annotated[dict[str, int], Depends(pagination_params)]` 浓缩成一个清爽的单词 `PaginationDep`，以后 30 个路由直接写 `page_cfg: PaginationDep` 即可复用！
3. **逐行拆穿第 52~64 行的 Python `class` 语法（对标 JS `class`）**：
   ```python
   class MockAsyncDBSession:
       def __init__(self) -> None:                  # ① 构造函数 = JS 的 constructor()
           self.closed = False                      # ② self.closed = JS 的 this.closed

       async def query_tasks(self, user_id: str, limit: int, offset: int) -> list[dict[str, Any]]:
           return [
               {"task_id": i, "owner": user_id, "type": "3d_pbr_render"}
               for i in range(offset + 1, offset + min(limit, 3) + 1)  # ③ 左闭右开区间 range
           ]
   ```
   - **为什么定义 `query_tasks(self, user_id, limit, offset)` 写了 4 个参数，第 88 行调用 `await db.query_tasks(user_id=..., limit=..., offset=...)` 却只传了 3 个参数？！**
     - 因为在 JS 里，`this` 是隐式藏在函数肚子里的；而 **Python 规定类的所有实例方法，第 1 个参数必须显式写出来接住当前实例，名字约定俗成叫 `self`**！
     - 当你用点号调用 `db.query_tasks(a, b, c)` 时，Python 解释器会在底层自动把点号左边的实例 `db` 塞进第 1 个参数 `self` 里（变成 `MockAsyncDBSession.query_tasks(db, a, b, c)`），所以你调用时只需要传后面 3 个业务参数！
   - **`range(起点, 终点)` 是什么？**
     - Python 生成连续整数序列的内置工具（比如代替 JS 冗长的 `for (let i = 1; i < 4; i++)`）。
     - **⚠️ 必记区间规则**：和 JS 的 `Array.slice(start, end)` 一样，`range(start, stop)` 是 **【左闭右开 `[start, stop)`】—— 包含起点，不包含终点**！例如 `range(1, 4)` 吐出来的是 `1, 2, 3`（不含 `4`），所以第 59 行末尾才写了 `+ 1`；而 `min(limit, 3)` 就是 `Math.min(limit, 3)`。

---

## 1. 模式一：公共参数抽离（对应 `main.py` 第 11~19 行）

看这两行黄金搭配：
```python
async def pagination_params(
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=50)] = 10,
) -> dict[str, int]:
    return {"page": page, "limit": page_size, "offset": (page - 1) * page_size}

# 把类型声明存成一个简短别名（就像 TS 的 type PaginationDep = ...）
PaginationDep = Annotated[dict[str, int], Depends(pagination_params)]
```

**神奇之处**：
- `Depends(pagination_params)` 注意括号里传的是**函数名本身**（千万别加括号写成 `pagination_params()`！是由 FastAPI 在每次请求来时替你调它）。
- FastAPI 还会**顺藤摸瓜扫描 `pagination_params` 自己的参数**，发现它需要 Query 参数 `page` 和 `page_size`，于是自动把这两个参数也画进 `/agent/tasks` 的 Swagger `/docs` 测试面板里！

---

## 2. 模式二：子依赖树状鉴权链（对应 `main.py` 第 25~48 行）

依赖函数自己也可以继续 `Depends` 别的依赖函数，像乐高积木一样一层套一层：

```text
  业务路由 list_agent_tasks
     └── 依赖 get_current_user (负责拿 Key 查用户表，查不到报 403)
            └── 子依赖 extract_api_key (只负责从 HTTP Header 提取 X-API-Key，没传报 401)
```

看 `main.py` 第 25~29 行一个小细节：
```python
async def extract_api_key(x_api_key: Annotated[str | None, Header()] = None) -> str:
```
为什么变量名叫 `x_api_key`（下划线），前端传的 HTTP 请求头却是 `X-API-Key`（中横线）？
因为 Python 变量名不允许带减号 `-`，所以 **`Header()` 默认会自动把参数名里的下划线 `_` 转换成标准 HTTP 请求头的中横线 `-`（且大小写不敏感）**！

> 💡 **顺手送你一个面试加分冷知识**：如果同一个请求里有 3 个不同的依赖都同时子依赖了 `get_current_user`，FastAPI 在这单次请求里会查 3 次数据库吗？**不会！FastAPI 默认开启请求内依赖缓存（`use_cache=True`），单次 HTTP 请求内同一个依赖只跑 1 次，后面直接复用结果！**

---

## 3. 模式三（重中之重）：带 `yield` 的数据库连接自动回收（`main.py` 第 54~77 行）

这是实战连 PostgreSQL (`pgvector`) 必背的**唯一标准姿势**。我们逐行慢放 `get_db_session` 在一次请求里的 **6 步精确执行时间轴**：

```python
async def get_db_session() -> AsyncGenerator[MockAsyncDBSession, None]:
    session = MockAsyncDBSession()       # 【第 1 步】请求刚进来：打开一个数据库会话
    try:
        yield session                    # 【第 2 步】把 session 递给路由函数，本函数在此【冻结暂停】！
    finally:
        await session.close()            # 【第 5 步】无论路由正常结束还是崩溃，必定回到这里关掉连接！
```

对照下面这张「子依赖鉴权树与 `yield + finally` 6 步精确执行顺序全图」（把这 6 步顺序看懂，你的后端内功直接追平 2 年 Python 工程师）：

![FastAPI Depends 子依赖鉴权链与 yield 6步生命周期图](./README.assets/diagram_depends_yield_lifecycle.svg)

为什么一定要包一层 `try ... finally:`？
因为如果第 ③ 步你的业务代码报错崩了，Python 会把那个异常扔回到暂停的 `yield` 这一行；有了 `finally:` 护体，哪怕天塌下来，`await session.close()` 都 **100% 保证执行**，你的 `4GB XANA` 服务器跑一年也绝不会因为连接池耗尽而死机！

---

## 🎯 本章通关自检（5 题全量验收）

1. 写依赖声明时，应该是 `Depends(get_db_session)` 还是 `Depends(get_db_session())`？真正加括号调用它的人是谁？
2. 参数声明 `user_token: Annotated[str, Header()]` 会自动去 HTTP 请求头里找叫什么名字的 Header？
3. 在 `get_db_session` 里，如果业务路由函数执行到一半抛出了 `ZeroDivisionError` 崩溃，`finally:` 里的 `await session.close()` 还会执行吗？
4. 在 Python `class` 中定义了 `def calc(self, w: int, h: int): ...`，实例化 `box = Box()` 后调用 `box.calc(...)` 时需要传几个参数？`self` 对应 JS 里的什么？
5. `list(range(1, 5))` 生成出来的列表里包含哪几个数字？包含 `5` 吗？

<details>
<summary>👉 点击核对答案</summary>

1. 必须是 `Depends(get_db_session)`（不带括号！传函数引用本身）；真正加括号调用它的是 **FastAPI 依赖注入引擎**（在每次 HTTP 请求到达时自动代调）。
2. 会自动把下划线转为横杠，去请求头里找 `User-Token`（HTTP Header 不区分大小写，`user-token` 同样能匹配）。
3. **一定会执行！** 这正是 `yield` 搭配 `try...finally` 的核心价值——无论路由正常返回还是异常崩溃，都保证释放数据库连接。
4. 只需要传 **2 个参数**（如 `box.calc(10, 20)`）；`self` 对应 JS 里的 `this`，Python 会自动把点号左边的 `box` 实例作为第 1 个参数传给 `self`。
5. 生成 `[1, 2, 3, 4]`，**不包含 `5`**（`range(start, stop)` 是左闭右开区间 `[start, stop)`，同 JS 的 `.slice(1, 5)`）。
</details>
