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

对照完整生命周期图看（把这 6 步顺序看懂，你的后端内功直接追平 2 年 Python 工程师）：

```text
  ① 浏览器发起 GET /agent/tasks
       │
  ② FastAPI 执行 get_db_session()，创建好 session，跑到 `yield session` 原地暂停
       │
  ③ FastAPI 拿着吐出来的 session，运行你的路由函数 `await db.query_tasks(...)`
       │
  ④ 路由函数跑完 `return {...}`（或者倒霉在半路因为大模型超时抛了异常崩溃！）
       │
  ⑤ 【最关键一步！】在把响应发给浏览器之前，FastAPI 立刻唤醒暂停在 yield 处的 get_db_session，
     跳进 `finally:` 代码块，稳稳执行 `await session.close()` 把连接归还给连接池！
       │
  ⑥ 连接安全回收完毕，HTTP JSON 响应正式发回浏览器！
```

为什么一定要包一层 `try ... finally:`？
因为如果第 ③ 步你的业务代码报错崩了，Python 会把那个异常扔回到暂停的 `yield` 这一行；有了 `finally:` 护体，哪怕天塌下来，`await session.close()` 都 **100% 保证执行**，你的 `4GB XANA` 服务器跑一年也绝不会因为连接池耗尽而死机！

---

## 🎯 本章通关自检

1. 写依赖声明时，应该是 `Depends(get_db_session)` 还是 `Depends(get_db_session())`？
2. 参数声明 `user_token: Annotated[str, Header()]` 会自动去 HTTP 请求头里找叫什么名字的 Header？
3. 在 `get_db_session` 里，如果业务路由函数执行到一半抛出了 `ZeroDivisionError` 崩溃，`finally:` 里的 `await session.close()` 还会执行吗？

<details>
<summary>👉 点击核对答案</summary>

1. 必须是 `Depends(get_db_session)`（不带括号！传函数引用本身，让 FastAPI 在每次请求到来时调用它）。
2. 会自动把下划线转为横杠，去请求头里找 `User-Token`（HTTP Header 不区分大小写，`user-token` 同样能匹配）。
3. **一定会执行！** 这正是 `yield` 搭配 `try...finally` 的核心价值——无论路由正常返回还是异常崩溃，都保证释放数据库连接。
</details>
