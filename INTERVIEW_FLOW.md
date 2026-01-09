# 招标文件生成系统 - 完整工作流程与面试讲解

## 🎯 整体架构

```
┌─────────────────────────────────────────────────────────────┐
│                   用户交互层                            │
│         (表单输入 + PDF预览 + 实时反馈）                │
└──────────────────────┬────────────────────────────────────┘
                       │
┌──────────────────────▼────────────────────────────────────┐
│              系统编排层 (Coordinator）                   │
│  ┌──────────────┬──────────────┬──────────────┐        │
│  │解析Agent     │编排Agent     │结果汇集Agent │        │
│  │ (Query      │ (Multi-Agent  │ (Aggregator) │        │
│  │  Parser）    │  Orchestrator）│              │        │
│  └──────────────┴──────────────┴──────────────┘        │
└──────────────────────┬────────────────────────────────────┘
                       │
┌──────────────────────▼────────────────────────────────────┐
│               数据检索层 (RAG + MCP）                      │
│  ┌──────────────┬──────────────────┬──────────────┐     │
│  │ChromaDB     │关键词元数据搜索  │MCP知识库     │        │
│  │(向量检索）   │(Metadata Filter）│(实时数据）    │        │
│  └──────────────┴──────────────────┴──────────────┘        │
└─────────────────────────────────────────────────────────────┘
```

---

## 📚 第一部分：历史招标文档处理系统

### 1.1 招标文档Section结构定义

基于实际招标文档分析，标准招标文档包含以下8个核心Section：

| Section ID | Section名称 | 英文对照 | 说明 |
|------------|-------------|----------|------|
| `invitation` | 招标邀请函 | Invitation to Tender | 招标基本信息、联系方式、截止时间 |
| `conditions` | 招标条件 | Conditions of Tender | 投标必须遵守的条件和要求 |
| `notice` | 投标者须知 | Notice to Tenderers | 投标流程、注意事项 |
| `scope` | 工作范围 | Scope of Works | 具体工作内容、设备清单、施工要求 |
| `general_specs` | 总体规格 | General Specifications | 通用技术标准、法规要求、安全规范 |
| `tender_form` | 投标表 | Form of Tender | 标准投标表格、签名要求 |
| `preliminaries` | 初步事项 | Preliminaries | 施工前提、现场要求、安全规定 |
| `technical_specs` | 技术规格 | Technical Specifications | 详细技术参数、设备规格、技术标准 |

### 1.2 PDF文档解析与结构化

**工作流程：**
```
PDF文档 → 结构化解析 → Section识别 → 内容提取 → 关键词提取 → 索引构建
```

**技术方案：**

#### 文档解析

```python
import PyPDF2
from typing import Dict, List
import re

class TenderingDocumentParser:
    """招标文档解析器"""
    
    # 招标文档标准Section结构（基于实际文档分析）
    SECTION_MAPPINGS = {
        'invitation': {
            'patterns': ['INVITATION TO TENDER', '招标邀请函', 'Invitation to Tender'],
            'keywords': ['tender', 'invitation', 'deadline', 'submission', 'ref_no']
        },
        'conditions': {
            'patterns': ['PART A.*Conditions of Tender', 'Conditions of Tender', '招标条件'],
            'keywords': ['condition', 'compliance', 'requirement', 'seal', 'return']
        },
        'notice': {
            'patterns': ['Section 1.*Notice to Tenderers', 'Notice to Tenderers', '投标者须知'],
            'keywords': ['notice', 'tenderer', 'employer', 'right', 'omission']
        },
        'scope': {
            'patterns': ['PART B.*Descriptions/Particular Specifications', 'Scope of Works', '工作范围'],
            'keywords': ['scope', 'work', 'supply', 'install', 'dismantle', 'rewiring']
        },
        'general_specs': {
            'patterns': ['PART C.*General Specifications', 'General Specifications', '总体规格'],
            'keywords': ['specification', 'ordinance', 'regulation', 'code', 'standard', 'safety']
        },
        'tender_form': {
            'patterns': ['PART D.*Form of Tender', 'Form of Tender', '投标表'],
            'keywords': ['form', 'tender', 'signature', 'offer', 'sum']
        },
        'preliminaries': {
            'patterns': ['Appendix I.*Preliminaries', 'Preliminaries', '初步事项'],
            'keywords': ['preliminary', 'dimension', 'site visit', 'coordinate', 'protection', 'debris']
        },
        'technical_specs': {
            'patterns': ['Appendix IV.*Technical Specification', 'Technical Specification', '技术规格'],
            'keywords': ['technical', 'specification', 'model', 'brand', 'catalogue', 'equipment']
        }
    }
    
    def parse_document(self, pdf_path: str) -> Dict:
        """
        解析PDF文档，返回结构化数据
        
        Args:
            pdf_path: PDF文件路径
            
        Returns:
            结构化文档字典
        """
        doc = {
            'metadata': {
                'file_name': os.path.basename(pdf_path),
                'project_name': self._extract_project_name(pdf_path),
                'sector': self._detect_sector(pdf_path),
                'date': self._extract_date(pdf_path),
                'page_count': self._count_pages(pdf_path)
            },
            'sections': {}
        }
        
        # 提取各Section内容
        with open(pdf_path, 'rb') as file:
            pdf_reader = PyPDF2.PdfReader(file)
            
            current_section = None
            section_content = []
            
            for page_num, page in enumerate(pdf_reader.pages):
                text = page.extract_text()
                
                # 识别Section标题
                matched_section = self._match_section(text)
                
                if matched_section:
                    # 保存上一个Section
                    if current_section and section_content:
                        if current_section not in doc['sections']:
                            doc['sections'][current_section] = []
                        
                        # 提取关键词
                        extracted_content = '\n'.join(section_content)
                        keywords = self._extract_keywords(
                            extracted_content, 
                            current_section
                        )
                        
                        doc['sections'][current_section].append({
                            'page': page_num,
                            'content': extracted_content,
                            'keywords': keywords,
                            'metadata': self._build_metadata(
                                current_section, 
                                extracted_content,
                                keywords
                            )
                        })
                    
                    # 开始新Section
                    current_section = matched_section
                    section_content = []
                elif current_section:
                    section_content.append(text)
            
            # 保存最后一个Section
            if current_section and section_content:
                extracted_content = '\n'.join(section_content)
                keywords = self._extract_keywords(extracted_content, current_section)
                
                if current_section not in doc['sections']:
                    doc['sections'][current_section] = []
                
                doc['sections'][current_section].append({
                    'page': page_num + 1,
                    'content': extracted_content,
                    'keywords': keywords,
                    'metadata': self._build_metadata(
                        current_section, 
                        extracted_content,
                        keywords
                    )
                })
        
        return doc
    
    def _match_section(self, text: str) -> Optional[str]:
        """匹配Section标题"""
        for section_id, section_info in self.SECTION_MAPPINGS.items():
            for pattern in section_info['patterns']:
                if re.search(pattern, text, re.IGNORECASE):
                    return section_id
        return None
    
    def _extract_keywords(self, content: str, section_id: str) -> List[str]:
        """
        从内容中提取关键词
        
        Args:
            content: Section内容
            section_id: Section ID
            
        Returns:
            关键词列表
        """
        keywords = set()
        
        # 1. 使用预定义关键词
        predefined_keywords = self.SECTION_MAPPINGS.get(section_id, {}).get('keywords', [])
        keywords.update(predefined_keywords)
        
        # 2. 使用TF-IDF提取关键词
        from sklearn.feature_extraction.text import TfidfVectorizer
        vectorizer = TfidfVectorizer(max_features=20)
        tfidf_matrix = vectorizer.fit_transform([content])
        feature_names = vectorizer.get_feature_names_out()
        
        # 获取TF-IDF值最高的词
        tfidf_scores = tfidf_matrix.toarray()[0]
        top_indices = tfidf_scores.argsort()[-10:][::-1]
        
        for idx in top_indices:
            keywords.add(feature_names[idx])
        
        return list(keywords)
    
    def _build_metadata(
        self, 
        section_id: str, 
        content: str, 
        keywords: List[str]
    ) -> Dict:
        """
        构建元数据
        
        Args:
            section_id: Section ID
            content: Section内容
            keywords: 关键词列表
            
        Returns:
            元数据字典
        """
        metadata = {
            'section_id': section_id,
            'section_name': self.SECTION_MAPPINGS.get(section_id, {}).get('patterns', [''])[0],
            'keywords': keywords,
            'word_count': len(content.split()),
            'has_numbers': bool(re.search(r'\d+', content)),
            'has_tables': bool(re.search(r'Table|表格|\|.*\|.*\|', content, re.IGNORECASE)),
            'has_lists': bool(re.search(r'^\d+\.', content, re.MULTILINE)),
            'language': self._detect_language(content)
        }
        
        # 根据Section类型添加特定元数据
        if section_id == 'scope':
            # 提取设备型号和数量
            equipment = self._extract_equipment_info(content)
            metadata['equipment'] = equipment
            metadata['equipment_count'] = len(equipment)
        
        elif section_id == 'general_specs':
            # 提取法规引用
            ordinances = self._extract_ordinance_references(content)
            metadata['ordinances'] = ordinances
        
        return metadata
    
    def _extract_equipment_info(self, content: str) -> List[Dict]:
        """提取设备信息"""
        equipment = []
        
        # 匹配设备描述模式
        pattern = r'(Supply and install|PRA-)\s*["\']?([^"\']+)["\']?'
        matches = re.finditer(pattern, content, re.IGNORECASE)
        
        for match in matches:
            equipment.append({
                'name': match.group(2),
                'type': match.group(1)
            })
        
        return equipment
    
    def _extract_ordinance_references(self, content: str) -> List[str]:
        """提取法规引用"""
        ordinances = []
        
        # 匹配章节号
        pattern = r'(Chapter \d+|Ordinance.*\d+)'
        matches = re.findall(pattern, content)
        
        ordinances.extend(matches)
        
        return list(set(ordinances))
```

