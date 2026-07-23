"""
纯文本文档解析器
作为备用解析方案
"""

import os
import re
from typing import List, Dict, Any
from .base_parser import BaseParser, DocumentTree, DocumentNode


class TxtParser(BaseParser):
    """纯文本解析器"""
    
    def __init__(self):
        super().__init__()
        self.supported_extensions = ['.txt']
    
    def supports(self, file_path: str) -> bool:
        """判断是否为文本文件"""
        ext = os.path.splitext(file_path)[1].lower()
        return ext in self.supported_extensions
    
    def parse(self, file_path: str) -> DocumentTree:
        """解析文本文件"""
        with open(file_path, 'r', encoding='utf-8') as f:
            content = f.read()
        
        doc_name = os.path.basename(file_path)
        doc_id = f"txt_{os.path.splitext(doc_name)[0]}"
        
        tree = DocumentTree(
            document_id=doc_id,
            document_name=doc_name,
            version="1.0"
        )
        
        # 简单解析：假设每段是一个章节
        lines = content.split('\n')
        current_node: DocumentNode = None
        current_content: List[str] = []
        block_counter = 0
        
        for line in lines:
            line = line.strip()
            if not line:
                continue
            
            # 检测可能的标题行 (以大写字母或数字开头)
            is_heading = bool(re.match(r'^[A-Z\d][、.．\s]', line)) or \
                        bool(re.match(r'^第 [一二三四五六七八九十\d]+[章条]', line))
            
            if is_heading and len(line) < 50:  # 标题通常较短
                # 保存之前的节点内容
                if current_node and current_content:
                    self._add_content_blocks(current_node, current_content, block_counter)
                    block_counter += len(current_content)
                    current_content = []
                
                number, pure_title = self.extract_title_number(line)
                level = self.detect_heading_level(line) if number else 1
                
                path = f"/{pure_title.replace(' ', '_')}"
                node_id = self.generate_node_id("node", path)
                
                current_node = DocumentNode(
                    id=node_id,
                    title=pure_title,
                    level=level,
                    number=number,
                    content=line
                )
                
                tree.root_nodes.append(current_node)
            
            elif current_node:
                current_content.append(line)
            else:
                # 文档开头的无标题内容
                current_content.append(line)
        
        # 处理最后一个节点
        if current_node and current_content:
            self._add_content_blocks(current_node, current_content, block_counter)
        elif current_content and not tree.root_nodes:
            # 整个文档没有标题，创建一个根节点
            root_node = DocumentNode(
                id="root_node",
                title=doc_name,
                level=0,
                content="\n".join(current_content[:3])  # 取前三行作为摘要
            )
            tree.root_nodes.append(root_node)
            self._add_content_blocks(root_node, current_content, 0)
        
        # 构建索引
        tree.build_index()
        
        # 构建 content_map
        for node_id, node in tree.all_nodes.items():
            if node.blocks:
                tree.content_map[node_id] = node.blocks
        
        return tree
    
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
