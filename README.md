# AI 智能客服 Agent 系统

基于 LLM 的智能客服系统，支持知识库检索、工单创建、多模态图片识别，Docker 一键部署。

## 系统架构

```
用户 ──WebSocket──▶ FastAPI Agent ──▶ LLM (多模态)
                        │
                        ├── Skill 1: 知识库检索 (ChromaDB 向量数据库)
                        │
                        └── Skill 2: 工单创建 (SQLite)
```

## 核心功能

| 功能 | 说明 |
|------|------|
| 🧠 智能对话 | 基于 LLM 的自然语言理解与回复 |
| 📚 知识库检索 | ChromaDB 向量数据库，语义搜索 FAQ |
| 🎫 工单创建 | 自动创建工单，SQLite 持久化存储 |
| 🖼️ 图片识别 | 多模态能力，支持上传截图分析问题 |
| 💬 WebSocket | 实时双向通信，打字机效果 |

## 快速启动

### 1. 配置环境变量

```bash
cp .env.example .env
# 编辑 .env，填入你的 API Key
```

### 2. Docker 一键启动

```bash
docker-compose up --build
```

### 3. 访问

打开浏览器访问 http://localhost:8080

## 本地开发（不用 Docker）

```bash
# 安装依赖
pip install -r requirements.txt

# 配置环境变量
cp .env.example .env
# 编辑 .env

# 启动
python main.py
```

## API 接口

| 接口 | 方法 | 说明 |
|------|------|------|
| `/` | GET | 聊天页面 |
| `/ws/chat` | WebSocket | 实时聊天 |
| `/api/chat` | POST | HTTP 聊天（支持图片上传） |
| `/api/tickets` | GET | 查询工单列表 |
| `/api/knowledge/stats` | GET | 知识库统计 |
| `/health` | GET | 健康检查 |

## 技能说明

### Skill 1: 知识库检索
- 基于 ChromaDB 向量数据库
- 内置 10 条默认 FAQ（密码重置、退款、支付等）
- 支持语义搜索，无需完全匹配

### Skill 2: 工单创建
- SQLite 本地存储
- 自动生成工单号（TK-时间戳格式）
- 支持优先级设置（低/中/高）

### 多模态图片识别
- 支持上传 PNG/JPG 图片
- 自动分析截图中的错误信息、界面问题
- 图片内容融入对话上下文

## 项目结构

```
ai-cs-agent/
├── main.py              # FastAPI 入口
├── agent.py             # Agent 调度逻辑
├── config.py            # 配置
├── skills/
│   ├── knowledge_base.py  # 知识库检索技能
│   └── ticket.py          # 工单创建技能
├── static/
│   └── index.html       # 前端界面
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
└── .env.example
```

## 兼容的 LLM 服务

本系统使用 OpenAI 兼容 API，支持：
- OpenAI GPT-4o
- DeepSeek
- 通义千问
- 本地 Ollama
- 其他 OpenAI 兼容服务