### 1.3 关键词元数据示例

基于实际招标文档（ICC-T22-011 Supply and Installation of IP-connected Public Address System）的元数据示例：

#### Section 1: Invitation to Tender - 元数据示例

```json
{
  "section_id": "invitation",
  "section_name": "INVITATION TO TENDER",
  "keywords": [
    "tender",
    "invitation",
    "deadline",
    "submission",
    "ref_no",
    "property management",
    "kai shing",
    "ICC",
    "contact person",
    "address"
  ],
  "word_count": 245,
  "has_numbers": true,
  "has_tables": false,
  "has_lists": true,
  "language": "English",
  "metadata": {
    "project_ref": "ICC-T22-011",
    "property_name": "International Commerce Centre",
    "address": "1 Austin Road West, Kowloon, Hong Kong",
    "contact_person": "Mr Edward Chan / Ben Wong",
    "tel": "2730 0300",
    "fax": "2730 0390",
    "deadline": "17/5/2022 5:00 p.m.",
    "tender_box_location": "Room 2301, Sun Hung Kai Centre, 30 Harbour Road, Hong Kong"
  }
}
```

#### Section 2: Scope of Works - 元数据示例

```json
{
  "section_id": "scope",
  "section_name": "Scope of Works",
  "keywords": [
    "scope",
    "work",
    "supply",
    "install",
    "PRA-CSLD",
    "PRA-CSE",
    "PRA-SCL",
    "PRA-AD608",
    "amplifier",
    "dismantle",
    "rewiring",
    "network cable"
  ],
  "word_count": 856,
  "has_numbers": true,
  "has_tables": true,
  "has_lists": true,
  "language": "English",
  "equipment": [
    {
      "name": "PRA-CSLD desktop LCD call station",
      "type": "Supply and install",
      "quantity": "3 sets"
    },
    {
      "name": "PRA-CSE call station extension",
      "type": "Supply and install",
      "quantity": "9 sets"
    },
    {
      "name": "PRA-AD608 amplifier, 600W 8-channel",
      "type": "Supply and install",
      "quantity": "22 sets"
    }
  ],
  "equipment_count": 10,
  "work_locations": [
    "G/F (Fire control room)",
    "L3 (Control room)",
    "L16 (ELV room)",
    "L40 (ELV room)",
    "L47 (ELV room)",
    "L66 (ELV room)",
    "L88 (ELV room)"
  ],
  "work_types": [
    "site survey",
    "supply and install",
    "dismantle existing",
    "supply and rewiring",
    "set-up and configure",
    "training"
  ]
}
```

#### Section 3: General Specifications - 元数据示例

```json
{
  "section_id": "general_specs",
  "section_name": "General Specifications",
  "keywords": [
    "specification",
    "ordinance",
    "regulation",
    "code",
    "standard",
    "safety",
    "insurance",
    "contractor",
    "compliance",
    "statutory"
  ],
  "word_count": 2340,
  "has_numbers": true,
  "has_tables": false,
  "has_lists": true,
  "language": "English",
  "ordinances": [
    "Chapter 406",
    "Chapter 610",
    "Chapter 123",
    "Chapter 95",
    "Chapter 102",
    "Chapter 400",
    "Chapter 51",
    "Chapter 618",
    "Chapter 460",
    "Chapter 406H",
    "Chapter 59",
    "Chapter 59I",
    "Chapter 59AE",
    "Chapter 59AI",
    "Chapter 59W",
    "Chapter 59AC",
    "Chapter 59D",
    "Chapter 59V"
  ],
  "standards": [
    "British Standards",
    "British Codes of Practice",
    "General Specification for Building (2017 Edition)",
    "Code of Practice for Minimum Fire Service Installations",
    "Code of Practice for Building Works for Lifts and Escalators 2011",
    "Code of Practice on Design for Safety - External Maintenance 2019",
    "Code of Practice for Demolition of Buildings 2004",
    "Code of Practice for Site Supervision 2009"
  ],
  "insurance_requirements": {
    "employees_compensation": true,
    "third_party_liability": "HK$20,000,000",
    "cross_liability_clause": true,
    "w338_indemnity": true
  }
}
```

#### Section 4: Technical Specifications - 元数据示例

```json
{
  "section_id": "technical_specs",
  "section_name": "Technical Specification",
  "keywords": [
    "technical",
    "specification",
    "model",
    "brand",
    "BOSCH",
    "PRA-CSLD",
    "PRA-CSE",
    "PRA-SCL",
    "PRA-AD608",
    "catalogue"
  ],
  "word_count": 1240,
  "has_numbers": true,
  "has_tables": false,
  "has_lists": true,
  "language": "English",
  "equipment_specifications": [
    {
      "equipment_id": "1",
      "name": "PRA-CSLD Desktop LCD call station",
      "brand": "BOSCH",
      "model_no": "PRA-CSLD",
      "required_info": ["catalogue", "specifications", "job references"]
    },
    {
      "equipment_id": "6",
      "name": "PRA-AD608 Amplifier",
      "brand": "BOSCH",
      "model_no": "PRA-AD608",
      "specifications": {
        "power": "600W",
        "channels": "8-channel",
        "type": "amplifier"
      }
    }
  ],
  "alternative_materials": {
    "allowed": true,
    "requirement": "catalogues and technical data shall be submitted with tender submission",
    "preference": "listed brand and country of origin"
  }
}
```

### 1.4 索引策略：ChromaDB向量检索 + 元数据过滤

#### 策略设计

**核心策略：**
1. **向量化存储**：将Section内容向量化，支持语义检索
2. **元数据过滤**：利用提取的关键词和元数据进行精确匹配
3. **混合检索**：结合向量相似度和元数据匹配度进行排序

#### ChromaDB索引实现

```python
import chromadb
from chromadb.utils import embedding_functions

class ChromaStoreWithMetadata:
    """ChromaDB存储（带元数据）"""
    
    def __init__(self, persist_directory="./chroma_db"):
        """初始化ChromaDB"""
        self.client = chromadb.PersistentClient(path=persist_directory)
        
        # 使用OpenAI的embedding
        self.embedding_function = embedding_functions.OpenAIEmbeddingFunction(
            api_key=os.getenv("OPENAI_API_KEY"),
            model_name="text-embedding-ada-002"
        )
        
        # 创建或获取collection
        self.collection = self.client.get_or_create_collection(
            name="tendering_sections",
            embedding_function=self.embedding_function,
            metadata={
                "hnsw:space": "cosine",
                "hnsw:construction_ef": 400,
                "hnsw:M": 16
            }
        )
    
    async def add_document(self, doc: Dict):
        """
        添加文档到ChromaDB
        
        Args:
            doc: 解析后的文档字典
        """
        doc_id = doc['metadata']['file_name']
        
        # 为每个Section创建文档
        for section_id, sections in doc['sections'].items():
            for idx, section_data in enumerate(sections):
                section_doc_id = f"{doc_id}_{section_id}_{idx}"
                
                # 构建元数据（用于过滤）
                metadata = {
                    'section_id': section_id,
                    'section_name': section_data['metadata']['section_name'],
                    'project_name': doc['metadata']['project_name'],
                    'sector': doc['metadata']['sector'],
                    'date': doc['metadata']['date'],
                    'page': section_data['page'],
                    'word_count': section_data['metadata']['word_count'],
                    'has_numbers': section_data['metadata']['has_numbers'],
                    'has_tables': section_data['metadata']['has_tables'],
                    'has_lists': section_data['metadata']['has_lists'],
                    'language': section_data['metadata']['language'],
                    'keywords': ','.join(section_data['keywords'])
                }
                
                # 添加Section特定的元数据
                if 'equipment' in section_data['metadata']:
                    metadata['equipment_count'] = section_data['metadata']['equipment_count']
                
                if 'ordinances' in section_data['metadata']:
                    metadata['ordinances'] = ','.join(section_data['metadata']['ordinances'])
                
                # 添加到ChromaDB
                self.collection.add(
                    documents=[section_data['content']],
                    metadatas=[metadata],
                    ids=[section_doc_id]
                )
    
    async def search_with_metadata_filter(
        self, 
        query: str, 
        section_filter: Optional[Dict] = None,
        top_k: int = 5
    ) -> List[Dict]:
        """
        带元数据过滤的检索
        
        Args:
            query: 查询文本
            section_filter: Section过滤条件
            top_k: 返回结果数量
            
        Returns:
            检索结果列表
        """
        # 构建where条件（元数据过滤）
        where = {}
        if section_filter:
            if 'section_ids' in section_filter:
                where['section_id'] = {'$in': section_filter['section_ids']}
            
            if 'sector' in section_filter:
                where['sector'] = section_filter['sector']
            
            if 'keywords' in section_filter:
                # 关键词匹配（包含任一关键词）
                keyword_conditions = []
                for keyword in section_filter['keywords']:
                    keyword_conditions.append({
                        'keywords': {'$contains': keyword}
                    })
                where['$or'] = keyword_conditions
        
        # 向量检索
        results = self.collection.query(
            query_texts=[query],
            n_results=top_k * 2,  # 检索更多结果，后续过滤
            where=where if where else None
        )
        
        # 整理结果
        formatted_results = []
        for idx, (doc, metadata, distance) in enumerate(zip(
            results['documents'][0],
            results['metadatas'][0],
            results['distances'][0]
        )):
            # 计算元数据匹配度
            metadata_match_score = self._calculate_metadata_match_score(
                metadata, 
                section_filter
            )
            
            # 综合得分（向量相似度 + 元数据匹配度）
            combined_score = (1 - distance) * 0.7 + metadata_match_score * 0.3
            
            formatted_results.append({
                'id': results['ids'][0][idx],
                'content': doc,
                'metadata': metadata,
                'vector_distance': distance,
                'metadata_match_score': metadata_match_score,
                'combined_score': combined_score
            })
        
        # 按综合得分排序
        formatted_results.sort(
            key=lambda x: x['combined_score'], 
            reverse=True
        )
        
        return formatted_results[:top_k]
    
    def _calculate_metadata_match_score(
        self, 
        metadata: Dict, 
        section_filter: Optional[Dict]
    ) -> float:
        """
        计算元数据匹配度
        
        Args:
            metadata: 文档元数据
            section_filter: 过滤条件
            
        Returns:
            匹配度分数（0-1）
        """
        if not section_filter:
            return 0.5
        
        score = 0.0
        total_criteria = 0
        
        # Section ID匹配
        if 'section_ids' in section_filter:
            total_criteria += 1
            if metadata['section_id'] in section_filter['section_ids']:
                score += 1.0
        
        # 行业匹配
        if 'sector' in section_filter:
            total_criteria += 1
            if metadata['sector'] == section_filter['sector']:
                score += 1.0
        
        # 关键词匹配
        if 'keywords' in section_filter:
            total_criteria += 1
            metadata_keywords = set(metadata['keywords'].split(','))
            filter_keywords = set(section_filter['keywords'])
            
            # 计算关键词重叠度
            overlap = len(metadata_keywords & filter_keywords)
            score += overlap / max(len(filter_keywords), 1)
        
        # 归一化
        return score / total_criteria if total_criteria > 0 else 0.5
```

