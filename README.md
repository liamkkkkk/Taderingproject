# 招标文件生成系统

基于Langchain的多智能体并行生成框架，集成RAG混合检索、MCP实时校验和SSE流式输出。

## 🌟 核心特性

### 1. 多智能体并行生成框架
- **ReactAgent架构**: 每个章节由独立的ReactAgent处理，专注于特定任务
- **并发执行**: 支持多个Agent并行工作，显著提升生成效率
- **智能编排**: MultiAgentOrchestrator管理Agent协调与任务分配

### 2. RagHandler混合检索引擎
- **ChromaDB向量检索**: 基于语义相似度的高精度召回
- **Elasticsearch全文检索**: 基于关键词匹配的精确检索
- **混合策略**: 加权融合两种检索结果，实现最佳召回效果
- **智能重排**: 基于文档时效性和相关性进行结果重排

### 3. MCP实时对接
- **外部知识库集成**: 通过MCP协议连接合规性知识库
- **实时校验**: 生成过程中自动进行合规性检查
- **多源验证**: 支持同时连接多个MCP服务器进行交叉验证

### 4. StreamingAgent流式输出
- **SSE实时推送**: 通过Server-Sent Events实现实时进度更新
- **可视化界面**: 前端实时展示生成进度和Agent状态
- **交互控制**: 支持暂停、继续、中断等操作
- **心跳保活**: 自动发送心跳消息保持连接

## 📁 项目结构

```
TanderingProjectdemo/
├── config/                  # 配置文件
│   ├── config.yaml          # 系统配置
│   └── prompts.py           # 提示词模板
├── core/                    # 核心组件
│   ├── agents.py            # 多智能体系统
│   ├── rag_handler.py       # RAG混合检索引擎
│   ├── mcp_connector.py     # MCP连接器
│   ├── streaming_agent.py    # 流式输出Agent
│   └── coordinator.py      # 系统协调器
├── storage/                 # 存储层
│   ├── chroma_store.py      # ChromaDB向量存储
│   └── es_store.py         # Elasticsearch全文存储
├── api/                     # API服务
│   ├── main.py              # FastAPI主服务
│   └── stream.py           # SSE流式端点
├── frontend/                # 前端界面
│   ├── index.html           # 主页面
│   └── streaming.js        # SSE客户端
├── examples/               # 示例代码
│   └── demo.py             # 演示脚本
├── requirements.txt         # Python依赖
└── README.md              # 项目文档
```

## 🚀 快速开始

### 环境要求

- Python 3.9+
- Node.js 16+ (可选，用于前端开发)
- Elasticsearch 8.x (可选，用于全文检索)
- OpenAI API Key

### 安装步骤

1. **克隆项目**
```bash
git clone <repository-url>
cd TanderingProjectdemo
```

2. **创建虚拟环境**
```bash
python -m venv venv
source venv/bin/activate  # Linux/Mac
# 或
venv\Scripts\activate     # Windows
```

3. **安装依赖**
```bash
pip install -r requirements.txt
```

4. **配置环境变量**
创建 `.env` 文件：
```bash
OPENAI_API_KEY=your_openai_api_key_here
```

5. **启动Elasticsearch (可选)**
```bash
# 使用Docker
docker run -d -p 9200:9200 -e "discovery.type=single-node" \
  -e "xpack.security.enabled=false" \
  docker.elastic.co/elasticsearch/elasticsearch:8.11.0
```

6. **启动API服务**
```bash
python -m api.main
```

服务将在 `http://localhost:8000` 启动

7. **打开前端界面**
在浏览器中打开 `frontend/index.html`

## 📖 使用指南

### 1. 通过API使用

#### 生成招标文件

```bash
curl -X POST "http://localhost:8000/api/generate" \
  -H "Content-Type: application/json" \
  -d '{
    "project_name": "智慧城市建设项目",
    "description": "建设城市大脑和智慧交通系统",
    "requirements": "数据中台、AI分析、多部门协同",
    "tech_domain": "软件开发",
    "budget": "5000万元",
    "streaming": true
  }'
```

响应：
```json
{
  "session_id": "uuid",
  "streaming": true,
  "message": "文档生成已开始，请通过SSE接口接收实时更新"
}
```

#### 接收SSE流

```bash
curl -N "http://localhost:8000/api/stream/{session_id}"
```

#### 控制生成过程

