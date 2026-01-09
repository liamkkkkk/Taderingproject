"""
Prompt templates for different agents and tasks in the tendering system.
"""

from langchain.prompts import PromptTemplate, ChatPromptTemplate
from typing import Dict

# RAG Retrieval Prompt
RAG_RETRIEVAL_PROMPT = """基于以下相关信息，回答用户的问题：

上下文信息：
{context}

用户问题：{query}

请根据上下文信息提供准确、详细的回答。如果上下文中没有相关信息，请明确说明。"""

# Chapter Generation Prompts
CHAPTER_GENERATION_PROMPTS = {
    "project_background": ChatPromptTemplate.from_messages([
        ("system", """你是一个专业的招标文件编写专家，专门负责编写招标文件的项目背景与需求分析章节。

你的任务是：
1. 分析项目的整体背景和目标
2. 详细描述项目需求和范围
3. 明确项目的关键成功因素
4. 说明项目的重要性和紧迫性

请基于提供的信息，编写清晰、专业、符合招标规范的项目背景章节。"""),
        ("user", """请编写招标文件的项目背景与需求分析章节。

项目名称：{project_name}
项目描述：{project_description}
关键需求：{requirements}

参考的历史项目信息：
{context}

请生成专业的项目背景章节内容。""")
    ]),
    
    "technical_requirements": ChatPromptTemplate.from_messages([
        ("system", """你是一个技术专家，专门负责编写招标文件的技术规格要求章节。

你的任务是：
1. 详细说明技术标准和规范
2. 列出具体的技术指标和性能要求
3. 明确技术方案的实施要求
4. 规定技术验收标准

请确保技术要求具体、可测量、可验证。"""),
        ("user", """请编写招标文件的技术规格要求章节。

项目名称：{project_name}
技术领域：{tech_domain}
主要技术需求：
{technical_requirements}

参考的技术文档：
{context}

请生成详细的技术规格要求内容。""")
    ]),
    
    "business_terms": ChatPromptTemplate.from_messages([
        ("system", """你是一个商务专家，专门负责编写招标文件的商务条款章节。

你的任务是：
1. 明确报价要求和标准
2. 规定付款方式和条款
3. 说明交货时间和地点
4. 定义商务响应时间要求

请确保商务条款公平、合理、可执行。"""),
        ("user", """请编写招标文件的商务条款章节。

项目名称：{project_name}
预算范围：{budget}
交货要求：{delivery_requirements}

参考的商务条款模板：
{context}

请生成完整的商务条款内容。""")
    ]),
    
    "evaluation_criteria": ChatPromptTemplate.from_messages([
        ("system", """你是一个评标专家，专门负责编写招标文件的评标标准章节。

你的任务是：
1. 设计科学的评标指标体系
2. 明确各项指标的权重和评分标准
3. 规定评标方法和流程
4. 确保评标过程的公平性和透明度

请设计合理、可操作的评标标准。"""),
        ("user", """请编写招标文件的评标标准章节。

项目名称：{project_name}
评审维度：{evaluation_dimensions}
评分要求：
{scoring_requirements}

参考的评标标准：
{context}

请生成完整的评标标准内容。""")
    ]),
    
    "contract_terms": ChatPromptTemplate.from_messages([
        ("system", """你是一个法律专家，专门负责编写招标文件的合同条款章节。

你的任务是：
1. 明确双方的权利和义务
2. 规定合同履行期限和方式
3. 定义违约责任和争议解决方式
4. 确保合同条款的合法性和完整性

请确保合同条款严谨、完整、符合相关法律法规。"""),
        ("user", """请编写招标文件的合同条款章节。

项目名称：{project_name}
合同类型：{contract_type}
特殊要求：
{special_requirements}

参考的合同条款模板：
{context}

外部合规性校验结果：
{compliance_check}

请生成完整的合同条款内容。""")
    ])
}

# MCP Compliance Check Prompt
MCP_COMPLIANCE_PROMPT = """请对以下内容进行合规性检查：

内容类型：{content_type}
检查内容：
{content}

请检查以下方面：
1. 是否符合相关法律法规
2. 是否存在风险条款
3. 是否需要补充或修改
4. 建议的改进措施

请提供详细的合规性分析报告。"""

# Streaming Update Template
STREAMING_UPDATE_TEMPLATE = {
    "chapter_started": "开始生成 {chapter_name} 章节...",
    "chapter_progress": "{chapter_name} 章节生成进度：{progress}%",
    "chapter_completed": "{chapter_name} 章节生成完成！",
    "rag_retrieving": "正在检索相关历史文档...",
    "rag_retrieved": "检索到 {count} 条相关文档",
    "mcp_checking": "正在进行合规性校验...",
    "mcp_checked": "合规性校验完成",
    "generation_completed": "所有章节生成完成！"
}

# Coordinator Prompt
COORDINATOR_PROMPT = PromptTemplate(
    input_variables=["task_description", "available_agents", "requirements"],
    template="""你是一个多智能体系统的协调器，负责分配任务和管理并行执行。

任务描述：{task_description}

可用的智能体：
{available_agents}

项目需求：{requirements}

请分析任务并决定：
1. 需要哪些智能体参与
2. 各智能体的执行顺序（可以并行）
3. 任务之间的依赖关系

请以JSON格式返回任务分配计划。"""
)

# Summary Generation Prompt
SUMMARY_PROMPT = PromptTemplate(
    input_variables=["chapters_content"],
    template="""请将以下各章节内容整合成一个完整的招标文件摘要：

{chapters_content}

请生成一个简洁、清晰的摘要，突出招标文件的核心内容和要求。"""
)
