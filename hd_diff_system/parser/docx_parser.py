"""
Word (.docx) 文档解析器
使用 python-docx 库解析 Word 文档
"""

import os
from typing import List, Dict, Any
from docx import Document
from docx.oxml.ns import qn
from .base_parser import BaseParser, DocumentTree, DocumentNode


class DocxParser(BaseParser):
    """Word 文档解析器"""
    
    def __init__(self):
        super().__init__()
        self.supported_extensions = ['.docx']
    
    def supports(self, file_path: str) -> bool:
        """判断是否为 Word 文件"""
        ext = os.path.splitext(file_path)[1].lower()
        return ext in self.supported_extensions
    
    def parse(self, file_path: str) -> DocumentTree:
        """解析 Word 文档"""
        doc = Document(file_path)
        
        doc_name = os.path.basename(file_path)
        doc_id = f"docx_{os.path.splitext(doc_name)[0]}"
        
        tree = DocumentTree(
            document_id=doc_id,
            document_name=doc_name,
            version="1.0"
        )
        
        # 解析文档结构
        current_node: DocumentNode = None
        current_content: List[str] = []
        block_counter = 0
        
        for para in doc.paragraphs:
            text = para.text.strip()
            if not text:
                continue
            
            # 检测标题样式
            style_name = para.style.name if para.style else ""
            is_heading = style_name.startswith('Heading')
            
            # 尝试从样式获取层级
            level = 0
            if is_heading:
                try:
                    level = int(style_name.replace('Heading', '').strip())
                except:
                    level = 1
            
            # 如果没有样式，尝试从编号检测
            if level == 0:
                number, pure_title = self.extract_title_number(text)
                if number:
                    level = self.detect_heading_level(f"{number} {pure_title}")
            
            if level > 0:
                # 这是一个标题
                # 保存之前的节点内容
                if current_node and current_content:
                    self._add_content_blocks(current_node, current_content, block_counter)
                    block_counter += len(current_content)
                    current_content = []
                
                number, pure_title = self.extract_title_number(text)
                path = f"/{pure_title.replace(' ', '_')}"
                node_id = self.generate_node_id("node", path)
                
                current_node = DocumentNode(
                    id=node_id,
                    title=pure_title,
                    level=level,
                    number=number,
                    content=text
                )
                
                # 添加到树中
                if level == 1:
                    tree.root_nodes.append(current_node)
                else:
                    parent = self._find_parent_node(tree.root_nodes, level - 1)
                    if parent:
                        parent.children.append(current_node)
                    else:
                        tree.root_nodes.append(current_node)
            
            elif current_node:
                # 收集正文内容
                current_content.append(text)
        
        # 处理最后一个节点的内容
        if current_node and current_content:
            self._add_content_blocks(current_node, current_content, block_counter)
        
        # 构建索引
        tree.build_index()
        
        # 构建 content_map
        for node_id, node in tree.all_nodes.items():
            if node.blocks:
                tree.content_map[node_id] = node.blocks
        
        return tree
    
    def _find_parent_node(self, nodes: List[DocumentNode], target_level: int) -> DocumentNode:
        """查找指定层级的最后一个节点作为父节点"""
        last_node = None
        
        def traverse(node_list: List[DocumentNode]):
            nonlocal last_node
            for node in node_list:
                if node.level == target_level:
                    last_node = node
                traverse(node.children)
        
        traverse(nodes)
        return last_node
    
    def _add_content_blocks(self, node: DocumentNode, lines: List[str], start_idx: int):
        """将内容行转换为段落块"""
        paragraphs = []
        current_para: List[str] = []
        
        for line in lines:
            if line.strip() == '':
                if current_para:
                    paragraphs.append('\n'.join(current_para))
                    current_para = []
            else:
                current_para.append(line)
        
        if current_para:
            paragraphs.append('\n'.join(current_para))
        
        for i, para in enumerate(paragraphs):
            block_id = f"{node.id}_blk_{start_idx + i}"
            node.blocks.append({
                'id': block_id,
                'type': 'paragraph',
                'text': self.normalize_text(para),
                'position': start_idx + i
            })
        
        # 更新节点内容
        if not node.content:
            node.content = paragraphs[0] if paragraphs else ""
