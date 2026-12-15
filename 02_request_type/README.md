# 02 - 四大请求参数体系（Path / Query / JSON Body / Form）

## 本章核心知识点（对标 Express / NestJS）

| 参数来源 | Express / NestJS 对照 | 现代 FastAPI 推荐写法（`Annotated`） | 典型用途 |
| :--- | :--- | :--- | :--- |
| **路径参数** | `req.params.id` / `@Param('id')` | `book_id: Annotated[int, Path(gt=0)]` | 资源唯一标识 `/books/{book_id}` |
| **枚举路径/查询** | TS `union / enum` | 定义 `class Category(str, Enum)` | 限定固定枚举值（Swagger 自动渲染下拉框） |
| **查询参数** | `req.query.page` / `@Query('page')` | `page: Annotated[int, Query(ge=1)] = 1` | 分页、搜索过滤 `/news?page=1&page_size=10` |
| **JSON 请求体** | `req.body` + `DTO` | `payload: RegisterRequest`（继承 `BaseModel`） | 95% 的前后端 API 交互与 Agent 对话入参 |
| **表单请求体** | `application/x-www-form-urlencoded` | `username: Annotated[str, Form()]` | OAuth2 标准登录表单或文件混合上传 |

> **关键顺序铁律**：固定路由（如 `/books/featured`）**必须**声明在动态路径路由（`/books/{book_id}`）前面，否则 `"featured"` 会被当成 `book_id` 去转 `int` 而报 422 错误！

## 优化说明（相比旧版代码）

1. 升级为官方推荐的 `Annotated[类型, 校验器]` 写法，默认值放在 `=` 右侧，类型提示与校验规则彻底解耦。
2. 修复了旧版 `/register` 接口把用户明文密码直接拼回响应结果的安全隐患。

## 运行示例

```bash
cd 02_request_type
uvicorn main:app --reload
```