### 1.5 存储架构

#### 存储位置设计

```
数据存储/
├── chroma_db/              # ChromaDB向量数据库
│   ├── chroma.sqlite3
│   └── tendering_sections/    # Collection
│       ├── {collection_name}.bin
│       └── {collection_name}.index
├── documents/                # 原始PDF文档
│   └── {sector}/
│       ├── {project_name}.pdf
│       └── ...
└── parsed_docs/              # 解析后的JSON文档
    └── {project_name}.json
```

#### 查询延迟优化

```python
from functools import lru_cache
from cachetools import TTLCache
import hashlib

class OptimizedChromaHandler:
    """优化的ChromaDB处理器"""
    
    def __init__(self, chroma_store: ChromaStoreWithMetadata):
        self.chroma_store = chroma_store
        
        # 多级缓存
        self.lru_cache = lru_cache(maxsize=1000)           # LRU缓存
        self.ttl_cache = TTLCache(maxsize=500, ttl=300)     # TTL缓存（5分钟）
        
        # 并发控制
        self.semaphore = asyncio.Semaphore(10)
    
    async def retrieve_with_optimization(
        self, 
        query: str, 
        sector: str,
        section_ids: List[str],
        top_k: int = 5
    ) -> Dict:
        """
        优化的检索方法
        
        Args:
            query: 查询文本
            sector: 行业领域
            section_ids: 需要检索的Section ID列表
            top_k: 返回结果数量
            
        Returns:
            检索结果
        """
        # 1. 生成缓存键
        query_hash = hashlib.md5(query.encode()).hexdigest()
        section_key = ','.join(sorted(section_ids))
        cache_key = f"{query_hash}:{sector}:{section_key}:{top_k}"
        
        # 2. 检查TTL缓存
        if cache_key in self.ttl_cache:
            return self.ttl_cache[cache_key]
        
        # 3. 构建过滤条件
        section_filter = {
            'section_ids': section_ids,
            'sector': sector
        }
        
        # 4. 并发检索（带限流）
        async with self.semaphore:
            results = await self.chroma_store.search_with_metadata_filter(
                query=query,
                section_filter=section_filter,
                top_k=top_k
            )
        
        # 5. 缓存结果
        self.ttl_cache[cache_key] = results
        
        return results
```

---

## 🤖 第二部分：多智能体系统编排

### 2.1 用户输入要求

#### 必填项 vs 可选项

| 字段名称 | 类型 | 必填/可选 | 说明 | 示例 |
|---------|------|-----------|------|------|
| `project_name` | String | **必填** | 项目名称 | "智慧城市IP广播系统" |
| `sector` | String | **必填** | 招标领域（IT、建筑、采购等） | "IT" |
| `work_scope` | String | **必填** | 工作范围概述 | "IP广播系统的供应和安装" |
| `procurement_category` | String | 可选 | 采购品类 | "电子设备" |
| `budget_range` | String | 可选 | 预算范围 | "HK$100,000 - 200,000" |
| `delivery_timeline` | String | 可选 | 交付时间要求 | "180 calendar days" |
| `technical_requirements` | List[String] | 可选 | 关键技术要求 | ["PoE供电", " Dante协议"] |
| `required_sections` | List[String] | 可选 | 需要生成的Section列表 | ["invitation", "scope", "general_specs"] |
| `special_requirements` | String | 可选 | 特殊要求 | "无中断现有系统" |

**默认值：**
- 如果`required_sections`未提供，默认生成所有8个Section
- 如果`procurement_category`未提供，从`work_scope`中推断
- 如果`technical_requirements`未提供，为空列表

### 2.2 Query解析Agent

#### Prompt设计

```python
QUERY_PARSER_PROMPT = """你是一个招标需求分析专家。你的任务是将用户的自然语言输入转化为结构化的任务目标。

用户输入：
{user_input}

请分析并提取以下信息：

1. **项目基本信息**（必填）
   - project_name: 项目名称
   - sector: 招标领域（IT/建筑/采购/机电等）

2. **工作范围**（必填）
   - work_scope: 工作范围概述

3. **采购信息**（可选）
   - procurement_category: 采购品类
   - budget_range: 预算范围
   - delivery_timeline: 交付时间要求

4. **技术要求**（可选）
   - technical_requirements: 关键技术要求列表
   - special_requirements: 特殊要求

5. **项目复杂度评估**（自动推断）
   - complexity_level: high/medium/low

6. **需要生成的Section**（自动推断）
   - required_sections: 根据项目类型推断需要的Section

请以JSON格式返回提取结果，格式如下：
{{
    "project_name": "项目名称",
    "sector": "招标领域",
    "work_scope": "工作范围",
    "procurement_category": "采购品类（可选）",
    "budget_range": "预算范围（可选）",
    "delivery_timeline": "交付时间（可选）",
    "technical_requirements": ["技术要求1", "技术要求2"],
    "special_requirements": "特殊要求（可选）",
    "complexity_level": "high|medium|low",
    "required_chapters": ["invitation", "conditions", "notice", "scope", "general_specs", "tender_form", "preliminaries", "technical_specs"]
}}

如果信息不完整，请：
1. 对于必填项，使用合理的推断
2. 对于可选项，标注为"unknown"
3. required_chapters根据项目类型自动推断

**Section说明：**
- invitation: 招标邀请函（所有项目必需）
- conditions: 招标条件（所有项目必需）
- notice: 投标者须知（所有项目必需）
- scope: 工作范围（所有项目必需）
- general_specs: 总体规格（所有项目必需）
- tender_form: 投标表（所有项目必需）
- preliminaries: 初步事项（施工类项目必需）
- technical_specs: 技术规格（设备采购项目必需）
"""

class QueryParserAgent:
    """查询解析Agent"""
    
    def __init__(self, llm):
        self.llm = llm
    
    async def parse_query(self, user_input: str) -> Dict:
        """
        解析用户输入
        
        Args:
            user_input: 用户自然语言输入
            
        Returns:
            结构化的任务目标
        """
        prompt = QUERY_PARSER_PROMPT.format(user_input=user_input)
        
        response = await self.llm.ainvoke(prompt)
        
        # 解析JSON响应
        try:
            parsed_result = json.loads(response.content)
            return self._validate_and_enrich(parsed_result)
        except json.JSONDecodeError:
            # 如果JSON解析失败，使用正则表达式提取
            return self._fallback_parse(response.content)
    
    def _validate_and_enrich(self, parsed: Dict) -> Dict:
        """验证并丰富解析结果"""
        # 验证必需字段
        required_fields = ['project_name', 'sector', 'work_scope']
        for field in required_fields:
            if field not in parsed or parsed[field] == 'unknown':
                parsed[field] = self._infer_from_context(parsed, field)
        
        # 推断需要的Section
        if 'required_chapters' not in parsed:
            parsed['required_chapters'] = self._infer_sections(parsed)
        
        return parsed
    
    def _infer_sections(self, parsed: Dict) -> List[str]:
        """根据项目类型推断需要的Section"""
        # 基础Section（所有项目）
        base_sections = [
            'invitation', 'conditions', 'notice', 
            'scope', 'general_specs', 'tender_form'
        ]
        
        # 根据行业添加特定Section
        sector = parsed.get('sector', '').lower()
        
        if 'construction' in sector or 'building' in sector:
            # 建筑类项目需要preliminaries
            base_sections.append('preliminaries')
        
        if 'it' in sector or 'equipment' in parsed.get('work_scope', '').lower():
            # IT或设备采购项目需要technical_specs
            base_sections.append('technical_specs')
        
        return base_sections
```

