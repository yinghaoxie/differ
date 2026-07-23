"""
HD-Diff 文档解析器模块
支持多种文档格式的解析与归一化
"""

from .base_parser import BaseParser, DocumentTree, DocumentNode
from .markdown_parser import MarkdownParser
from .docx_parser import DocxParser
from .txt_parser import TxtParser

__all__ = [
    'BaseParser',
    'DocumentTree', 
    'DocumentNode',
    'MarkdownParser',
    'DocxParser',
    'TxtParser'
]
