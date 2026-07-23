"""
HD-Diff Engine - Structure Matching Algorithm
Implements weighted similarity scoring and hierarchical matching
"""
from typing import List, Dict, Tuple, Optional
from difflib import SequenceMatcher
import re

from core.models import StructureNode, NodeStatus, ConfidenceLevel, MatchRecord

class StructureMatcher:
    """
    Matches structure nodes between old and new document trees.
    Uses weighted scoring: title(0.3), number(0.2), content(0.2), 
    hierarchy(0.15), children(0.1), order(0.05)
    """
    
    WEIGHTS = {
        'title': 0.30,
        'number': 0.20,
        'content': 0.20,
        'hierarchy': 0.15,
        'children': 0.10,
        'order': 0.05
    }
    
    THRESHOLDS = {
        'high': 0.85,
        'medium': 0.65
    }
    
    def __init__(self):
        self.old_nodes_map: Dict[str, StructureNode] = {}
        self.new_nodes_map: Dict[str, StructureNode] = {}
    
    def flatten_tree(self, nodes: List[StructureNode]) -> Dict[str, StructureNode]:
        """Flatten a tree into a dict keyed by path"""
        result = {}
        for node in nodes:
            result[node.path] = node
            if node.children:
                result.update(self.flatten_tree(node.children))
        return result
    
    def calculate_title_similarity(self, title1: str, title2: str) -> float:
        """Calculate similarity between two titles using sequence matching"""
        # Normalize: remove extra spaces, lowercase
        t1 = re.sub(r'\s+', ' ', title1.strip()).lower()
        t2 = re.sub(r'\s+', ' ', title2.strip()).lower()
        
        if t1 == t2:
            return 1.0
        
        return SequenceMatcher(None, t1, t2).ratio()
    
    def calculate_number_similarity(self, node1: StructureNode, node2: StructureNode) -> float:
        """Calculate similarity based on chapter/section numbers"""
        # Extract numbers from paths
        def extract_numbers(path: str) -> List[str]:
            return re.findall(r'\d+', path)
        
        nums1 = extract_numbers(node1.old_path or node1.path)
        nums2 = extract_numbers(node2.new_path or node2.path)
        
        if nums1 == nums2:
            return 1.0
        
        if not nums1 or not nums2:
            return 0.0
        
        # Check prefix match (e.g., 1.1 matches 1.1.x)
        min_len = min(len(nums1), len(nums2))
        matching = sum(1 for i in range(min_len) if nums1[i] == nums2[i])
        
        return matching / max(len(nums1), len(nums2))
    
    def calculate_content_similarity(self, node1: StructureNode, node2: StructureNode) -> float:
        """
        Calculate content fingerprint similarity.
        In production, this would use SimHash or MinHash on paragraph content.
        Here we use a simplified approach.
        """
        # Placeholder: In real implementation, compare aggregated paragraph text
        # For now, return a moderate score to allow other factors to dominate
        return 0.75
    
    def calculate_hierarchy_similarity(self, node1: StructureNode, node2: StructureNode) -> float:
        """Check if parent nodes match and levels are consistent"""
        if node1.level != node2.level:
            return 0.5  # Partial credit for same level
        
        # Check if parents would match (simplified)
        parent1 = node1.old_path.rsplit('/', 1)[0] if '/' in (node1.old_path or '') else ''
        parent2 = node2.new_path.rsplit('/', 1)[0] if '/' in (node2.new_path or '') else ''
        
        if parent1 and parent2:
            # Would need to check if parents are matched - simplified here
            return 0.8
        
        return 0.6
    
    def calculate_children_similarity(self, node1: StructureNode, node2: StructureNode) -> float:
        """Compare children structure (titles count and names)"""
        children1 = node1.children
        children2 = node2.children
        
        if not children1 and not children2:
            return 1.0
        
        if not children1 or not children2:
            return 0.3
        
        # Compare children titles
        titles1 = {c.title.lower() for c in children1}
        titles2 = {c.title.lower() for c in children2}
        
        intersection = titles1 & titles2
        union = titles1 | titles2
        
        if not union:
            return 1.0
        
        return len(intersection) / len(union)
    
    def calculate_order_similarity(self, node1: StructureNode, node2: StructureNode) -> float:
        """Check if position in sibling order is similar"""
        if node1.old_order is None or node2.new_order is None:
            return 0.5
        
        # Normalize by expected sibling count (simplified)
        diff = abs(node1.old_order - node2.new_order)
        
        if diff == 0:
            return 1.0
        elif diff <= 1:
            return 0.8
        elif diff <= 2:
            return 0.5
        else:
            return 0.2
    
    def calculate_overall_score(self, node1: StructureNode, node2: StructureNode) -> Tuple[float, Dict[str, float]]:
        """Calculate weighted overall match score"""
        scores = {
            'title': self.calculate_title_similarity(node1.title, node2.title),
            'number': self.calculate_number_similarity(node1, node2),
            'content': self.calculate_content_similarity(node1, node2),
            'hierarchy': self.calculate_hierarchy_similarity(node1, node2),
            'children': self.calculate_children_similarity(node1, node2),
            'order': self.calculate_order_similarity(node1, node2)
        }
        
        overall = sum(scores[k] * self.WEIGHTS[k] for k in scores.keys())
        
        return overall, scores
    
    def get_confidence_level(self, score: float) -> ConfidenceLevel:
        """Convert numeric score to confidence level"""
        if score >= self.THRESHOLDS['high']:
            return ConfidenceLevel.HIGH
        elif score >= self.THRESHOLDS['medium']:
            return ConfidenceLevel.MEDIUM
        else:
            return ConfidenceLevel.LOW
    
    def generate_match_reason(self, scores: Dict[str, float], overall: float) -> str:
        """Generate human-readable match reason"""
        reasons = []
        
        if scores['title'] >= 0.9:
            reasons.append("标题高度相似")
        elif scores['title'] >= 0.7:
            reasons.append("标题相似")
        
        if scores['number'] >= 0.9:
            reasons.append("编号一致")
        elif scores['number'] >= 0.7:
            reasons.append("编号部分匹配")
        
        if scores['content'] >= 0.8:
            reasons.append("正文指纹接近")
        
        if scores['hierarchy'] >= 0.8:
            reasons.append("层级结构一致")
        
        if scores['order'] < 0.5:
            reasons.append("位置发生移动")
        
        if not reasons:
            reasons.append("基于综合特征模糊匹配")
        
        return "，".join(reasons) + f"，置信度{overall:.2f}"
    
    def find_best_match(self, old_node: StructureNode, candidates: List[StructureNode]) -> Optional[Tuple[StructureNode, float, Dict[str, float]]]:
        """Find the best matching node from candidates"""
        if not candidates:
            return None
        
        best_match = None
        best_score = 0.0
        best_scores_detail = {}
        
        for candidate in candidates:
            score, scores_detail = self.calculate_overall_score(old_node, candidate)
            
            if score > best_score:
                best_score = score
                best_match = candidate
                best_scores_detail = scores_detail
        
        if best_score < self.THRESHOLDS['medium']:
            return None  # No acceptable match
        
        return (best_match, best_score, best_scores_detail)
    
    def match_trees(self, old_root: List[StructureNode], new_root: List[StructureNode]) -> Tuple[List[StructureNode], List[StructureNode]]:
        """
        Main matching algorithm.
        Returns matched old nodes and matched new nodes with updated status.
        """
        self.old_nodes_map = self.flatten_tree(old_root)
        self.new_nodes_map = self.flatten_tree(new_root)
        
        matched_old_paths = set()
        matched_new_paths = set()
        
        # First pass: Direct matching by path
        for old_path, old_node in self.old_nodes_map.items():
            if old_path in self.new_nodes_map:
                new_node = self.new_nodes_map[old_path]
                
                score, scores_detail = self.calculate_overall_score(old_node, new_node)
                confidence = self.get_confidence_level(score)
                reason = self.generate_match_reason(scores_detail, score)
                
                old_node.status = NodeStatus.MATCHED
                old_node.confidence = confidence
                old_node.match_record = MatchRecord(
                    old_ref=old_node.old_path or old_node.path,
                    new_ref=new_node.new_path or new_node.path,
                    score=score,
                    reason=reason
                )
                
                new_node.status = NodeStatus.MATCHED
                new_node.confidence = confidence
                
                matched_old_paths.add(old_path)
                matched_new_paths.add(new_node.path)
        
        # Second pass: Fuzzy matching for unmatched nodes
        unmatched_old = [n for n in self.old_nodes_map.values() if n.path not in matched_old_paths]
        unmatched_new = [n for n in self.new_nodes_map.values() if n.path not in matched_new_paths]
        
        for old_node in unmatched_old:
            result = self.find_best_match(old_node, unmatched_new)
            
            if result:
                new_node, score, scores_detail = result
                confidence = self.get_confidence_level(score)
                reason = self.generate_match_reason(scores_detail, score)
                
                # Check if it's a move (same content, different path)
                if old_node.title == new_node.title and old_node.path != new_node.path:
                    old_node.status = NodeStatus.MOVED
                    old_node.change_types.append('moved')
                else:
                    old_node.status = NodeStatus.MATCHED
                
                old_node.confidence = confidence
                old_node.match_record = MatchRecord(
                    old_ref=old_node.old_path or old_node.path,
                    new_ref=new_node.new_path or new_node.path,
                    score=score,
                    reason=reason,
                    candidates=[]  # Could populate with other candidates
                )
                
                new_node.status = old_node.status
                new_node.confidence = confidence
                
                matched_old_paths.add(old_node.path)
                matched_new_paths.add(new_node.path)
        
        # Third pass: Try to match remaining unmatched nodes with lower threshold
        # This handles cases like chapter renumbering where title is similar but path changed
        remaining_old = [n for n in self.old_nodes_map.values() if n.path not in matched_old_paths]
        remaining_new = [n for n in self.new_nodes_map.values() if n.path not in matched_new_paths]
        
        for old_node in remaining_old:
            best_match = None
            best_score = 0.5  # Lower threshold for renumbering detection
            best_scores_detail = {}
            
            for new_node in remaining_new:
                # Check if titles are very similar (likely renumbering)
                title_sim = self.calculate_title_similarity(old_node.title, new_node.title)
                if title_sim > 0.7:  # High title similarity suggests renumbering
                    score, scores_detail = self.calculate_overall_score(old_node, new_node)
                    # Boost score for high title similarity
                    boosted_score = max(score, title_sim * 0.9)
                    
                    if boosted_score > best_score:
                        best_score = boosted_score
                        best_match = new_node
                        best_scores_detail = scores_detail
            
            if best_match:
                new_node = best_match
                confidence = self.get_confidence_level(best_score)
                reason = self.generate_match_reason(best_scores_detail, best_score) + "（章节重新编号）"
                
                old_node.status = NodeStatus.MOVED
                old_node.change_types.append('renamed')
                old_node.confidence = confidence
                old_node.match_record = MatchRecord(
                    old_ref=old_node.old_path or old_node.path,
                    new_ref=new_node.new_path or new_node.path,
                    score=best_score,
                    reason=reason
                )
                
                new_node.status = NodeStatus.MOVED
                new_node.confidence = confidence
                
                matched_old_paths.add(old_node.path)
                matched_new_paths.add(new_node.path)
        
        # Mark remaining unmatched nodes
        for old_node in self.old_nodes_map.values():
            if old_node.path not in matched_old_paths:
                old_node.status = NodeStatus.DELETED
                old_node.confidence = ConfidenceLevel.HIGH
        
        for new_node in self.new_nodes_map.values():
            if new_node.path not in matched_new_paths:
                new_node.status = NodeStatus.INSERTED
                new_node.confidence = ConfidenceLevel.HIGH
        
        return old_root, new_root