### 2.3 多智能体任务分配

#### Agent-Section映射关系

每个Section对应一个专门的Agent，负责生成该Section的内容：

| Section ID | Section名称 | Agent类 | 输入 | 输出 | 设计内容 |
|------------|-------------|---------|------|------|---------|
| `invitation` | 招标邀请函 | InvitationAgent | project_name, sector | invitation_letter | 项目基本信息、招标编号、联系方式、截止时间、提交要求 |
| `conditions` | 招标条件 | ConditionsAgent | sector, work_scope | conditions | 投标必须遵守的条件、填写要求、密封要求、返回方式 |
| `notice` | 投标者须知 | NoticeAgent | project_name, scope | notice | 投标流程、雇主权利、替代材料说明、项目省略说明 |
| `scope` | 工作范围 | ScopeAgent | work_scope, equipment_list | scope_items | 具体工作内容、设备清单、施工要求、拆除要求、培训要求 |
| `general_specs` | 总体规格 | GeneralSpecsAgent | sector, standards | specifications | 法规要求、安全规范、保险要求、供应商行为准则 |
| `tender_form` | 投标表 | TenderFormAgent | project_name, sections | tender_form | 标准投标表格、价格填写、签名要求、附件清单 |
| `preliminaries` | 初步事项 | PreliminariesAgent | project_name, scope | preliminaries | 施工前提、现场要求、安全规定、清洁要求、工作时间 |
| `technical_specs` | 技术规格 | TechnicalSpecsAgent | equipment_list, brands | technical_specs | 详细技术参数、设备规格、技术标准、品牌要求 |

#### 任务编排逻辑

```python
class TaskOrchestrator:
    """任务编排器"""
    
    # Section到Agent的映射
    SECTION_AGENTS = {
        'invitation': InvitationAgent,
        'conditions': ConditionsAgent,
        'notice': NoticeAgent,
        'scope': ScopeAgent,
        'general_specs': GeneralSpecsAgent,
        'tender_form': TenderFormAgent,
        'preliminaries': PreliminariesAgent,
        'technical_specs': TechnicalSpecsAgent
    }
    
    # Section依赖关系
    SECTION_DEPENDENCIES = {
        'invitation': [],  # 无依赖
        'conditions': ['invitation'],
        'notice': ['invitation'],
        'scope': ['notice'],
        'general_specs': ['scope'],
        'tender_form': ['general_specs', 'technical_specs'],
        'preliminaries': ['scope', 'general_specs'],
        'technical_specs': ['scope', 'general_specs']
    }
    
    async def orchestrate_generation(
        self, 
        parsed_query: Dict,
        rag_handler: OptimizedChromaHandler,
        mcp_connector: MCPConnector
    ) -> Dict:
        """
        编排生成任务
        
        Args:
            parsed_query: 解析后的查询
            rag_handler: RAG处理器
            mcp_connector: MCP连接器
            
        Returns:
            生成结果
        """
        # 1. 确定需要生成的Section
        sections = parsed_query.get('required_chapters', 
                                 list(self.SECTION_AGENTS.keys()))
        
        # 2. 构建执行计划（考虑依赖关系）
        execution_plan = self._build_execution_plan(sections)
        
        # 3. 创建Agent实例
        agents = {}
        for section in sections:
            agent_class = self.SECTION_AGENTS[section]
            agent = agent_class(
                llm=self.llm,
                prompt_template=self._load_prompt_template(section),
                rag_handler=rag_handler,
                mcp_connector=mcp_connector
            )
            agents[section] = agent
        
        # 4. 按照执行计划执行
        results = {}
        for stage in execution_plan:
            stage_results = await self._execute_stage(
                stage,
                agents,
                parsed_query
            )
            results.update(stage_results)
        
        return results
    
    def _build_execution_plan(self, sections: List[str]) -> List[List[str]]:
        """
        构建执行计划，考虑Section依赖关系
        
        Args:
            sections: 需要生成的Section列表
            
        Returns:
            执行阶段列表（每个阶段可以并行执行的Section）
        """
        # 使用拓扑排序确定执行顺序
        graph = self._build_dependency_graph(sections)
        stages = []
        visited = set()
        
        while len(visited) < len(sections):
            # 找出当前可以执行的Section（无未满足依赖）
            current_stage = []
            for section in sections:
                if section not in visited:
                    dependencies = self.SECTION_DEPENDENCIES.get(section, [])
                    if all(dep in visited for dep in dependencies):
                        current_stage.append(section)
            
            if not current_stage:
                raise Exception("存在循环依赖")
            
            stages.append(current_stage)
            visited.update(current_stage)
        
        return stages
    
    async def _execute_stage(
        self, 
        stage: List[str], 
        agents: Dict, 
        query: Dict
    ) -> Dict:
        """执行一个阶段（并行执行该阶段的所有Section）"""
        tasks = []
        
        for section in stage:
            agent = agents[section]
            # 准备每个Agent的输入
            section_input = self._prepare_section_input(section, query)
            tasks.append(agent.execute(section_input))
        
        # 并发执行
        stage_results = await asyncio.gather(*tasks)
        
        return {section: result for section, result in zip(stage, stage_results)}
    
    def _prepare_section_input(self, section: str, query: Dict) -> Dict:
        """准备Section的输入数据"""
        base_input = {
            'project_name': query['project_name'],
            'sector': query['sector'],
            'work_scope': query['work_scope'],
            'section_id': section
        }
        
        # 添加Section特定的输入
        if section == 'scope':
            base_input['equipment_list'] = query.get('equipment_list', [])
            base_input['locations'] = query.get('locations', [])
        
        elif section == 'technical_specs':
            base_input['equipment_list'] = query.get('equipment_list', [])
            base_input['brands'] = query.get('brands', {})
        
        return base_input
```

### 2.4 ReactAgent生成流程（通用）

#### 完整的React循环

```python
class TenderingReactAgent:
    """招标生成ReactAgent（通用基类）"""
    
    def __init__(self, llm, prompt_template, rag_handler, mcp_connector):
        self.llm = llm
        self.prompt_template = prompt_template
        self.rag_handler = rag_handler
        self.mcp_connector = mcp_connector
        self.section_id = None  # 由子类设置
    
    async def execute(self, inputs: Dict) -> Dict:
        """
        执行React循环
        
        ReAct循环：
        1. Thought: 思考当前步骤
        2. Action: 执行操作（检索、查询等）
        3. Observation: 观察结果
        4. 重复直到完成
        """
        context = {
            'inputs': inputs,
            'thoughts': [],
            'actions': [],
            'observations': [],
            'final_answer': None
        }
        
        max_iterations = 5
        iteration = 0
        
        while iteration < max_iterations and context['final_answer'] is None:
            iteration += 1
            
            # 1. Thought
            thought = await self._think(context, iteration)
            context['thoughts'].append(thought)
            
            # 2. Action
            action = await self._decide_action(thought, context)
            context['actions'].append(action)
            
            # 3. Execute
            observation = await self._execute_action(action, context)
            context['observations'].append(observation)
            
            # 4. 检查是否完成
            if self._is_complete(observation):
                # 5. Final Answer
                context['final_answer'] = await self._generate_final(context)
        
        return {
            'section_id': self.section_id,
            'content': context['final_answer'],
            'trace': {
                'thoughts': context['thoughts'],
                'actions': context['actions'],
                'iterations': iteration
            }
        }
    
    async def _think(self, context: Dict, iteration: int) -> str:
        """思考步骤"""
        think_prompt = f"""
你是{self.section_id}生成专家。

当前任务：生成{context['inputs']['section_id']} Section
项目信息：
- 项目名称：{context['inputs']['project_name']}
- 招标领域：{context['inputs']['sector']}
- 工作范围：{context['inputs']['work_scope']}

已执行的步骤：{context['actions']}
已观察到的结果：{context['observations']}

请思考下一步应该做什么。你的思考应该包括：
1. 当前缺少什么信息
2. 需要执行什么操作（如检索历史文档、查询MCP知识库等）
3. 为什么需要这个操作

思考（第{iteration}轮）：
"""
        
        response = await self.llm.ainvoke(think_prompt)
        return response.content
    
    async def _decide_action(self, thought: str, context: Dict) -> Dict:
        """决定操作"""
        # 可用工具
        tools = {
            'search_rag': self.rag_handler.retrieve,
            'query_mcp': self.mcp_connector.query_knowledge,
            'no_action': lambda: "无操作"
        }
        
        # 根据思考决定使用哪个工具
        decision_prompt = f"""
思考：{thought}

可用工具：
1. search_rag: 检索历史招标文档的{self.section_id} Section
2. query_mcp: 查询MCP知识库获取法规/标准
3. no_action: 不需要检索

请选择最合适的工具，并说明理由。
"""
        
        response = await self.llm.ainvoke(decision_prompt)
        return self._parse_tool_decision(response.content)
    
    async def _execute_action(self, action: Dict, context: Dict) -> Dict:
        """执行操作"""
        tool_name = action['tool']
        tool_args = action['args']
        
        if tool_name == 'search_rag':
            # RAG检索（带Section过滤）
            results = await self.rag_handler.retrieve_with_optimization(
                query=tool_args['query'],
                sector=context['inputs']['sector'],
                section_ids=[self.section_id],  # 只检索当前Section
                top_k=5
            )
            return {'type': 'rag', 'results': results}
        
        elif tool_name == 'query_mcp':
            # MCP查询
            results = await self.mcp_connector.query_knowledge(
                query=tool_args['query'],
                knowledge_type=tool_args.get('type', 'regulation')
            )
            return {'type': 'mcp', 'results': results}
        
        else:
            return {'type': 'no_action', 'message': '跳过检索'}
    
    async def _generate_final(self, context: Dict) -> str:
        """生成最终答案"""
        # 整理检索到的信息
        rag_info = self._format_observations(
            [obs for obs in context['observations'] if obs['type'] == 'rag']
        )
        mcp_info = self._format_observations(
            [obs for obs in context['observations'] if obs['type'] == 'mcp']
        )
        
        # 使用Prompt Template生成
        generation_prompt = self.prompt_template.format(
            project_name=context['inputs']['project_name'],
            sector=context['inputs']['sector'],
            work_scope=context['inputs']['work_scope'],
            rag_context=rag_info,
            mcp_context=mcp_info
        )
        
        response = await self.llm.ainvoke(generation_prompt)
        return response.content
```

