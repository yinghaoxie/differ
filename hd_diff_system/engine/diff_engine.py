"""
HD-Diff Main Engine
Orchestrates the complete diff pipeline
"""
from typing import Dict, List, Tuple
from datetime import datetime

from core.models import (
    HDDiffResult,
    DocumentMeta,
    StructureDiff,
    ContentDiff,
    StructureNode,
    NodeStatus,
    ConfidenceLevel
)
from parser.base_parser import DocumentNode, DocumentTree
from engine.structure_matcher import StructureMatcher
from engine.content_comparator import ContentComparator


def convert_doc_node_to_structure_node(doc_node: DocumentNode, parent_path: str = "") -> StructureNode:
    """Convert DocumentNode from parser to StructureNode for engine"""
    # Build path
    if parent_path:
        path = f"{parent_path}/{doc_node.id}"
    else:
        path = f"/{doc_node.id}"
    
    # Convert children recursively
    children = []
    for child in doc_node.children:
        children.append(convert_doc_node_to_structure_node(child, path))
    
    return StructureNode(
        id=doc_node.id,
        title=doc_node.title,
        level=doc_node.level,
        path=path,
        old_path=f"/v1{path}",
        new_path=f"/v2{path}",
        old_order=0,  # Will be set by matcher
        new_order=0,
        number=doc_node.number,
        children=children,
        status=NodeStatus.MATCHED,
        confidence=ConfidenceLevel.HIGH
    )


def build_content_map(doc: DocumentTree) -> Dict[str, List[str]]:
    """Build content map from DocumentTree"""
    content_map = {}
    for node_id, node in doc.all_nodes.items():
        if node.blocks:
            content_map[node_id] = [block.get('text', '') for block in node.blocks]
        else:
            content_map[node_id] = []
    return content_map


class HDDiffEngine:
    """
    Main engine for HD-Diff system.
    Coordinates structure matching and content comparison.
    """
    
    def __init__(self):
        self.structure_matcher = StructureMatcher()
        self.content_comparator = ContentComparator()
    
    def compare_documents(self, old_doc: DocumentTree, new_doc: DocumentTree) -> HDDiffResult:
        """
        Compare two parsed documents and generate HD-Diff result.
        
        Args:
            old_doc: Parsed old document tree
            new_doc: Parsed new document tree
            
        Returns:
            HDDiffResult containing structure and content differences
        """
        # Convert DocumentNode to StructureNode
        old_tree = [convert_doc_node_to_structure_node(node) for node in old_doc.root_nodes]
        new_tree = [convert_doc_node_to_structure_node(node) for node in new_doc.root_nodes]
        
        # Build content maps
        old_content = build_content_map(old_doc)
        new_content = build_content_map(new_doc)
        
        return self.run(
            old_doc_id=old_doc.document_id,
            new_doc_id=new_doc.document_id,
            old_doc_name=old_doc.document_name,
            new_doc_name=new_doc.document_name,
            old_tree=old_tree,
            new_tree=new_tree,
            old_content_map=old_content,
            new_content_map=new_content
        )
    
    def run(
        self,
        old_doc_id: str,
        new_doc_id: str,
        old_doc_name: str,
        new_doc_name: str,
        old_tree: List[StructureNode],
        new_tree: List[StructureNode],
        old_content_map: Dict[str, List[str]],
        new_content_map: Dict[str, List[str]]
    ) -> HDDiffResult:
        """
        Execute the complete diff pipeline.
        
        Args:
            old_doc_id: ID of old document
            new_doc_id: ID of new document
            old_doc_name: Name of old document
            new_doc_name: Name of new document
            old_tree: Parsed structure tree of old document
            new_tree: Parsed structure tree of new document
            old_content_map: Map from node path to paragraphs (old doc)
            new_content_map: Map from node path to paragraphs (new doc)
        
        Returns:
            HDDiffResult containing structure and content differences
        """
        print("Starting HD-Diff engine...")
        
        # Step 1: Structure Matching
        print("Step 1: Matching document structures...")
        matched_old_tree, matched_new_tree = self.structure_matcher.match_trees(
            old_tree, new_tree
        )
        print(f"  - Matched {len(matched_new_tree)} root nodes")
        
        # Step 2: Content Comparison
        print("Step 2: Comparing content blocks...")
        content_blocks = self.content_comparator.generate_content_diff(
            matched_old_tree,
            matched_new_tree,
            old_content_map,
            new_content_map
        )
        print(f"  - Generated {len(content_blocks)} content blocks")
        
        # Step 3: Build Result
        print("Step 3: Building result object...")
        result = HDDiffResult(
            meta=DocumentMeta(
                old_doc_id=old_doc_id,
                new_doc_id=new_doc_id,
                old_name=old_doc_name,
                new_name=new_doc_name,
                engine_version="1.1",
                created_at=datetime.now()
            ),
            structure_diff=StructureDiff(root_nodes=matched_new_tree),
            content_diff=ContentDiff(blocks=content_blocks)
        )
        
        print(f"HD-Diff completed. Diff ID: {result.diff_id}")
        return result
    
    def get_statistics(self, result: HDDiffResult) -> dict:
        """Generate statistics from diff result"""
        stats = {
            'total_nodes': 0,
            'matched_nodes': 0,
            'inserted_nodes': 0,
            'deleted_nodes': 0,
            'moved_nodes': 0,
            'total_blocks': len(result.content_diff.blocks),
            'modified_blocks': 0,
            'high_confidence': 0,
            'medium_confidence': 0,
            'low_confidence': 0
        }
        
        def count_nodes(nodes: List[StructureNode]):
            for node in nodes:
                stats['total_nodes'] += 1
                
                if node.status.value == 'matched':
                    stats['matched_nodes'] += 1
                elif node.status.value == 'inserted':
                    stats['inserted_nodes'] += 1
                elif node.status.value == 'deleted':
                    stats['deleted_nodes'] += 1
                elif node.status.value == 'moved':
                    stats['moved_nodes'] += 1
                
                if node.confidence.value == 'high':
                    stats['high_confidence'] += 1
                elif node.confidence.value == 'medium':
                    stats['medium_confidence'] += 1
                else:
                    stats['low_confidence'] += 1
                
                if node.children:
                    count_nodes(node.children)
        
        count_nodes(result.structure_diff.root_nodes)
        
        # Count block modifications
        for block in result.content_diff.blocks:
            if block.status.value in ['modified', 'inserted', 'deleted']:
                stats['modified_blocks'] += 1
        
        return stats
