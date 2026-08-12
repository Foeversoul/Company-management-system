# Dify 集成故障排查与修复报告

> 日期：2026-08-10
> 问题：公司管理系统的 AI 对话功能中，Dify 服务无法正常使用
> 结论：**已修复并验证通过**

## 一、问题现象

通过管理系统「AI 对话」发送消息时，对话无法正常返回（后端日志出现 `cloud → dify` 切换失败记录）。
进一步排查发现 Dify 平台整体不可用：`http://localhost`（Dify 控制台）与 `http://localhost/v1`（Service API）均无法访问。

## 二、排查过程（按 5 项检查要求）

### 1. Dify API 连接状态及配置参数

- **状态检查**：Dify 全部容器（docker-api/docker-worker/docker-nginx 等 14 个）此前被 `docker compose down` 删除，部署目录缺失，宿主 80 端口无服务监听。
- **配置核对**：管理系统 [.env](file:///d:/项目管理/项目一  公司管理系统/project/.env) 中 `DIFY_BASE_URL=http://host.docker.internal/v1` 正确（容器内经宿主 80 反代访问 Dify）；但 `DIFY_API_KEY` 为旧值 `app-company-kb-Pw2rbQ4iHm`，与新平台创建的应用 Key 不一致。

### 2. 网络环境验证

- Dify 14 容器重建后全部 `healthy`（api/worker/nginx/db_postgres/redis/weaviate 等）。
- 验证 `http://localhost/v1/chat-messages` 可达（经 nginx 反代返回响应），容器内 plugin_daemon 访问 `marketplace.dify.ai` 返回 HTTP 200，网络链路正常。

### 3. 系统日志中的 Dify 集成错误

后端日志关键错误记录：

```
Dify 工作流调用失败(401 ...)，回退本地 RAG        # 旧 API Key 鉴权失败
AI 服务切换失败: cloud → dify                      # Dify 不可用导致回滚
```

Dify plugin_daemon 日志：

```
install marketplace ... "difypkg: not a valid difypkg file"   # 插件下载失败
```

### 4. Dify 服务基础功能测试

按步骤测试并逐项修复：

| 测试项 | 结果 | 修复动作 |
|--------|------|----------|
| 登录控制台 API | 400 `Invalid encrypted data` | 登录密码需 Base64 编码后提交 |
| 创建知识库（economy 索引） | ✅ | 4 份制度文档上传并完成索引 |
| 导入 DSL 工作流并发布 | ✅ | 应用 `8e41a8a4-...`，advanced-chat 模式 |
| 调用 `chat-messages` | 400 `Provider deepseek does not exist` | 安装 DeepSeek 模型供应商插件（见下） |
| 调用 `chat-messages` | 400 `Model is not configured` | 为 DeepSeek 配置 API Key 凭据 |
| 调用 `chat-messages` | **200 ✅** | DeepSeek 正常生成回答 |

### 5. 管理系统中调用 Dify 的代码合规性

检查 [rag_service.py](file:///d:/项目管理/项目一  公司管理系统/project/backend/app/services/rag_service.py)：

- `_dify_payload` 构造请求体：`inputs`（query/user_id/role_code/department/history 5 个必填变量）、顶层 `query`、`response_mode`、`user`——与 Dify 官方 advanced-chat API 文档一致。
- 调用 `POST {DIFY_BASE_URL}/chat-messages`，`Authorization: Bearer {DIFY_API_KEY}`——符合官方规范。
- 流式模式解析 `message` / `agent_message` 事件增量文本——符合官方 SSE 协议。
- 结论：**调用代码本身符合官方文档，问题不在代码实现**。

## 三、根本原因

| # | 原因 | 影响 |
|---|------|------|
| 1 | Dify 部署目录与容器被删除，平台整体不可用 | 后端切换 Dify 被拒，对话回退本地 RAG |
| 2 | Dify 1.16 采用**插件架构**，DeepSeek 模型供应商需安装 `langgenius/deepseek` 插件 | 直接配置模型报 `Provider deepseek does not exist` |
| 3 | 从 marketplace 下载插件时使用错误版本号 `0.0.8` | 下载接口返回 `plugin unique identifier is invalid`（实际最新为 `0.0.19`，且需完整哈希标识符） |
| 4 | 插件安装后未配置供应商 `api_key` 凭据 | 调用工作流报 `Model is not configured` |
| 5 | 管理系统 `.env` 的 `DIFY_API_KEY` 为旧值 | 即使 Dify 恢复，对话仍因鉴权失败回退 |

## 四、解决方案

### 1. 完整重建 Dify 平台

```bash
# 部署目录 D:\dify\docker（官方 1.16.0 compose + 配置）
cd D:\dify\docker
docker compose up -d          # 14 容器全部启动，健康检查通过
```

初始化：登录管理员（密码需 Base64）、创建知识库（economy 索引）、上传 4 份制度文档、
导入 DSL 应用、发布工作流、创建 API Key——完整脚本见 `D:\dify\docker\setup_dify.ps1`。

### 2. 安装 DeepSeek 模型供应商插件（Dify 1.16 插件架构）

关键：marketplace 下载接口要求**完整哈希标识符**，简单 `langgenius/deepseek:0.0.8` 会报错：

```bash
# 从 manifest.json 查询真实版本（本机为 0.0.19）后按完整标识符下载
curl -sS -o deepseek.difypkg \
  "https://marketplace.dify.ai/api/v1/plugins/download?unique_identifier=langgenius%2Fdeepseek%3A0.0.19%401aa3c64e2f50179afe8410ad79412dab92bf5919a27da8e2b13071b5e5f8ce81"

# 控制台 API 上传 + 安装
POST /console/api/workspaces/current/plugin/upload/pkg        # multipart: pkg=@deepseek.difypkg
POST /console/api/workspaces/current/plugin/install/pkg      # {"plugin_unique_identifiers":[...]}
# 成功标志（plugin_daemon 日志）："Installed model: deepseek" / "local runtime ready"
```

### 3. 配置 DeepSeek 凭据

```bash
POST /console/api/workspaces/current/model-providers/deepseek/credentials
# body: {"credentials":{"api_key":"sk-..."}}   → 返回 201 {"result":"success"}
```

### 4. 更新管理系统配置并重启

```bash
# .env 中更新 DIFY_API_KEY 为新值 app-VuGKOAOYd1cMmrO9RTBpVmDW
cd project
docker compose up -d backend     # 重启后端使新配置生效
```

## 五、验证结果

### 1. Dify Service API 直连

```
POST /v1/chat-messages  →  HTTP 200
answer: "你好！我是你的公司智能助手，很高兴为你服务..."
metadata.usage.total_tokens: 263
```

### 2. 管理系统端到端（Boss 账号）

- **切换**：`POST /api/v1/ai-service/switch` → `已切换到「Dify 平台」`，日志记录 `cloud → dify，操作人 杨总`
- **状态**：`active_provider: dify`，`dify.available: true`
- **非流式对话**（"差旅费报销流程是什么？"）→ 200，返回完整报销标准表格 + 6 步流程图 + 注意事项，来源标注《财务制度-报销流程.md》各章节，`consume_time: 4076ms`
- **流式对话**（"员工加班有什么规定？"）→ 200，192 个 SSE 数据块，完整回答加班规定
- **后端日志**：`Dify 工作流完成: N 个来源, 耗时=XXXXms`（确认真实走 Dify 工作流，非本地回退）

## 六、预防措施

1. **Dify 独立部署目录勿删**：`docker compose down` 会删容器，重建后插件/凭据需重新配置。
2. **插件版本查询**：从 `https://marketplace.dify.ai/api/v1/dist/plugins/manifest.json` 获取真实 `latest_version` 与 `latest_package_identifier`（含哈希），勿写死版本号。
3. **凭据与 Key 集中管理**：Dify 应用 API Key 变更后同步更新项目 `.env` 与 `deploy/.env.example`。
4. **重建后核对清单**：插件安装 → 凭据配置 → 知识库存在 → 工作流已发布 → `.env` Key 一致。