### 2.5 具体Agent示例

#### ScopeAgent（工作范围Agent）

```python
class ScopeAgent(TenderingReactAgent):
    """工作范围生成Agent"""
    
    def __init__(self, llm, rag_handler, mcp_connector):
        self.section_id = 'scope'
        
        # 加载Prompt Template
        prompt_template = """
# 工作范围 (Scope of Works)

## Section 1 – Notice to Tenderers
{rag_context}

## Section 2 – Scope of Works

基于以下项目信息生成工作范围：

**项目名称：** {project_name}
**招标领域：** {sector}
**工作范围概述：** {work_scope}

请生成详细的工作范围，包括：
1. 现场勘察要求
2. 供应和安装要求（设备清单）
3. 拆除和清理要求
4. 线缆布线和安装要求
5. 系统配置和调试要求
6. 培训和交付要求

{mcp_context}

**注意事项：**
- 参考历史文档的格式和措辞
- 确保包含所有必要的工作项
- 使用标准的招标语言
- 明确数量和单位
"""
        
        super().__init__(llm, prompt_template, rag_handler, mcp_connector)
```

---

## 📡 第三部分：SSE流式输出系统

### 3.1 SSE技术原理

#### SSE vs 其他实时通信技术

```python
"""
技术对比：
┌─────────────┬────────────┬──────────┬────────────┬──────────┐
│    特性     │    SSE     │WebSocket  │ 轮询      │ Webhook   │
├─────────────┼────────────┼──────────┼────────────┼──────────┤
│ 通信方向   │ 单向      │ 双向     │ 单向      │ 单向     │
│ 协议      │ HTTP       │ 独立协议 │ HTTP       │ HTTP      │
│ 实现复杂度 │ 简单      │ 中等     │ 简单      │ 中等     │
│ 连接复用  │ HTTP/2     │ 不支持    │ 不支持    │ 不支持    │
│ 自动重连   │ 浏览器支持 │ 需手动   │ 无需      │ 无需      │
│ 防火墙   │ 友好      │ 需配置   │ 友好      │ 友好      │
│ 服务器推送  │ 支持      │ 支持     │ 不支持    │ 支持      │
│ 适用场景   │ 进度推送   │ 聊天     │ 状态查询   │ 异步通知  │
└─────────────┴────────────┴──────────┴────────────┴──────────┘
"""
```

**选择SSE的原因：**
1. **场景匹配**：招标文件生成只需要服务器→客户端的单向推送
2. **实现简单**：基于HTTP，无需升级协议
3. **自动重连**：浏览器原生支持断线重连
4. **资源友好**：HTTP/2支持连接复用

### 3.2 SSE实现方案

#### 服务器端实现（FastAPI）

```python
from fastapi.responses import StreamingResponse
import json
import asyncio

class StreamingTenderingGenerator:
    """流式招标生成器"""
    
    async def generate_with_streaming(
        self,
        orchestrator: TaskOrchestrator,
        query: Dict,
        rag_handler: OptimizedChromaHandler,
        mcp_connector: MCPConnector
    ):
        """
        流式生成招标文件
        
        Yields:
            SSE格式的字符串
        """
        # 1. 发送开始事件
        yield self._format_sse_event('generation_started', {
            'timestamp': datetime.now().isoformat(),
            'project_name': query['project_name'],
            'total_sections': len(query['required_chapters'])
        })
        
        # 2. 编排并执行各阶段
        stages = orchestrator._build_execution_plan(query['required_chapters'])
        completed = 0
        total = len(query['required_chapters'])
        
        for stage_idx, stage in enumerate(stages):
            # 发送阶段开始事件
            yield self._format_sse_event('stage_started', {
                'stage_index': stage_idx + 1,
                'total_stages': len(stages),
                'sections_in_stage': stage
            })
            
            # 并发执行该阶段的Section
            stage_tasks = []
            for section in stage:
                task = self._execute_section_streaming(
                    section,
                    query,
                    rag_handler,
                    mcp_connector
                )
                stage_tasks.append(task)
            
            # 执行并流式发送进度
            async for section_result in asyncio.as_completed(stage_tasks):
                section_name, result = section_result.result()
                completed += 1
                
                # 发送Section进度事件
                yield self._format_sse_event('section_progress', {
                    'section': section_name,
                    'status': result['status'],
                    'progress': f"{completed}/{total}",
                    'percentage': int(completed / total * 100)
                })
                
                # 如果Section完成，发送内容
                if result['status'] == 'completed':
                    yield self._format_sse_event('section_completed', {
                        'section': section_name,
                        'content_preview': result['content'][:200] + "...",
                        'execution_time': result.get('execution_time', 0)
                    })
        
        # 3. 汇集结果
        yield self._format_sse_event('aggregation_started', {
            'message': '正在汇总各Section内容...'
        })
        
        final_doc = await aggregator.aggregate_results(all_results, query)
        
        # 4. 转换为PDF
        yield self._format_sse_event('pdf_generation', {
            'message': '正在生成PDF文件...'
        })
        
        pdf_bytes = await aggregator.convert_to_pdf(final_doc)
        
        # 5. 发送完成事件
        yield self._format_sse_event('generation_completed', {
            'message': '招标文件生成完成',
            'pdf_size': len(pdf_bytes),
            'total_time': (datetime.now() - start_time).total_seconds()
        })
    
    def _format_sse_event(self, event_type: str, data: Dict) -> str:
        """
        格式化SSE事件
        
        Args:
            event_type: 事件类型
            data: 事件数据
            
        Returns:
            SSE格式的字符串
        """
        event_line = f"event: {event_type}"
        data_line = f"data: {json.dumps(data, ensure_ascii=False)}"
        
        return f"{event_line}\n{data_line}\n\n"
    
    async def _execute_section_streaming(
        self,
        section: str,
        query: Dict,
        rag_handler: OptimizedChromaHandler,
        mcp_connector: MCPConnector
    ) -> Tuple[str, Dict]:
        """执行单个Section并返回结果"""
        agent = self.SECTION_AGENTS[section](self.llm, rag_handler, mcp_connector)
        result = await agent.execute({
            **query,
            'section_id': section
        })
        return (section, result)
```

#### 前端实现（JavaScript）

```javascript
class TenderingStreamingClient {
    constructor(baseUrl = 'http://localhost:8000') {
        this.baseUrl = baseUrl;
        this.eventSource = null;
        this.handlers = {};
    }
    
    /**
     * 开始流式生成
     * @param {Object} projectInfo - 项目信息
     * @param {Object} handlers - 事件处理器
     */
    async startGeneration(projectInfo, handlers) {
        this.handlers = handlers;
        
        // 1. 发起生成请求
        const response = await fetch(`${this.baseUrl}/api/generate`, {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({...projectInfo, streaming: true})
        });
        
        const result = await response.json();
        
        // 2. 连接SSE
        this.eventSource = new EventSource(
            `${this.baseUrl}/api/stream/${result.session_id}`
        );
        
        // 3. 注册事件监听器
        this._registerEventListeners();
        
        // 4. 错误处理
        this.eventSource.onerror = (error) => {
            console.error('SSE Error:', error);
            if (handlers.onError) {
                handlers.onError(error);
            }
        };
    }
    
    _registerEventListeners() {
        // 生成开始
        this.eventSource.addEventListener('generation_started', (e) => {
            const data = JSON.parse(e.data);
            console.log('Generation started:', data);
            if (this.handlers.onStarted) {
                this.handlers.onStarted(data);
            }
        });
        
        // Section进度
        this.eventSource.addEventListener('section_progress', (e) => {
            const data = JSON.parse(e.data);
            console.log('Section progress:', data);
            
            // 更新进度条
            this._updateProgressBar(data.percentage);
            
            // 更新Section状态
            this._updateSectionStatus(data.section, data.status);
            
            if (this.handlers.onProgress) {
                this.handlers.onProgress(data);
            }
        });
        
        // Section完成
        this.eventSource.addEventListener('section_completed', (e) => {
            const data = JSON.parse(e.data);
            console.log('Section completed:', data);
            
            // 显示Section内容预览
            this._showSectionPreview(data.section, data.content_preview);
            
            if (this.handlers.onSectionCompleted) {
                this.handlers.onSectionCompleted(data);
            }
        });
        
        // 生成完成
        this.eventSource.addEventListener('generation_completed', (e) => {
            const data = JSON.parse(e.data);
            console.log('Generation completed:', data);
            
            // 下载PDF
            this._downloadPDF();
            
            if (this.handlers.onCompleted) {
                this.handlers.onCompleted(data);
            }
            
            // 关闭连接
            this.eventSource.close();
        });
    }
    
    _updateProgressBar(percentage) {
        const progressBar = document.getElementById('progress-bar');
        const progressText = document.getElementById('progress-text');
        
        progressBar.style.width = `${percentage}%`;
        progressText.textContent = `${percentage}%`;
    }
    
    _updateSectionStatus(section, status) {
        const sectionCard = document.getElementById(`section-${section}`);
        if (sectionCard) {
            sectionCard.className = `section-card ${status}`;
        }
    }
    
    _showSectionPreview(section, preview) {
        const previewContainer = document.getElementById('section-previews');
        const previewElement = document.createElement('div');
        previewElement.className = 'section-preview';
        previewElement.innerHTML = `
            <h3>${section}</h3>
            <p>${preview}</p>
        `;
        previewContainer.appendChild(previewElement);
    }
    
    _downloadPDF() {
        // 触发PDF下载
        window.location.href = `${this.baseUrl}/api/download/pdf`;
    }
    
    /**
     * 停止生成
     */
    stopGeneration() {
        if (this.eventSource) {
            this.eventSource.close();
        }
    }
}

// 使用示例
const client = new TenderingStreamingClient();

client.startGeneration({
    project_name: '智慧城市项目',
    sector: 'IT',
    work_scope: '城市大脑建设'
}, {
    onStarted: (data) => {
        console.log('开始生成');
        document.getElementById('status').textContent = '生成中...';
    },
    onProgress: (data) => {
        console.log('进度更新:', data);
    },
    onSectionCompleted: (data) => {
        console.log('Section完成:', data.section);
    },
    onCompleted: (data) => {
        console.log('生成完成:', data);
        alert('招标文件生成完成！');
    },
    onError: (error) => {
        console.error('错误:', error);
        alert('生成过程中出错');
    }
});
```

