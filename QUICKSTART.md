# 快速开始指南

## 5分钟快速上手

### 1. 安装依赖

```bash
# 创建虚拟环境
python -m venv venv
source venv/bin/activate  # Linux/Mac
# 或 venv\Scripts\activate  # Windows

# 安装依赖
pip install -r requirements.txt
```

### 2. 配置环境变量

```bash
# 复制示例配置
cp .env.example .env

# 编辑.env文件，填入你的OpenAI API Key
# OPENAI_API_KEY=your_actual_api_key_here
```

### 3. 启动服务

```bash
# 方式1: 直接运行
python -m api.main

# 方式2: 使用uvicorn
uvicorn api.main:app --host 0.0.0.0 --port 8000 --reload
```

服务将在 http://localhost:8000 启动

### 4. 访问前端界面

在浏览器中打开: `frontend/index.html`

### 5. 测试系统

#### 通过Web界面
1. 填写项目信息表单
2. 点击"开始生成"
3. 观察实时生成进度
4. 使用控制面板管理生成过程

#### 通过API测试
```bash
# 生成文档
curl -X POST "http://localhost:8000/api/generate" \
  -H "Content-Type: application/json" \
  -d '{
    "project_name": "测试项目",
    "description": "这是一个测试项目",
    "requirements": "测试需求",
    "streaming": true
  }'

# 检查系统状态
curl "http://localhost:8000/status"

# 搜索文档
curl -X POST "http://localhost:8000/api/search" \
  -H "Content-Type: application/json" \
  -d '{"query": "政府采购", "top_k": 3}'
```

#### 运行Demo
```bash
python examples/demo.py
```

## 系统架构说明

### 核心组件

1. **多智能体系统** (`core/agents.py`)
   - 每个章节由独立的ReactAgent处理
   - 支持并发执行，提升效率
   - 可配置最大并发数和超时时间

2. **RAG混合检索** (`core/rag_handler.py`)
   - ChromaDB: 向量语义检索
   - Elasticsearch: 全文关键词检索
   - 加权融合两种结果，提高召回精度

3. **MCP连接器** (`core/mcp_connector.py`)
   - 实时对接外部知识库
   - 自动进行合规性校验
   - 支持多源验证

4. **流式输出** (`core/streaming_agent.py`)
   - SSE实时推送更新
   - 支持暂停、继续、中断操作
   - 心跳保活机制

### 数据流

```
用户输入 → Coordinator → 多Agent并发生成
                ↓
            RAG检索 (ChromaDB + ES)
                ↓
            MCP合规性检查
                ↓
            流式输出 (SSE)
                ↓
            前端实时展示
```

## 配置调优

### 调整并发数

编辑 `config/config.yaml`:
```yaml
agents:
  max_concurrent: 5  # 增加并发数提升速度
```

### 调整检索权重

```yaml
rag:
  vector_weight: 0.7      # 增加向量检索权重
  fulltext_weight: 0.3   # 减少全文检索权重
```

### 调整LLM参数

```yaml
llm:
  model: "gpt-4-turbo-preview"
  temperature: 0.5  # 降低温度使输出更确定性
  max_tokens: 3000
```

## 常见问题

### Q: 没有OpenAI API Key怎么办?
A: 系统使用Mock模式，可以运行demo但无法生成真实内容。建议申请OpenAI API Key。

### Q: Elasticsearch连接失败?
A: Elasticsearch是可选组件。如果不使用，系统会只使用ChromaDB进行向量检索。

### Q: 如何添加新的章节?
A: 在 `config/prompts.py` 中添加新的提示词模板，然后在 `config/config.yaml` 的 `agents.chapters` 中配置。

### Q: 如何导出生成的文档?
A: 当前版本在浏览器中查看生成结果。未来版本将支持PDF/Word导出。

## 下一步

- 阅读完整文档: `README.md`
- 查看API文档: http://localhost:8000/docs
- 运行完整demo: `python examples/demo.py`
- 自定义配置: 编辑 `config/config.yaml`

## 技术支持

如有问题，请：
1. 查看日志文件: `logs/app.log`
2. 检查系统状态: http://localhost:8000/status
3. 查看API文档: http://localhost:8000/docs
