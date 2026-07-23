"""
HD-Diff 基础解析器抽象类
定义文档解析的标准接口和通用数据结构
"""

from abc import ABC, abstractmethod
from typing import List, Dict, Any, Optional
from dataclasses import dataclass, field


@dataclass
class DocumentNode:
    """文档节点：表示一个章节或段落"""
    id: str
    title: str
    level: int
    number: str = ""
    content: str = ""
    children: List['DocumentNode'] = field(default_factory=list)
    blocks: List[Dict[str, Any]] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式"""
        return {
            'id': self.id,
            'title': self.title,
            'level': self.level,
            'number': self.number,
            'content': self.content,
            'children': [child.to_dict() for child in self.children],
            'blocks': self.blocks,
            'metadata': self.metadata
        }


@dataclass
class DocumentTree:
    """文档树：整个文档的结构化表示"""
    document_id: str
    document_name: str
    version: str = "1.0"
    root_nodes: List[DocumentNode] = field(default_factory=list)
    all_nodes: Dict[str, DocumentNode] = field(default_factory=dict)
    content_map: Dict[str, List[Dict[str, Any]]] = field(default_factory=dict)
    
    def build_index(self):
        """构建节点索引"""
        def traverse(nodes: List[DocumentNode]):
            for node in nodes:
                self.all_nodes[node.id] = node
                traverse(node.children)
        
        traverse(self.root_nodes)
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式"""
        return {
            'documentId': self.document_id,
            'documentName': self.document_name,
            'version': self.version,
            'tree': [node.to_dict() for node in self.root_nodes]
        }


class BaseParser(ABC):
    """文档解析器基类"""
    
    def __init__(self):
        self.supported_extensions: List[str] = []
    
    @abstractmethod
    def parse(self, content: str, doc_name: str = "document") -> DocumentTree:
        """
        解析文档内容并返回结构化树
        
        Args:
            content: 文件内容字符串（不是文件路径）
            doc_name: 文档名称
            
        Returns:
            DocumentTree: 文档树对象
        """
        pass
    
    @abstractmethod
    def supports(self, file_path: str) -> bool:
        """判断是否支持该文件格式"""
        pass
    
    def parse_file(self, file_path: str) -> DocumentTree:
        """
        从文件读取内容并解析（辅助方法）
        
        Args:
            file_path: 文件路径
            
        Returns:
            DocumentTree: 文档树对象
        """
        import os
        with open(file_path, 'r', encoding='utf-8') as f:
            content = f.read()
        doc_name = os.path.basename(file_path)
        return self.parse(content, doc_name)
    
    def normalize_text(self, text: str) -> str:
        """
        文本归一化处理
        - 去除多余空格
        - 统一换行符
        - 去除首尾空白
        """
        if not text:
            return ""
        
        # 统一换行符
        text = text.replace('\r\n', '\n').replace('\r', '\n')
        
        # 去除每行首尾空白
        lines = [line.strip() for line in text.split('\n')]
        text = '\n'.join(lines)
        
        # 去除多余空行
        while '\n\n\n' in text:
            text = text.replace('\n\n\n', '\n\n')
        
        return text.strip()
    
    def extract_title_number(self, title: str) -> tuple[str, str]:
        """
        从标题中提取编号和纯标题
        
        例如："1.1 系统架构" -> ("1.1", "系统架构")
             "第三章 需求分析" -> ("第三章", "需求分析")
        """
        import re
        
        # 匹配数字编号模式：1, 1.1, 1.1.1 等
        patterns = [
            r'^(\d+(?:\.\d+)*)\s*[、.．\s]\s*(.+)$',  # 1.1, 1, 1.1.1
            r'^第 ([一二三四五六七八九十\d]+[章条])\s*(.+)$',  # 第一章，第一条
            r'^([A-Z](?:\.\d+)*)\s*[、.．\s]\s*(.+)$',  # A, A.1
        ]
        
        for pattern in patterns:
            match = re.match(pattern, title.strip())
            if match:
                return match.group(1), match.group(2)
        
        # 无编号情况
        return "", title.strip()
    
    def generate_node_id(self, prefix: str, path: str) -> str:
        """生成节点唯一 ID"""
        import hashlib
        path_hash = hashlib.md5(path.encode()).hexdigest()[:8]
        return f"{prefix}_{path_hash}"
    
    def detect_heading_level(self, title: str) -> int:
        """
        基于标题编号检测层级深度
        1 -> 1, 1.1 -> 2, 1.1.1 -> 3
        """
        import re
        
        # 提取编号部分
        match = re.match(r'^(\d+(?:\.\d+)*)', title)
        if match:
            number = match.group(1)
            return len(number.split('.'))
        
        # 中文编号
        if '章' in title or '节' in title:
            return 1
        
        return 1  # 默认层级