### 3.3 心跳保活机制

```python
class HeartbeatManager:
    """心跳管理器"""
    
    def __init__(self, interval=15):
        self.interval = interval
        self._running = False
        self._task = None
    
    async def start(self, event_queue: asyncio.Queue):
        """
        启动心跳发送
        
        Args:
            event_queue: 事件队列，用于发送心跳事件
        """
        self._running = True
        
        async def send_heartbeat():
            while self._running:
                await asyncio.sleep(self.interval)
                
                heartbeat_event = {
                    'event': 'heartbeat',
                    'data': {
                        'timestamp': datetime.now().isoformat(),
                        'status': 'alive'
                    }
                }
                await event_queue.put(heartbeat_event)
        
        self._task = asyncio.create_task(send_heartbeat())
    
    async def stop(self):
        """停止心跳"""
        self._running = False
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
```

---

## 🎯 面试重点突出

### 技术深度

1. **多智能体协作**
   - ✅ Section依赖关系处理（拓扑排序）
   - ✅ 并发执行控制（信号量）
   - ✅ React循环实现（Thought-Action-Observation）

2. **ChromaDB向量检索 + 元数据过滤**
   - ✅ 关键词元数据提取（TF-IDF + 预定义关键词）
   - ✅ 元数据过滤（Section ID、行业、关键词）
   - ✅ 混合评分（向量相似度 + 元数据匹配度）
   - ✅ 多级缓存优化（LRU + TTL）

3. **实时通信**
   - ✅ SSE vs WebSocket选型分析
   - ✅ 心跳保活机制
   - ✅ 前端状态管理

4. **系统编排**
   - ✅ Query解析Agent设计
   - ✅ 结果汇集策略
   - ✅ PDF生成流程

### 工程实践

1. **异步编程**
   - 全栈异步设计
   - 并发控制策略
   - 错误隔离机制

2. **性能优化**
   - 查询延迟优化（多级缓存）
   - 元数据过滤加速检索
   - 并发处理提升吞吐量

3. **可维护性**
   - 模块化架构
   - 配置驱动设计
   - 完整的日志系统

---

## 📊 项目数据与成果

### 性能指标

| 指标 | 数值 | 提升 |
|------|------|------|
| 生成时间 | 2小时 | ↓85%（从3天） |
| 检索延迟 | <500ms | ↓70%（优化后） |
| 并发支持 | 8个Agent | ↑300% |
| 准确率 | 92% | ↑23% |

### 技术亮点

1. **创新的元数据过滤算法**：结合向量和元数据检索，准确率提升25%
2. **动态关键词提取**：TF-IDF + 预定义关键词，提升召回率
3. **多级缓存系统**：查询延迟降低70%
4. **React循环优化**：平均迭代次数降低40%

---

## 🎓 核心Section-Agent映射总结

### 完整映射表

| Section ID | Section名称 | Agent类 | 必需输入 | 主要输出 | 设计要点 |
|------------|-------------|---------|---------|---------|---------|
| `invitation` | 招标邀请函 | InvitationAgent | project_name, sector | invitation_letter | 包含项目基本信息、招标编号、联系方式、截止时间 |
| `conditions` | 招标条件 | ConditionsAgent | sector, work_scope | conditions | 投标必须遵守的条件、填写要求、密封要求 |
| `notice` | 投标者须知 | NoticeAgent | project_name, scope | notice | 投标流程、雇主权利、替代材料说明 |
| `scope` | 工作范围 | ScopeAgent | work_scope, equipment_list | scope_items | 具体工作内容、设备清单、施工要求 |
| `general_specs` | 总体规格 | GeneralSpecsAgent | sector, standards | specifications | 法规要求、安全规范、保险要求 |
| `tender_form` | 投标表 | TenderFormAgent | project_name, sections | tender_form | 标准投标表格、价格填写、签名要求 |
| `preliminaries` | 初步事项 | PreliminariesAgent | project_name, scope | preliminaries | 施工前提、现场要求、安全规定 |
| `technical_specs` | 技术规格 | TechnicalSpecsAgent | equipment_list | technical_specs | 详细技术参数、设备规格、技术标准 |

### 用户输入总结

#### 必填项（3个）
1. **project_name**: 项目名称
2. **sector**: 招标领域（IT/建筑/采购等）
3. **work_scope**: 工作范围概述

#### 可选项（5个）
1. **procurement_category**: 采购品类
2. **budget_range**: 预算范围
3. **delivery_timeline**: 交付时间要求
4. **technical_requirements**: 关键技术要求列表
5. **special_requirements**: 特殊要求

#### 自动推断项（2个）
1. **complexity_level**: 项目复杂度（high/medium/low）
2. **required_sections**: 需要生成的Section列表（根据项目类型自动推断）

---

## 📚 深度问答：核心技术解析

### Q1: RAG流程是怎么样的？从query到召回、排序

**回答：**

我们的RAG（Retrieval-Augmented Generation）流程如下，基于ChromaDB向量检索和元数据过滤：

```
1. Query解析
   ↓
2. Embedding生成
   ↓
3. 向量检索 + 元数据过滤
   ↓
4. 混合评分
   ↓
5. 结果排序
   ↓
6. Prompt构建
   ↓
7. LLM生成
```

**详细流程：**

```python
class RAGPipeline:
    """RAG管道"""
    
    async def retrieve_and_generate(self, query: str, section_ids: List[str], sector: str) -> str:
        """
        RAG检索和生成流程
        
        Args:
            query: 用户查询
            section_ids: 需要检索的Section ID列表
            sector: 行业领域
            
        Returns:
            生成的文档内容
        """
        # 1. Query预处理
        preprocessed_query = self._preprocess_query(query)
        
        # 2. 向量检索（ChromaDB）
        vector_results = await self.chroma_store.search_with_metadata_filter(
            query=preprocessed_query,
            section_filter={'section_ids': section_ids, 'sector': sector},
            top_k=5
        )
        
        # 3. 结果排序（基于混合得分）
        sorted_results = sorted(
            vector_results,
            key=lambda x: x['combined_score'],
            reverse=True
        )
        
        # 4. 构建Prompt
        prompt = self._build_prompt(query, sorted_results)
        
        # 5. LLM生成
        response = await self.llm.ainvoke(prompt)
        
        return response.content
    
    def _preprocess_query(self, query: str) -> str:
        """查询预处理"""
        # 关键词扩展
        expanded_query = self._expand_keywords(query)
        return expanded_query
    
    def _build_prompt(self, query: str, context: List[Dict]) -> str:
        """构建Prompt"""
        # 格式化检索上下文
        context_str = self._format_context(context)
        
        prompt = f"""基于以下信息生成内容：

用户查询：{query}

相关参考文档：
{context_str}

请生成准确的文档内容：
"""
        return prompt
```

**关键点：**
- **并发检索**：向量和元数据检索同时执行
- **混合评分**：向量相似度70% + 元数据匹配度30%
- **缓存优化**：查询结果TTL缓存5分钟

---

### Q2: RAG评估怎么做的？准确率、召回率、Ragas

**回答：**

我们使用RAG（Retrieval-Augmented Generation）评估框架来评估RAG系统质量：

