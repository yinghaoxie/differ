"""
Markdown 文档解析器
支持标准 Markdown 语法解析
"""

import re
import os
from typing import List, Dict, Any
from .base_parser import BaseParser, DocumentTree, DocumentNode


class MarkdownParser(BaseParser):
    """Markdown 文档解析器"""
    
    def __init__(self):
        super().__init__()
        self.supported_extensions = ['.md', '.markdown']
    
    def supports(self, file_path: str) -> bool:
        """判断是否为 Markdown 文件"""
        ext = os.path.splitext(file_path)[1].lower()
        return ext in self.supported_extensions
    
    def parse(self, content: str, doc_name: str = "document.md") -> DocumentTree:
        """解析 Markdown 内容字符串"""
        doc_id = f"md_{os.path.splitext(doc_name)[0]}"
        
        tree = DocumentTree(
            document_id=doc_id,
            document_name=doc_name,
            version="1.0"
        )
        
        # 解析标题和正文
        lines = content.split('\n')
        current_node: DocumentNode = None
        current_content: List[str] = []
        block_counter = 0
        
        for line in lines:
            # 检测标题行
            heading_match = re.match(r'^(#{1,6})\s+(.+)$', line)
            
            if heading_match:
                # 保存之前的节点内容
                if current_node and current_content:
                    self._add_content_blocks(current_node, current_content, block_counter)
                    block_counter += len(current_content)
                    current_content = []
                
                # 创建新节点
                level = len(heading_match.group(1))
                title = heading_match.group(2).strip()
                number, pure_title = self.extract_title_number(title)
                
                path = f"/{pure_title.replace(' ', '_')}"
                node_id = self.generate_node_id("node", path)
                
                current_node = DocumentNode(
                    id=node_id,
                    title=pure_title,
                    level=level,
                    number=number,
                    content=title
                )
                
                # 添加到树中
                if level == 1:
                    tree.root_nodes.append(current_node)
                else:
                    # 查找父节点
                    parent = self._find_parent_node(tree.root_nodes, level - 1)
                    if parent:
                        parent.children.append(current_node)
                    else:
                        # 如果没有找到父节点，作为根节点
                        tree.root_nodes.append(current_node)
            
            elif current_node:
                # 收集正文内容
                if line.strip():
                    current_content.append(line)
        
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