```bash
# 暂停
curl -X POST "http://localhost:8000/api/control/{session_id}" \
  -H "Content-Type: application/json" \
  -d '{"action": "pause"}'

# 继续
curl -X POST "http://localhost:8000/api/control/{session_id}" \
  -H "Content-Type: application/json" \
  -d '{"action": "resume"}'

# 中断
curl -X POST "http://localhost:8000/api/control/{session_id}" \
  -H "Content-Type: application/json" \
  -d '{"action": "interrupt"}'
```

#### 混合检索

```bash
curl -X POST "http://localhost:8000/api/search" \
  -H "Content-Type: application/json" \
  -d '{
    "query": "政府采购项目技术规格",
    "top_k": 5
  }'
```

#### 合规性检查

```bash
curl -X POST "http://localhost:8000/api/compliance" \
  -H "Content-Type: application/json" \
  -d '{
    "content": "付款方式：合同签订后支付30%...",
    "content_type": "business_terms"
  }'
```

### 2. 通过前端使用

1. 打开浏览器访问 `frontend/index.html`
2. 填写项目信息表单
3. 点击"开始生成"按钮
4. 实时查看生成进度
5. 使用控制面板管理生成过程

### 3. 程序化使用

```python
import asyncio
from core.coordinator import TenderingCoordinator

async def main():
    coordinator = TenderingCoordinator()
    
    project_info = {
        "project_name": "示例项目",
        "description": "项目描述",
        "requirements": "需求说明",
        "streaming": False
    }
    
    result = await coordinator.generate_tendering_document(project_info)
    
    if result["success"]:
        print("生成成功！")
        for chapter, content in result["results"].items():
            print(f"{chapter}: {len(content['content'])} 字符")

asyncio.run(main())
```

## 🔧 配置说明

### config/config.yaml

主要配置项：

```yaml
# LLM配置
llm:
  model: "gpt-4"
  temperature: 0.7
  max_tokens: 2000

# RAG配置
rag:
  vector_weight: 0.5      # 向量检索权重
  fulltext_weight: 0.5   # 全文检索权重
  top_k: 5               # 返回结果数
  rerank: true           # 是否重排

# Agent配置
agents:
  max_concurrent: 3      # 最大并发数
  timeout: 300           # 超时时间(秒)

# 流式输出配置
streaming:
  enabled: true
  heartbeat_interval: 15  # 心跳间隔(秒)
```

## 📊 API端点

| 端点 | 方法 | 描述 |
|------|------|------|
| `/` | GET | 系统信息 |
| `/health` | GET | 健康检查 |
| `/status` | GET | 系统状态 |
| `/api/generate` | POST | 生成招标文件 |
| `/api/stream/{id}` | GET | SSE流式输出 |
| `/api/control/{id}` | POST | 控制生成过程 |
| `/api/search` | POST | 混合检索 |
| `/api/compliance` | POST | 合规性检查 |
| `/api/sessions` | GET | 列出会话 |
| `/api/data/seed` | POST | 导入示例数据 |

## 🎯 运行Demo

```bash
python examples/demo.py
```

Demo包含以下演示：
1. 系统状态检查
2. 混合检索演示
3. 合规性检查演示
4. 基础文档生成
5. 流式文档生成

## 🤝 贡献指南

欢迎贡献代码！请遵循以下步骤：

1. Fork本仓库
2. 创建特性分支 (`git checkout -b feature/AmazingFeature`)
3. 提交更改 (`git commit -m 'Add some AmazingFeature'`)
4. 推送到分支 (`git push origin feature/AmazingFeature`)
5. 开启Pull Request

## 📝 许可证

本项目采用 MIT 许可证 - 详见 LICENSE 文件

## 🙏 致谢

- [Langchain](https://github.com/langchain-ai/langchain) - 强大的LLM应用框架
- [ChromaDB](https://www.trychroma.com/) - 开源向量数据库
- [Elasticsearch](https://www.elastic.co/) - 分布式搜索引擎
- [FastAPI](https://fastapi.tiangolo.com/) - 现代Web框架

## 📧 联系方式

如有问题或建议，请通过以下方式联系：

- 提交Issue
- 发送邮件至: your-email@example.com

## 🚧 待办事项

- [ ] 支持更多LLM模型
- [ ] 增加更多章节类型
- [ ] 优化检索算法
- [ ] 添加导出功能(PDF/Word)
- [ ] 实现模板管理系统
- [ ] 添加用户认证
- [ ] 支持多语言

## 📚 参考资料

- [Langchain文档](https://python.langchain.com/)
- [ChromaDB文档](https://docs.trychroma.com/)
- [Elasticsearch文档](https://www.elastic.co/guide/)
- [FastAPI文档](https://fastapi.tiangolo.com/)
- [SSE规范](https://html.spec.whatwg.org/multipage/server-sent-events.html)