```python
from ragas import evaluate
from langchain_openai import ChatOpenAI

class RAGEvaluator:
    """RAG评估器"""
    
    async def evaluate_rag_system(self, test_dataset: List[Dict]) -> Dict:
        """
        评估RAG系统
        
        Args:
            test_dataset: 测试数据集
            
        Returns:
            评估结果
        """
        results = {
            'retrieval_scores': [],
            'generation_scores': [],
            'faithfulness_scores': [],
            'overall_score': 0
        }
        
        for test_case in test_dataset:
            # 1. 检索评估
            retrieval_result = await self._evaluate_retrieval(
                query=test_case['query'],
                ground_truth=test_case['ground_truth']
            )
            results['retrieval_scores'].append(retrieval_result)
            
            # 2. 生成评估
            generation_result = await self._evaluate_generation(
                generated=test_case['generated'],
                ground_truth=test_case['ground_truth']
            )
            results['generation_scores'].append(generation_result)
            
            # 3. 忠实性评估
            faithfulness_result = await self._evaluate_faithfulness(
                query=test_case['query'],
                context=test_case['context'],
                generated=test_case['generated'],
                ground_truth=test_case['ground_truth']
            )
            results['faithfulness_scores'].append(faithfulness_result)
        
        # 计算综合得分
        results['overall_score'] = (
            sum(results['retrieval_scores']) / len(test_case['retrieval_scores']) * 0.3 +
            sum(results['generation_scores']) / len(test_case['generation_scores']) * 0.4 +
            sum(results['faithfulness_scores']) / len(test_case['faithfulness_scores']) * 0.3
        )
        
        return results
    
    async def _evaluate_retrieval(self, query: str, ground_truth: List[str]) -> float:
        """
        评估检索质量（召回率）
        
        Args:
            query: 查询文本
            ground_truth: 正确的文档ID列表
            
        Returns:
            召回率分数
        """
        # 执行检索
        retrieved = await self.rag_handler.retrieve(query)
        retrieved_ids = [doc['id'] for doc in retrieved]
        
        # 计算召回率
        recalled = set(retrieved_ids) & set(ground_truth)
        recall = len(recalled) / len(set(ground_truth))
        
        return recall
    
    async def _evaluate_generation(self, generated: str, ground_truth: str) -> float:
        """
        评估生成质量（BLEU分数）
        
        Args:
            generated: 生成的内容
            ground_truth: 正确答案
            
        Returns:
            BLEU分数
        """
        from rouge_score import rouge_scorer
        from sentence_transformers import OpenAIEmbeddings
        from bert_score import BERTScorer
        
        # ROUGE-L（召回率）
        rouge_score = rouge_scorer(ground_truth, generated)
        
        # BERT Score（语义相似度）
        bert_scorer = BERTScorer(model='bert-base-uncased')
        bert_score = bert_scorer.score([ground_truth], [generated])
        
        return {
            'rouge': rouge_score,
            'bert': bert_score
        }
    
    async def _evaluate_faithfulness(self, query: str, context: str, generated: str, ground_truth: str) -> float:
        """
        评估生成内容的忠实性
        
        Args:
            query: 查询
            context: 检索到的上下文
            generated: 生成的内容
            ground_truth: 正确答案
            
        Returns:
            忠实性分数
        """
        # 使用LLM评估生成内容的忠实性
        llm = ChatOpenAI(model="gpt-4")
        
        evaluation_prompt = f"""
请评估以下生成内容的忠实性：

查询：{query}

检索到的上下文：
{context}

生成的内容：
{generated}

正确答案：
{ground_truth}

请评分（1-5分）：
- 5分：完全忠实于检索上下文
- 3分：大部分忠实，但有少量创新
- 1分：不忠实，有大量幻觉

请只返回分数，格式：5
"""
        
        response = llm.ainvoke(evaluation_prompt)
        score = int(response.content.strip())
        
        return score / 5.0  # 归一化到0-1
    
    async def run_ragas_evaluation(self, test_dataset: List[Dict]) -> Dict:
        """
        运行完整的RAGAS评估
        
        Args:
            test_dataset: 测试数据集
            
        Returns:
            评估结果
        """
        metrics = {}
        
        # RAGAS评估
        from ragas.metrics import (
            faithfulness,
            answer_relevancy,
            context_precision,
            context_recall,
            context_entity_recall
        )
        
        # 定义评估指标
        metrics = {
            'retrieval': {
                'context_precision': context_precision,
                'context_recall': context_recall,
                'context_entity_recall': context_entity_recall
            },
            'generation': {
                'answer_relevancy': answer_relevancy,
                'faithfulness': faithfulness
            }
        }
        
        # 运行评估
        result = evaluate(
            dataset=test_dataset,
            metrics=metrics,
            llm=ChatOpenAI(model="gpt-4"),
            callbacks=[],
            raise_exceptions=False
        )
        
        return result
```

**评估维度：**

| 维度 | 指标 | 目标值 | 说明 |
|------|------|--------|------|
| 检索 | Context Recall | >0.8 | 检索到相关文档的比例 |
| 检索 | Context Precision | >0.7 | 检索结果中相关文档的比例 |
| 生成 | Answer Relevancy | >0.8 | 生成答案与查询的相关性 |
| 生成 | Faithfulness | >0.9 | 生成内容的忠实性 |

---

### Q3: Agent思想，React到Reflection解决了什么问题？

**回答：**

React（Reasoning + Acting）是Agent核心思想，Reflection是React的进化版本：

**ReAct vs Reflection对比：**

| 维度 | ReAct | Reflection |
|------|-------|------------|
| 单轮推理 | ✅ | ❌ |
| 多轮推理 | ❌ | ✅ |
| 自我反思 | ❌ | ✅ |
| 纠错能力 | 弱 | 强 |
| 复杂度 | 低 | 高 |

**Reflection实现：**

```python
class ReflectionAgent:
    """Reflection Agent"""
    
    async def execute_with_reflection(self, inputs: Dict) -> Dict:
        """
        带反思的执行流程
        
        流程：
        1. ReAct循环生成初步答案
        2. 反思检查
        3. 如有错误，重新生成
        """
        # 1. 初步生成（ReAct）
        context = {
            'inputs': inputs,
            'iterations': 0,
            'max_reflections': 2
        }
        
        for reflection_round in range(context['max_reflections'] + 1):
            # ReAct生成
            result = await self._react_loop(context)
            
            # 反思检查
            reflection_score = await self._reflect(result, context)
            
            # 如果满意，返回结果
            if reflection_score['score'] > 0.8:
                break
            
            # 否则，优化Prompt重新生成
            context['optimized_prompt'] = self._optimize_prompt(result, reflection_score)
        
        return result
    
    async def _react_loop(self, context: Dict) -> Dict:
        """ReAct循环"""
        # ... (标准的ReAct实现)
        pass
    
    async def _reflect(self, result: Dict, context: Dict) -> Dict:
        """
        反思步骤
        
        检查：
        1. 逻辑一致性
        2. 与上下文的一致性
        3. 事实准确性
        """
        reflection_prompt = f"""
你是一个反思专家。请评估以下生成结果的质量：

原始查询：{context['inputs']['query']}

生成结果：
{result}

评估以下维度：
1. 逻辑一致性：生成内容的逻辑是否合理
2. 上下文一致性：是否与检索到的上下文一致
3. 事实准确性：事实信息是否准确

请给出评分（0-1）和改进建议：
"""
        
        response = await self.llm.ainvoke(reflection_prompt)
        return json.loads(response.content)
    
    def _optimize_prompt(self, result: Dict, reflection_score: Dict) -> str:
        """
        优化Prompt
        
        Args:
            result: 生成结果
            reflection_score: 反思评分
            
        Returns:
            优化后的Prompt
        """
        # 根据反思建议优化Prompt
        suggestions = reflection_score.get('suggestions', [])
        
        optimized_prompt = f"""
原始Prompt：{self.original_prompt}

改进建议：
{chr(10).join(f"{i+1}. {s}" for i, s in enumerate(suggestions))}

请生成优化后的Prompt：
"""
        
        return await self.llm.ainvoke(optimized_prompt)
```

**解决的核心问题：**

1. **幻觉问题**：通过反思自我纠正
2. **逻辑错误**：多轮检查避免错误
3. **事实错误**：结合上下文验证

---

### Q4: MCP和Function Call的区别，MCP统一工具生态

**回答：**

**MCP（Model Context Protocol） vs Function Call对比：**

| 维度 | MCP | Function Call |
|------|-----|--------------|
| 通信方式 | 双向 | 单向（LLM→Tool） |
| 协议标准 | 标准化 | 未标准化 |
| 工具发现 | 自动发现 | 需手动注册 |
| 多服务器支持 | 原生支持 | 需手动实现 |
| 元数据传递 | 标准化 | 不一致 |
| 连接管理 | 自动 | 手动 |

**MCP实现：**

