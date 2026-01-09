"""
Demo script for the Tendering Multi-Agent System.
Demonstrates how to use the system programmatically.
"""

import asyncio
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

from core.coordinator import TenderingCoordinator


async def demo_basic_generation():
    """Demo: Basic document generation without streaming."""
    print("=" * 60)
    print("Demo 1: 基础文档生成")
    print("=" * 60)
    
    # Initialize coordinator
    coordinator = TenderingCoordinator()
    
    # Project information
    project_info = {
        "project_name": "市政府智慧城市建设项目",
        "description": "建设智慧城市综合管理平台，包括城市大脑、智慧交通、智慧政务等模块",
        "requirements": """
        1. 建设统一的数据中台
        2. 实现多部门数据共享
        3. 支持AI智能分析和决策
        4. 确保系统安全性和可靠性
        """,
        "tech_domain": "软件开发与系统集成",
        "tech_requirements": """
        - 采用微服务架构
        - 支持高并发访问
        - 数据存储容量不小于100TB
        - 支持7x24小时运行
        """,
        "budget": "5000万元",
        "delivery": "18个月内完成交付",
        "evaluation_dimensions": "技术方案、实施能力、价格、售后服务",
        "scoring": "技术40%、实施30%、价格20%、服务10%",
        "contract_type": "固定价格合同",
        "special_requirements": "需要提供3年免费维护服务",
        "streaming": False  # Disable streaming for this demo
    }
    
    print("\n正在生成招标文件...")
    print(f"项目名称: {project_info['project_name']}")
    print(f"技术领域: {project_info['tech_domain']}")
    print(f"预算: {project_info['budget']}")
    
    # Generate document
    result = await coordinator.generate_tendering_document(project_info)
    
    if result["success"]:
        print("\n✅ 生成成功！")
        print("\n各章节结果:")
        for chapter_name, chapter_result in result["results"].items():
            if chapter_result.get("success"):
                print(f"\n【{chapter_name}】")
                print(f"  - 执行时间: {chapter_result['execution_time']:.2f}秒")
                print(f"  - 内容长度: {len(chapter_result['content'])} 字符")
                if "compliance" in chapter_result:
                    compliance = chapter_result["compliance"]
                    print(f"  - 合规性: {'通过' if compliance['compliant'] else '未通过'}")
                    if compliance.get("issues"):
                        print(f"  - 问题: {len(compliance['issues'])} 个")
            else:
                print(f"\n【{chapter_name}】❌ 失败")
                print(f"  - 错误: {chapter_result.get('error')}")
    else:
        print("\n❌ 生成失败")


async def demo_streaming_generation():
    """Demo: Document generation with streaming."""
    print("\n" + "=" * 60)
    print("Demo 2: 流式文档生成")
    print("=" * 60)
    
    coordinator = TenderingCoordinator()
    
    project_info = {
        "project_name": "学校信息化升级项目",
        "description": "升级学校信息化基础设施，建设智慧校园系统",
        "requirements": """
        1. 升级校园网络
        2. 建设智慧教室
        3. 实现家校互通
        4. 支持在线教学
        """,
        "tech_domain": "教育信息化",
        "tech_requirements": "支持5000并发用户",
        "budget": "800万元",
        "delivery": "12个月内完成",
        "streaming": True  # Enable streaming
    }
    
    print("\n正在生成招标文件（流式）...")
    print(f"项目名称: {project_info['project_name']}")
    
    # Generate with streaming
    result = await coordinator.generate_tendering_document(project_info, session_id="demo_session_001")
    
    print(f"\n会话ID: {result['session_id']}")
    print("请通过SSE接口接收实时更新")
    print(f"SSE端点: http://localhost:8000/api/stream/{result['session_id']}")


async def demo_hybrid_search():
    """Demo: Hybrid RAG search."""
    print("\n" + "=" * 60)
    print("Demo 3: 混合检索")
    print("=" * 60)
    
    coordinator = TenderingCoordinator()
    
    # Make sure sample data is loaded
    await coordinator.seed_sample_data()
    
    # Search queries
    queries = [
        "政府采购项目的技术规格要求",
        "软件开发项目的合同条款",
        "基础设施建设的评标标准"
    ]
    
    for query in queries:
        print(f"\n查询: {query}")
        results = await coordinator.search_documents(query, top_k=3)
        
        print(f"找到 {len(results)} 条相关文档:")
        for i, result in enumerate(results, 1):
            print(f"\n  {i}. 【{result.get('metadata', {}).get('title', '无标题')}】")
            print(f"     - 来源: {result['source']}")
            print(f"     - 相似度: {result['score']:.3f}")
            print(f"     - 内容: {result['content'][:100]}...")


