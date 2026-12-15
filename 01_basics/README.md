# 01 - FastAPI 入门基础与事件循环铁律

## 本章核心知识点

1. **应用骨架与自动 OpenAPI 文档**：启动后自动生成交互式 `/docs`（Swagger UI）与 `/redoc`。
2. **`lifespan` 生命周期管理（现代标准写法）**：替代已废弃的 `@app.on_event("startup")`，用 `asynccontextmanager` + `yield` 在服务启动时初始化连接池（如 Redis / HTTP Client）、关闭时优雅释放。
3. **工程第一铁律：`async def` vs 普通 `def` 怎么选？（前端/Node 老手必看）**
   - **`async def`（运行在主线程 Event Loop 上）**：函数体内使用的是**非阻塞异步库**（如 `await AsyncOpenAI`、`await httpx.AsyncClient`、`await asyncpg`）或纯内存快速计算时，一律用 `async def`。
   - **普通 `def`（FastAPI 自动丢进外部线程池执行）**：如果函数体内不得不调用**同步阻塞操作**（例如旧版同步 SDK、`time.sleep`、重度同步文件解析 `PyMuPDF`），**必须去掉 `async` 写成普通 `def`**！否则写在 `async def` 里的同步阻塞代码会像在 Node.js 主线程里跑死循环一样，把所有并发用户的请求全部卡死！

## 运行示例

```bash
cd 01_basics
uvicorn main:app --reload
```
打开 http://127.0.0.1:8000/docs 查看接口文档。
