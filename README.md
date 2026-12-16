# FastAPI × Python AI 工程核心深度图解笔记（零黑盒精修版）

> **仓库定位**：面向有 6 年 TypeScript / Node / Three.js 全栈经验开发者的 **「零黑盒」Python AI 语法桥梁与 FastAPI 核心机制深度图解库**。拒绝默认你背熟 Python 冷门语法糖——所有陌生符号（`dict/tuple/set`、`TypedDict` vs `BaseModel`、`@decorator`、`@wraps`、`*args/**kwargs`、`Annotated`、`pathlib.Path /` 重载、`Depends + yield` 后台代调、`SSE` 流式半包切分）均配备 **1:1 前端代码对照 + 13 张暗黑风 SVG 矢量解剖图 + 费曼通关题库**。

---

## 循序渐进 6 步零黑盒精修路线（不赶时间，每章彻底吃透再进下一关）

| 顺序 | 章节目录 | 核心攻克目标 | 运行方式 |
| :---: | :--- | :--- | :--- |
| **Step 1** | [00_ts_to_python_ai_bridge](./00_ts_to_python_ai_bridge/) | **TS → Python AI 语法桥梁**：`TypedDict` vs `Pydantic`、`**kwargs` 解包、推导式、装饰器、`asyncio.gather`、`async yield` 及 `0` 值避坑 | `python 00_ts_to_python_ai_bridge/main.py` |
| **Step 2** | [01_basics](./01_basics/) | **应用骨架与协程铁律**：`lifespan` 资源生命周期、`async def`（事件循环）与普通 `def`（外部线程池防卡死）选型边界 | `cd 01_basics && uvicorn main:app --reload` |
| **Step 3** | [02_request_type](./02_request_type/) | **四大入参校验体系**：现代 `Annotated` 写法下的 `Path`、`Query`、`Enum`、`Pydantic JSON Body` 与 `Form` | `cd 02_request_type && uvicorn main:app --reload` |
| **Step 4** | [03_response_models](./03_response_models/) | **响应脱敏与文件流**：`response_model` 自动剥离敏感字段、`FileResponse`、`Path(__file__)` 路径锚定与路由 `f-string` 避坑 | `cd 03_response_models && uvicorn main:app --reload` |
| **Step 5** | [06_dependencies](./06_dependencies/) | **依赖注入三大模式（核心）**：公共参数复用、子依赖鉴权链（`X-API-Key`）、带 `yield + finally` 的数据库会话自动清理 | `cd 06_dependencies && uvicorn main:app --reload` |
| **Step 6** | [09_middleware_and_sse](./09_middleware_and_sse/) | **毕业终章（替代 P12~P16 视频）**：CORS、洋葱计时中间件、全局业务异常捕获、`StreamingResponse (SSE)` 多事件流与 `/demo` 实时可视化打字机调试台 | `cd 09_middleware_and_sse && uvicorn main:app --reload` |

---

## 环境激活与一键运行

```bash
# 1. 激活项目根目录虚拟环境
# Windows PowerShell:
.venv\Scripts\activate
# macOS / Linux:
source .venv/bin/activate

# 2. 先跑通 00 章 Python AI 核心语法桥接脚本
python 00_ts_to_python_ai_bridge/main.py

# 3. 体验 09 章 AI Agent SSE 流式可视化调试台
cd 09_middleware_and_sse
uvicorn main:app --reload
# 浏览器打开 http://127.0.0.1:8000/demo 点击按钮即可体验实时流式输出！
```
