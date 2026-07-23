"""
HD-Diff Engine - Content Comparison Module
Implements paragraph-level alignment and character-level diff
"""
from typing import List, Dict, Optional
from difflib import SequenceMatcher

from core.models import (
    ContentBlock, 
    DiffSegment, 
    NodeStatus, 
    ConfidenceLevel,
    BlockType,
    StructureNode
)

class ContentComparator:
    """
    Compares content blocks between matched structure nodes.
    Supports paragraph alignment and character/word-level diff.
    """
    
    CONFIDENCE_THRESHOLDS = {
        'high': 0.80,
        'medium': 0.60
    }
    
    def __init__(self):
        pass
    
    def tokenize_chinese(self, text: str) -> List[str]:
        """
        Simple Chinese tokenization.
        In production, use jieba or similar library.
        Here we split by characters for simplicity.
        """
        # For now, treat each character as a token
        # Better: use word-level tokenization for Chinese
        return list(text)
    
    def compute_text_diff(self, old_text: str, new_text: str) -> List[DiffSegment]:
        """
        Compute character-level diff between two texts.
        Returns list of segments with keep/ins/del status.
        """
        if not old_text and not new_text:
            return []
        
        if not old_text:
            return [DiffSegment(type='ins', text=new_text)]
        
        if not new_text:
            return [DiffSegment(type='del', text=old_text)]
        
        # Use SequenceMatcher for diff
        matcher = SequenceMatcher(None, old_text, new_text)
        segments = []
        
        for op, i1, i2, j1, j2 in matcher.get_opcodes():
            if op == 'equal':
                segments.append(DiffSegment(type='keep', text=old_text[i1:i2]))
            elif op == 'insert':
                segments.append(DiffSegment(type='ins', text=new_text[j1:j2]))
            elif op == 'delete':
                segments.append(DiffSegment(type='del', text=old_text[i1:i2]))
            elif op == 'replace':
                # Treat replace as delete + insert
                segments.append(DiffSegment(type='del', text=old_text[i1:i2]))
                segments.append(DiffSegment(type='ins', text=new_text[j1:j2]))
        
        return segments
    
    def calculate_block_similarity(self, old_text: str, new_text: str) -> float:
        """Calculate similarity between two text blocks"""
        if not old_text and not new_text:
            return 1.0
        
        if not old_text or not new_text:
            return 0.0
        
        return SequenceMatcher(None, old_text, new_text).ratio()
    
    def get_confidence_level(self, score: float) -> ConfidenceLevel:
        """Convert numeric score to confidence level"""
        if score >= self.CONFIDENCE_THRESHOLDS['high']:
            return ConfidenceLevel.HIGH
        elif score >= self.CONFIDENCE_THRESHOLDS['medium']:
            return ConfidenceLevel.MEDIUM
        else:
            return ConfidenceLevel.LOW
    
    def align_paragraphs(
        self, 
        old_paragraphs: List[str], 
        new_paragraphs: List[str]
    ) -> List[tuple]:
        """
        Align paragraphs from old and new versions.
        Returns list of (old_idx, new_idx) pairs.
        None indicates insertion or deletion.
        """
        if not old_paragraphs and not new_paragraphs:
            return []
        
        if not old_paragraphs:
            return [(None, i) for i in range(len(new_paragraphs))]
        
        if not new_paragraphs:
            return [(i, None) for i in range(len(old_paragraphs))]
        
        # Simple alignment using LCS approach
        # In production, use more sophisticated algorithms
        alignments = []
        old_idx = 0
        new_idx = 0
        
        while old_idx < len(old_paragraphs) and new_idx < len(new_paragraphs):
            old_p = old_paragraphs[old_idx]
            new_p = new_paragraphs[new_idx]
            
            similarity = self.calculate_block_similarity(old_p, new_p)
            
            if similarity > 0.5:
                # Considered a match
                alignments.append((old_idx, new_idx))
                old_idx += 1
                new_idx += 1
            else:
                # Check next paragraph for better match
                if old_idx + 1 < len(old_paragraphs):
                    next_old = old_paragraphs[old_idx + 1]
                    next_sim = self.calculate_block_similarity(next_old, new_p)
                    
                    if next_sim > similarity:
                        # Current old is deleted
                        alignments.append((old_idx, None))
                        old_idx += 1
                        continue
                
                if new_idx + 1 < len(new_paragraphs):
                    next_new = new_paragraphs[new_idx + 1]
                    next_sim = self.calculate_block_similarity(old_p, next_new)
                    
                    if next_sim > similarity:
                        # Current new is inserted
                        alignments.append((None, new_idx))
                        new_idx += 1
                        continue
                
                # No better match found, treat as modification
                alignments.append((old_idx, new_idx))
                old_idx += 1
                new_idx += 1
        
        # Handle remaining paragraphs
        while old_idx < len(old_paragraphs):
            alignments.append((old_idx, None))
            old_idx += 1
        
        while new_idx < len(new_paragraphs):
            alignments.append((None, new_idx))
            new_idx += 1
        
        return alignments
    
    def compare_blocks(
        self,
        structure_node: StructureNode,
        old_paragraphs: List[str],
        new_paragraphs: List[str]
    ) -> List[ContentBlock]:
        """
        Compare paragraphs within a structure node.
        Returns list of ContentBlock with diff information.
        """
        alignments = self.align_paragraphs(old_paragraphs, new_paragraphs)
        blocks = []
        
        for old_idx, new_idx in alignments:
            old_text = old_paragraphs[old_idx] if old_idx is not None else None
            new_text = new_paragraphs[new_idx] if new_idx is not None else None
            
            # Determine block status
            if old_idx is None:
                status = NodeStatus.INSERTED
                diff_segments = [DiffSegment(type='ins', text=new_text)]
                similarity = 0.0
            elif new_idx is None:
                status = NodeStatus.DELETED
                diff_segments = [DiffSegment(type='del', text=old_text)]
                similarity = 0.0
            elif old_text == new_text:
                status = NodeStatus.MATCHED
                diff_segments = [DiffSegment(type='keep', text=old_text)]
                similarity = 1.0
            else:
                status = NodeStatus.MODIFIED if hasattr(NodeStatus, 'MODIFIED') else NodeStatus.MATCHED
                diff_segments = self.compute_text_diff(old_text, new_text)
                similarity = self.calculate_block_similarity(old_text, new_text)
            
            # Create context (previous and next paragraphs)
            context = {}
            if old_idx is not None and old_idx > 0:
                context['prev'] = f"上一段：{old_paragraphs[old_idx - 1][:30]}..."
            if new_idx is not None and new_idx < len(new_paragraphs) - 1:
                context['next'] = f"下一段：{new_paragraphs[new_idx + 1][:30]}..."
            
            block = ContentBlock(
                structure_id=structure_node.id,
                block_type=BlockType.PARAGRAPH,
                status=status,
                confidence=self.get_confidence_level(similarity),
                old_text=old_text,
                new_text=new_text,
                diff_segments=diff_segments,
                context=context if context else None
            )
            
            blocks.append(block)
        
        return blocks
    
    def generate_content_diff(
        self,
        old_tree: List[StructureNode],
        new_tree: List[StructureNode],
        old_content_map: Dict[str, List[str]],
        new_content_map: Dict[str, List[str]]
    ) -> List[ContentBlock]:
        """
        Generate content differences for all matched nodes.
        
        Args:
            old_tree: Old document structure tree
            new_tree: New document structure tree
            old_content_map: Map from OLD node path to list of paragraphs
            new_content_map: Map from NEW node path to list of paragraphs
        
        Returns:
            List of ContentBlock objects
        """
        all_blocks = []
        
        # Build a map from matched pairs
        def collect_matched_pairs(old_nodes: List[StructureNode], new_nodes: List[StructureNode]):
            pairs = []
            for old_node in old_nodes:
                if old_node.match_record and old_node.match_record.new_ref:
                    # Find corresponding new node
                    for new_node in new_nodes:
                        if (new_node.new_path or new_node.path) == old_node.match_record.new_ref:
                            pairs.append((old_node, new_node))
                            break
                # Recurse into children
                if old_node.children and new_node.children:
                    pairs.extend(collect_matched_pairs(old_node.children, new_node.children))
            return pairs
        
        # Collect all matched node pairs
        matched_pairs = collect_matched_pairs(old_tree, new_tree)
        
        for old_node, new_node in matched_pairs:
            # Get content using the correct paths
            old_key = old_node.old_path or old_node.path
            new_key = new_node.new_path or new_node.path
            
            old_paras = old_content_map.get(old_key, [])
            new_paras = new_content_map.get(new_key, [])
            
            # Compare paragraphs
            blocks = self.compare_blocks(new_node, old_paras, new_paras)
            all_blocks.extend(blocks)
        
        return all_blocks
