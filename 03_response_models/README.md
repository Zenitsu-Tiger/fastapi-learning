# 03 · 响应模型安检门、文件响应与两大经典踩坑解剖（深度图解版）

上一章管的是**「怎么严查前端传进来的数据」**，这一章管的是**「怎么管住后端吐出去的数据」**——怎么防止手滑把用户的密码哈希或内部密钥连带返回给浏览器？怎么直接给前端返回一张图片或下载一个压缩包？同时彻底复盘你半年前在这章留下的 **两个极具代表性的 Python 踩坑现场**！

运行方式：`cd 03_response_models` 执行 `uvicorn main:app --reload`，打开 http://127.0.0.1:8000/docs 。

---

## 0. 零基础第 0 步：为什么要多此一举写 `response_model=UserPublicOut`？

新手常问：*“我在函数最后 `return user_dict` 不就完事了吗？干嘛还要在头顶 `@app.post("/users", response_model=UserPublicOut)` 多写一个模型？”*

对照下面这张「出厂自动安检剪裁门与两大踩坑对比图」，一眼就能看穿它的安全价值：

![出厂安检门 response_model 自动脱敏与经典踩坑图](./README.assets/diagram_response_gate_and_pitfalls.svg)

```text
  数据库刚存完/查出来的原始记录 raw_db_record：
  {
    "username": "lyoko",
    "email": "a@b.com",
    "password": "my_super_secret_password",   ◄── 高危隐私！
    "internal_secret": "never_exposed"        ◄── 内部字段！
  }
                 │
                 ▼ 经过装饰器上的安检门 response_model=UserPublicOut (白名单里只有 username 和 email)
                 │  1. 自动剪掉不在白名单里的 password 和 internal_secret！
                 │  2. 校验留下的字段类型是否合法（防后端自己写 Bug 吐出脏数据）！
                 │  3. 把输出结构画进 Swagger /docs 文档，前端看一眼就知道返回值长啥样！
                 ▼
  浏览器真正收到的干净 JSON：
  {
    "username": "lyoko",
    "email": "a@b.com"
  }
```

**企业级黄金搭档（见 `main.py` 第 19~40 行）**：
写用户或配置相关模块时，永远成对定义两个 `BaseModel`——
- **`XxxIn` / `XxxCreate`**：管进门（含密码或写入专用字段）；
- **`XxxOut` / `XxxPublic`**：挂在 `response_model=` 上管出门（只留允许公开展示的安全字段）。这样哪怕你在函数里偷懒直接把整行数据库对象 `return` 出去，也绝无泄密风险！

---

## 1. 两个血泪踩坑现场的显微镜级复盘

### ① 致命坑 A：为什么路由装饰器写成 `@app.get(f"/news/{id}")` 会彻底崩盘？

半年前你在旧代码第 39 行随手写了一个字母 `f`：`@app.get(f"/news/{id}")`。就这一个字母 `f`，引发了双重事故！我们慢动作回放 Python 启动那一瞬间发生了什么：

```text
【错误的 f-string 写法】： @app.get(f"/news/{id}")
  - 在 Python 里，带 f 的字符串会在【这行代码被加载的那一微秒】立刻去当前全局变量里找叫 id 的东西塞进去！
  - 偏偏 Python 自带一个内置函数就叫 id()（用来查对象内存地址）！
  - 于是代码刚启动，路由路径就被求值篡改成了： "/news/<built-in function id>" ！
  - 结果：你去访问 "/news/3"，永远 404！因为 FastAPI 根本没见过 "{id}" 这三个字符！

【正确的普通字符串写法】： @app.get("/news/{news_id}")
  - 不加 f！原封不动把字符串 "/news/{news_id}" 交给 FastAPI。
  - FastAPI 看到字符串里有花括号，才明白：“哦！这是留给以后 HTTP 请求进来时提取动态参数的占位槽！”
  - 顺手好习惯：变量名写成 news_id / book_id，尽量别用 id、type、list 这些和 Python 内置函数重名的词。
```

### ② 隐蔽坑 B：为什么读本地文件千万别写 `"./A.jpg"`？

旧代码写的是 `return FileResponse("./A.jpg")`。
- 在 Python 里，`.`（当前目录）**不是指 `main.py` 所在的文件夹，而是指你打开黑框框终端敲命令时所在的文件夹**！
  - 如果你在 `03_response_models` 里面启动，`.` 是 `03_response_models`，能找到图片；
  - 如果你在根目录敲 `uvicorn 03_response_models.main:app`，`.` 变成了根目录 `fastapi-learning`，程序立刻去根目录找 `A.jpg`，当场报错 500 崩溃！
- **永久根治公式（`main.py` 第 10、50 行，背下来终生受用）**：
  ```python
  from pathlib import Path

  # __file__ 是当前这个 .py 文件自己的路径；.resolve().parent 就是它所在的文件夹绝对路径！
  BASE_DIR = Path(__file__).resolve().parent
  image_path = BASE_DIR / "A.jpg"   # 注意 Path 对象直接用斜杠 / 拼路径，自动兼容 Windows(\) 和 Mac(/)！
  ```

---

## 2. 非 JSON 响应类与 `HTTPException` 短路抛错

1. **默认情况**：你在 FastAPI 函数里 `return dict / list / BaseModel`，框架默认用 `JSONResponse` 转成 JSON 发给前端。
2. **返回 HTML 或文件流**：
   - 返回网页片段：`@app.get("/html", response_class=HTMLResponse)` 直接返回 HTML 字符串（第 `09` 章内置的流式调试页面就是用它实现的）。
   - 返回静态图片/导出的 `.glb` 文件：`FileResponse(image_path)`（底层自动使用异步分块发送并自动根据后缀补齐 `Content-Type: image/jpeg`）。
3. **业务报错怎么中断？—— 随时随地 `raise HTTPException`**（`main.py` 第 52、60 行）：
   - 不像 Express 还要小心翼翼写 `return res.status(404).json(...)`（忘了写 `return` 还会往下跑报错），Python 里只要 `raise HTTPException(status_code=404, detail="新闻不存在")`，函数立刻原地中止，前端收到标准的 `{"detail": "新闻不存在"}` 与 404 状态码。

---

## 🎯 本章通关自检

1. 路由函数返回了 `{"news_id": 1, "title": "A", "content": "B", "secret_author": "X"}`，而装饰器写了 `response_model=NewsOut`（只定义了前 3 个字段），前端能看到 `secret_author` 吗？
2. 为什么在 Python 里拼同目录下的文件推荐用 `Path(__file__).resolve().parent / "config.json"` 而不是 `"./config.json"`？
3. `@app.get(f"/items/{item_id}")` 错在哪里？会报什么错？

<details>
<summary>👉 点击核对答案</summary>

1. 看不到。`response_model=NewsOut` 会自动把不在 `NewsOut` 白名单中的 `secret_author` 过滤剥离。
2. `"./config.json"` 依赖启动终端时的工作目录（换目录启动就会找不到文件），而 `Path(__file__).resolve().parent` 永远锚定当前 `.py` 代码文件所在的真实目录，且 `/` 拼接跨 Windows / macOS 自动适配路径分隔符。
3. 错在路径字符串前多了 `f`（`f-string`）。Python 会在模块加载时立刻尝试查找名为 `item_id` 的全局变量，直接抛出 `NameError: name 'item_id' is not defined` 导致服务无法启动。
</details>
