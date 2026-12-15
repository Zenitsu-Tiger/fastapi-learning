# 06 - 依赖注入系统（`Depends` 与 `yield` 资源托管）

> **本章是 FastAPI 架构设计的灵魂**（对应视频课 `P15~P16` 核心，也是你在 `packflow-ai` 里管理数据库连接、用户鉴权与限流器的标准手段）。

## 本章三大实战模式（对标前端/NestJS 直觉）

1. **模式一：公共参数抽离（类比 React Custom Hook `usePagination()`）**
   - 几十个列表接口都要写 `page`、`page_size`？写一个依赖函数 `pagination_params`，接口参数里写 `page_cfg: Annotated[dict, Depends(pagination_params)]` 即可一处定义、到处复用，且自动体现在 Swagger 文档中！
2. **模式二：子依赖鉴权链（类比 NestJS `Guard`）**
   - `get_api_key`（从请求头提取 `X-API-Key`） ──► `get_current_user`（校验 Key 并查出当前用户及剩余 Credits 积分） ──► 注入业务路由。任何一环校验失败直接 `raise HTTPException(401/403)` 短路拦截。
3. **模式三：带 `yield` 的资源自动清理（数据库连接池必背模板！）**
   - `yield` **之前**的代码在进入路由前执行（如获取数据库 Session）；
   - `yield session` 把对象注入给路由函数使用；
   - `yield` **之后**（写在 `finally:` 块中）的代码在接口返回后自动执行（如关闭 Session、回滚异常事务），彻底杜绝连接泄漏！

## 运行示例

```bash
cd 06_dependencies
uvicorn main:app --reload
```
打开 `/docs`，点击 `/agent/tasks` 接口，尝试传入请求头 `X-API-Key: lyoko-dev-key` 测试鉴权通过与拦截效果。
