# 03 - 响应模型、自动敏感字段过滤与文件响应

## 本章核心知识点

1. **`response_model` 自动脱敏过滤（企业开发必用）**：
   - 数据库对象或内部字典往往带有 `password_hash`、`internal_api_key` 等敏感字段；
   - 只要在装饰器声明 `response_model=UserPublic`，FastAPI 在序列化 JSON 时会**自动剥离所有不在 `UserPublic` 里的字段**，彻底杜绝数据误泄露。
2. **多形态响应类**：`HTMLResponse`（返回网页片段）、`FileResponse`（返回图片/压缩包文件下载）。
3. **`HTTPException` 标准业务抛错**：找不到资源时直接 `raise HTTPException(status_code=404, detail="...")`。

## 本章修复的两个经典踩坑记录

1. **严禁在路由路径前加 `f`（`f-string` 陷阱）**：
   - ❌ `@app.get(f"/news/{id}")` —— Python 会在启动时把内置函数 `id` 求值替换成 `"/news/<built-in function id>"`，导致路由彻底失效！
   - ✅ `@app.get("/news/{news_id}")` —— 必须是普通字符串，且参数名推荐避开 Python 内置函数名 `id`。
2. **严禁写脆弱的相对路径 `"./A.jpg"`**：
   - 统一使用 `BASE_DIR = Path(__file__).resolve().parent` 锚定当前脚本所在目录，无论从根目录还是子目录启动 `uvicorn` 都不会报 `FileNotFoundError`。

## 运行示例

```bash
cd 03_response_models
uvicorn main:app --reload
```