async def demo_compliance_check():
    """Demo: MCP compliance checking."""
    print("\n" + "=" * 60)
    print("Demo 4: 合规性检查")
    print("=" * 60)
    
    coordinator = TenderingCoordinator()
    
    # Sample content to check
    contents = [
        {
            "content": "付款方式：合同签订后支付30%，验收合格后支付60%，质保期满后支付10%。",
            "type": "business_terms"
        },
        {
            "content": "违约责任：如一方违约，应赔偿对方因此造成的所有损失。",
            "type": "contract_terms"
        }
    ]
    
    for item in contents:
        print(f"\n检查内容 ({item['type']}):")
        print(f"{item['content']}")
        
        result = await coordinator.check_compliance(item['content'], item['type'])
        
        print(f"\n合规性检查结果:")
        print(f"  - 状态: {'✅ 通过' if result['compliant'] else '❌ 未通过'}")
        print(f"  - 摘要: {result['summary']}")
        
        if result.get('issues'):
            print(f"  - 问题 ({len(result['issues'])}):")
            for issue in result['issues']:
                print(f"    • {issue}")
        
        if result.get('warnings'):
            print(f"  - 警告 ({len(result['warnings'])}):")
            for warning in result['warnings']:
                print(f"    • {warning}")
        
        if result.get('suggestions'):
            print(f"  - 建议 ({len(result['suggestions'])}):")
            for suggestion in result['suggestions']:
                print(f"    • {suggestion}")


async def demo_system_status():
    """Demo: System status check."""
    print("\n" + "=" * 60)
    print("Demo 5: 系统状态")
    print("=" * 60)
    
    coordinator = TenderingCoordinator()
    status = coordinator.get_system_status()
    
    print(f"\n系统状态: {status['status']}")
    print("\n组件详情:")
    
    # LLM
    llm = status['components']['llm']
    print(f"\n【LLM】")
    print(f"  - 模型: {llm['model']}")
    print(f"  - 温度: {llm['temperature']}")
    
    # RAG
    rag = status['components']['rag']
    print(f"\n【RAG系统】")
    print(f"  - 向量权重: {rag['vector_weight']}")
    print(f"  - 全文检索权重: {rag['fulltext_weight']}")
    print(f"  - ChromaDB文档数: {rag['chromadb'].get('document_count', 0)}")
    print(f"  - Elasticsearch文档数: {rag['elasticsearch'].get('document_count', 0)}")
    
    # MCP
    mcp = status['components']['mcp']
    print(f"\n【MCP连接器】")
    print(f"  - 启用: {mcp['enabled']}")
    print(f"  - 服务器数: {len(mcp['servers'])}")
    
    # Streaming
    streaming = status['components']['streaming']
    print(f"\n【流式输出】")
    print(f"  - 启用: {streaming['enabled']}")
    print(f"  - 活动会话数: {streaming['active_sessions']}")


async def main():
    """Run all demos."""
    print("\n" + "🎯 招标文件生成系统 - Demo演示".center(60, "="))
    print("基于Langchain的多智能体并行生成框架")
    print("RAG混合检索 | MCP实时校验 | SSE流式输出")
    
    try:
        # Run demos
        await demo_system_status()
        await demo_hybrid_search()
        await demo_compliance_check()
        await demo_basic_generation()
        await demo_streaming_generation()
        
        print("\n" + "=" * 60)
        print("✅ 所有演示完成！")
        print("=" * 60)
        print("\n提示:")
        print("1. 启动API服务: python -m api.main")
        print("2. 打开前端界面: 在浏览器中打开 frontend/index.html")
        print("3. 配置OPENAI_API_KEY环境变量以使用真实LLM")
        
    except Exception as e:
        print(f"\n❌ 演示过程中出错: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    asyncio.run(main())