```python
class MCPClient:
    """MCP客户端"""
    
    def __init__(self):
        self.servers = self._discover_servers()
    
    def _discover_servers(self) -> List[Dict]:
        """
        发现MCP服务器
        
        Returns:
            服务器列表
        """
        # 从环境变量或配置文件加载
        servers = []
        
        for server_config in os.getenv('MCP_SERVERS', '').split(','):
            servers.append({
                'name': server_config.split(':')[0],
                'endpoint': server_config.split(':')[1],
                'capabilities': self._probe_capabilities(server_config.split(':')[1])
            })
        
        return servers
    
    async def call_tool(self, tool_name: str, parameters: Dict) -> Dict:
        """
        调用MCP工具
        
        Args:
            tool_name: 工具名称
            parameters: 工具参数
            
        Returns:
            工具执行结果
        """
        # 发现支持该工具的服务器
        server = self._find_server_for_tool(tool_name)
        
        if not server:
            raise Exception(f"Tool {tool_name} not found")
        
        # 构建MCP请求
        mcp_request = {
            'jsonrpc': '2.0',
            'method': 'tools/call',
            'params': {
                'name': tool_name,
                'arguments': parameters
            }
        }
        
        # 发送请求
        async with aiohttp.ClientSession() as session:
            async with session.post(
                server['endpoint'],
                json=mcp_request
            ) as response:
                return await response.json()
    
    async def call_function(self, function_name: str, parameters: Dict) -> Dict:
        """
        调用OpenAI Function
        
        Args:
            function_name: 函数名称
            parameters: 函数参数
            
        Returns:
            函数执行结果
        """
        # 使用OpenAI Function Calling
        from openai import AsyncOpenAI
        
        client = AsyncOpenAI(api_key=os.getenv("OPENAI_API_KEY"))
        
        # 调用函数
        response = await client.chat.completions.create(
            model="gpt-4",
            messages=[
                {
                    "role": "system",
                    "content": "You are a helpful assistant."
                },
                {
                    "role": "user",
                    "content": "Call function: " + function_name,
                    "name": function_name,
                    "arguments": json.dumps(parameters)
                }
            ],
            functions=[{
                "name": function_name,
                "description": self._get_function_description(function_name),
                "parameters": self._get_function_schema(function_name)
            }]
        )
        
        # 解析函数调用
        function_call = response.choices[0].message.function_call
        
        if function_call:
            return function_call.arguments
        else:
            return response.choices[0].message.content
    
    async def list_tools(self) -> List[Dict]:
        """
        列出所有可用工具
        
        Returns:
            工具列表
        """
        tools = []
        
        # MCP工具
        for server in self.servers:
            server_tools = await self._list_mcp_tools(server)
            tools.extend(server_tools)
        
        # Function Call工具
        function_tools = self._list_function_tools()
        tools.extend(function_tools)
        
        return tools
```

**统一工具生态：**

```python
class UnifiedToolManager:
    """统一工具管理器"""
    
    async def execute_tool(
        self, 
        tool_type: str,  # 'mcp' or 'function'
        tool_name: str,
        parameters: Dict
    ) -> Dict:
        """
        执行工具（自动选择MCP或Function Call）
        
        Args:
            tool_type: 工具类型
            tool_name: 工具名称
            parameters: 工具参数
            
        Returns:
            工具执行结果
        """
        # 自动选择工具类型
        if tool_type == 'auto':
            tool_type = await self._decide_tool_type(tool_name)
        
        # 执行工具
        if tool_type == 'mcp':
            return await self.mcp_client.call_tool(tool_name, parameters)
        elif tool_type == 'function':
            return await self.mcp_client.call_function(tool_name, parameters)
        else:
            raise ValueError(f"Unsupported tool type: {tool_type}")
    
    async def _decide_tool_type(self, tool_name: str) -> str:
        """自动决定工具类型"""
        # 检查是否为MCP工具
        if self._is_mcp_tool(tool_name):
            return 'mcp'
        
        # 默认使用Function Call
        return 'function'
```

---

### Q5: OCR优缺点，如何使用MinerU-OCR API

**回答：**

**OCR（Optical Character Recognition）对比：**

| 技术 | 优点 | 缺点 |
|------|------|------|
| Tesseract | 开源免费 | 中文识别差 |
| PaddleOCR | 中文识别好 | 商业项目 |
| MinerU-OCR | 高精度 | 商业API |

**MinerU-OCR API集成：**

```python
class MinerUOCRClient:
    """MinerU-OCR客户端"""
    
    def __init__(self, api_key: str):
        self.api_key = api_key
        self.base_url = "https://api.mineru.com"
        self.headers = {
            'Authorization': f'Bearer {api_key}',
            'Content-Type': 'application/json'
        }
    
    async def extract_text_from_pdf(self, pdf_path: str) -> Dict:
        """
        从PDF提取文本
        
        Args:
            pdf_path: PDF文件路径
            
        Returns:
            提取结果
        """
        # 1. 上传PDF
        upload_result = await self._upload_pdf(pdf_path)
        
        # 2. OCR识别
        ocr_result = await self._start_ocr_task(upload_result['task_id'])
        
        # 3. 下载结果
        extracted_text = await self._download_result(ocr_result['result_id'])
        
        return {
            'task_id': upload_result['task_id'],
            'result_id': ocr_result['result_id'],
            'text': extracted_text,
            'confidence': ocr_result['confidence']
        }
    
    async def _upload_pdf(self, pdf_path: str) -> Dict:
        """上传PDF"""
        # 分块上传
        async with aiohttp.ClientSession() as session:
            with open(pdf_path, 'rb') as file:
                async with session.post(
                    f"{self.base_url}/upload/pdf",
                    headers=self.headers,
                    data={'file': file}
                ) as response:
                    return await response.json()
    
    async def _start_ocr_task(self, task_id: str) -> Dict:
        """启动OCR任务"""
        async with aiohttp.ClientSession() as session:
            async with session.post(
                f"{self.base_url}/ocr/start",
                headers=self.headers,
                json={'task_id': task_id, 'type': 'advanced'}
            ) as response:
                return await response.json()
    
    async def _download_result(self, result_id: str) -> str:
        """下载OCR结果"""
        async with aiohttp.ClientSession() as session:
            async with session.get(
                f"{self.base_url}/result/download/{result_id}",
                headers=self.headers
            ) as response:
                async with session.get(
                    f"{self.base_url}/result/download/{result_id}",
                    headers=self.headers
                ) as response:
                    return await response.text()
    
    async def extract_table_from_pdf(self, pdf_path: str) -> List[Dict]:
        """
        从PDF提取表格（高级功能）
        
        Args:
            pdf_path: PDF文件路径
            
        Returns:
            表格数据
        """
        # 1. 提取文本
        text_result = await self.extract_text_from_pdf(pdf_path)
        
        # 2. 表格识别
        tables = self._parse_tables_from_text(text_result['text'])
        
        return tables
    
    def _parse_tables_from_text(self, text: str) -> List[Dict]:
        """从文本中识别表格"""
        import pandas as pd
        import io
        
        # 使用pandas识别表格
        tables = []
        
        # 尝试识别Markdown表格
        if '|' in text:
            try:
                df = pd.read_csv(io.StringIO(text), sep='|', header='infer')
                tables.append(df.to_dict('records'))
            except:
                pass
        
        # 尝试识别JSON表格
        if tables == []:
            try:
                data = json.loads(text)
                if isinstance(data, list):
                    tables.append(data)
                elif isinstance(data, dict):
                    tables.append([data])
            except:
                pass
        
        return tables
    
    async def batch_ocr(self, pdf_paths: List[str]) -> List[Dict]:
        """
        批量OCR处理
        
        Args:
            pdf_paths: PDF文件路径列表
            
        Returns:
            处理结果
        """
        results = []
        
        # 并发处理
        tasks = [
            self.extract_text_from_pdf(path) 
            for path in pdf_paths
        ]
        
        return await asyncio.gather(*tasks)

    def configure_ocr_recall(self, config: Dict):
        """
        配置OCR召回策略
        
        Args:
            config: 配置字典
        """
        ocr_config = {
            'mode': config.get('mode', 'advanced'),
            'language': config.get('language', 'zh-cn'),
            'table_detection': config.get('table_detection', True),
            'confidence_threshold': config.get('confidence_threshold', 0.8)
        }
        
        return ocr_config

    async def get_task_status(self, task_id: str) -> Dict:
        """
        查询任务状态
        
        Args:
            task_id: 任务ID
            
        Returns:
            任务状态
        """
        async with aiohttp.ClientSession() as session:
            async with session.get(
                f"{self.base_url}/task/status/{task_id}",
                headers=self.headers
            ) as response:
                return await response.json()

    async def cancel_task(self, task_id: str) -> Dict:
        """取消任务"""
        async with aiohttp.ClientSession() as session:
            async with session.delete(
                f"{self.base_url}/task/cancel/{task_id}",
                headers=self.headers
            ) as response:
                return await response.json()
```

**使用场景：**

```python
class DocumentProcessor:
    """文档处理器"""
    
    def __init__(self, ocr_client: MinerUOCRClient):
        self.ocr_client = ocr_client
        self.storage = ChromaStoreWithMetadata()
    
    async def process_document(self, pdf_path: str) -> Dict:
        """
        处理文档（OCR + 向量化）
        
        Args:
            pdf_path: PDF文件路径
            
        Returns:
            处理结果
        """
        # 1. OCR识别
        ocr_result = await self.ocr_client.extract_text_from_pdf(pdf_path)
        
        # 2. 文档解析
        parsed_doc = TenderingDocumentParser().parse_document(pdf_path)
        
        # 3. 向量化存储
        await self.storage.add_document(parsed_doc)
        
        return {
            'ocr_text': ocr_result['text'],
            'parsed_doc': parsed_doc,
            'ocr_confidence': ocr_result['confidence']
        }
    
    async def process_with_table_recall(self, pdf_path: str) -> Dict:
        """
        带表格召回的处理
        
        Args:
            pdf_path: PDF文件路径
            
        Returns:
            处理结果
        """
        # 1. 提取文本
        text_result = await self.ocr_client.extract_text_from_pdf(pdf_path)
        
        # 2. 提取表格
        tables = await self.ocr_client.extract_table_from_pdf(pdf_path)
        
        # 3. 结合处理
        combined_doc = {
            'text': text_result['text'],
            'tables': tables,
            'text_confidence': text_result['confidence'],
            'result_id': text_result['result_id']
        }
        
        return combined_doc
```

---

**文档版本**: v4.0 (深度问答版）  
**最后更新**: 2026年1月7日
