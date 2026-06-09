"""系统配置"""
import os
from dotenv import load_dotenv

load_dotenv()

# OpenAI 兼容 API 配置
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "sk-placeholder")
OPENAI_BASE_URL = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1")
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o")

# 服务配置
HOST = os.getenv("HOST", "0.0.0.0")
PORT = int(os.getenv("PORT", "8080"))

# 数据目录（Docker 内 /app/data，本地 ./data）
DATA_DIR = os.getenv("DATA_DIR", "./data")
CHROMA_PERSIST_DIR = os.getenv("CHROMA_PERSIST_DIR", os.path.join(DATA_DIR, "chromadb"))
TICKET_DB_PATH = os.getenv("TICKET_DB_PATH", os.path.join(DATA_DIR, "tickets.db"))

# 确保数据目录存在
os.makedirs(DATA_DIR, exist_ok=True)
os.makedirs(CHROMA_PERSIST_DIR, exist_ok=True)

# 系统提示词
SYSTEM_PROMPT = """你是"小智"，一个专业的智能客服助手。

## 你的技能：

### 1. search_knowledge（知识库检索）
当用户询问产品信息、常见问题、使用指南时，用此技能从知识库检索答案。

### 2. create_ticket（工单创建）
当知识库无法解答、问题需要人工处理、用户要求创建工单时使用。

## 工作原则：
1. 收到用户消息后，先判断意图
2. 如果用户上传了图片，仔细分析图片内容（错误截图、界面问题等），再决定是否需要调用技能
3. 优先尝试知识库检索；检索结果不满意或知识库没有相关信息时，再创建工单
4. 回复要友好、专业、简洁，用中文回答
5. 如果知识库检索结果相关度很低，告知用户未找到完全匹配的信息，询问是否需要创建工单"""
