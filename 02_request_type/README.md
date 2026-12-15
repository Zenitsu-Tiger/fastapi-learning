# 02 · 四大请求参数体系与 `Annotated` 校验解耦（深度图解版）

前端调后端 HTTP 接口时，传过来的数据无非藏在 **4 个口袋** 里：URL 路径里、URL 问号 `?` 后面、JSON 请求体里、或者传统表单 Form 里。在 Express 里你得分别写 `req.params`、`req.query`、`req.body`，还得自己引第三方库判空校验；而 **FastAPI 只看你函数参数的类型声明，就能全自动去对应的口袋掏数据、转类型、拦截非法入参并生成 Swagger 文档**！

运行方式：`cd 02_request_type` 执行 `uvicorn main:app --reload`，打开 http://127.0.0.1:8000/docs 边点 `Try it out` 边对照阅读。

---

## 0. 零基础第 0 步：FastAPI 是靠什么规则自动猜出数据在哪个口袋里的？

先看下面这张「四口袋自动分拣与 `Annotated` 三段式拆解总图」，10 秒看穿整章核心骨架：

![FastAPI 四口袋参数分拣与 Annotated 语法显微镜图](./README.assets/diagram_four_pockets_and_annotated.svg)

```text
一个请求飞过来： POST /books/42?page=1&keyword=threejs
                Content-Type: application/json
                Body: {"username": "lyoko", "password": "********"}

FastAPI 扫描你路由函数的每一个参数，按下面 4 条优先级对号入座：
  1. 参数名出现在路由花括号里 (如 {book_id})   ──► 去【口袋 1：Path 路径参数】掏 ("42" 自动转成整数 42)
  2. 参数类型是基础类型 (int/str/bool/Enum)   ──► 去【口袋 2：Query 问号查询参数】掏 (page=1, keyword="threejs")
  3. 参数类型继承自 Pydantic BaseModel        ──► 去【口袋 3：JSON 请求体 Body】掏并逐字段校验
  4. 参数显式标注了 Form() / File()           ──► 去【口袋 4：Form 表单请求体】掏
```

也就是说，哪怕你偷懒不写 `Path()` / `Query()`，只要写 `async def demo(book_id: int, page: int = 1, user: UserRegisterInput)`，FastAPI 也已经知道 `book_id` 在路径里、`page` 在问号后、`user` 在 JSON Body 里了！那为什么要加上 `Annotated[..., Path(...)]` 呢？往下看第 1 节！

---

## 1. 语法显微镜：彻底拆穿 `Annotated[int, Path(gt=0)]` 这坨方括号！

你半年前学的是老写法：`book_id: int = Path(..., gt=0)`。老写法有个很讨厌的毛病——把校验器塞在了默认值 `=` 后面，而且还得写三个莫名其妙的点 `...`（代表必填）。

现代 FastAPI 官方统一推荐 **`Annotated`**（见 `main.py` 第 22、33 行）。别被这个单词吓到，把它拆成 **「两格抽屉 + 右边默认值」** 一眼就懂：

```text
  参数名          第 1 格：给编辑器看的纯类型     第 2 格：给 FastAPI 看的校验说明书      真正的默认值 (没写就代表必填!)
    │                     │                                │                              │
    ▼                     ▼                                ▼                              ▼
  page : Annotated[      int      ,       Query(ge=1, description="页码")       ]       = 1
```

**常用数字与字符串校验开关速查（不用死记，用时扫一眼）**：
- 数字大小（英文首字母缩写）：
  - `gt=0`（**g**reater **t**han：严格 `> 0`）
  - `ge=1`（**g**reater or **e**qual：`>= 1`）
  - `lt=100`（`< 100`）、`le=100`（`<= 100`）
- 字符串长度：`min_length=2`、`max_length=50`、`pattern=r"^[a-z0-9_]+$"`（正则校验）。
- **如果传入的数据违反了任何一条？** 你的业务函数连一行都不会执行，FastAPI 直接在门口自动拦下并返回标准的 `HTTP 422 Unprocessable Entity` JSON，连哪个字段错了、为什么错都帮前端写得明明白白！

---

## 2. 路由顺序碰撞坑：为什么固定路由必须写在 `{动态路由}` 上面？

看 `main.py` 第 16~24 行：
```python
@app.get("/books/featured")        # ① 固定路径：必须在上面！
async def get_featured_book(): ...

@app.get("/books/{book_id}")       # ② 动态通配路径：必须在下面！
async def get_book(book_id: int): ...
```

**手算如果写反了会发生什么**：
FastAPI 的路由表是从上往下逐条比对的。如果你把 `/books/{book_id}` 写在第 1 条，当浏览器访问 `/books/featured` 时：
1. 第 1 条 `/books/{xxx}` 一看：“哟，前缀是 `/books/`，后面跟了一段字符串 `'featured'`，匹配成功！让我把 `'featured'` 转成 `book_id: int`！”
2. `'featured'` 转整数失败 ──► 当场报错 **`422: Input should be a valid integer`**！底下的 `get_featured_book` 永远没有机会被访问到！

---

## 3. 枚举参数 `Enum` 与 JSON Body vs Form 的选型铁律

1. **枚举类 `class BookCategory(str, Enum)`（`main.py` 第 9 行）**：
   - 同时继承 `str` 和 `Enum` 是固定写法（继承 `str` 是为了让 JSON 序列化和 Swagger 文档直接把它识别为字符串）。
   - 好处：如果前端乱传 `/categories/cooking`，不在你定义的 3 个枚举值里，门口自动 422 拦截；且打开 `/docs` 测试时会自动变成爽快的下拉选择框。
2. **什么时候用 `BaseModel`（JSON），什么时候用 `Form`？**
   - 在你的 `packflow-ai` 以及 99% 的现代前后端分离应用里，**前端 `fetch / axios` 发请求一律走 `Content-Type: application/json`，后端一律写 `class XxxRequest(BaseModel)`**（支持多层嵌套对象、数组，表达力极强）。
   - `Form(...)` 只在两种特殊场景才用：① 对接老式 HTML `<form>` 或 OAuth2 标准密码流表单；② 同一个请求里既要上传二进制大文件（`UploadFile`）又要附带几个表单字段（因为传文件必须走 `multipart/form-data`，不能走纯 JSON）。

---

## 🎯 本章通关自检

1. 下面这个参数声明中，它是必填还是可选？数据从哪个口袋取？允许传 `0` 吗？
   `limit: Annotated[int, Query(ge=1, le=50)] = 20`
2. 如果你定义了 `@app.get("/users/{user_id}")` 在前，`@app.get("/users/me")` 在后，访问 `/users/me` 会发生什么？
3. 在 `packflow-ai` 里，前端发送对话请求 `{ "prompt": "生成咖啡盒", "pbr": { "roughness": 0.3 } }`，后端该用 `Query`、`Form` 还是 `Pydantic BaseModel` 接收？

<details>
<summary>👉 点击核对答案</summary>

1. 可选参数（因为末尾有默认值 `= 20`）；从 URL 问号后的 **Query 查询参数** 取；不允许传 `0`（因为 `ge=1` 要求 `>= 1`，传 `0` 会自动返回 422 错误）。
2. `"me"` 会被上面的动态路由抢先捕获当成 `user_id` 处理（如果 `user_id` 是 `int` 则报 422 校验错误；如果是 `str` 则去查名叫 `"me"` 的用户），下面的 `/users/me` 永远进不去。必须把固定路由 `/users/me` 挪到上面。
3. 必须用嵌套的 **`Pydantic BaseModel`**（JSON 请求体）。
</details>
