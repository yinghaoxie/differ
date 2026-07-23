"""
Test Suite for HD-Diff Engine
Tests structure matching and content comparison algorithms
"""
import sys
import os

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.models import StructureNode, NodeStatus, ConfidenceLevel
from engine.diff_engine import HDDiffEngine


def create_test_trees():
    """Create sample document trees for testing"""
    
    # Old document structure
    old_root = [
        StructureNode(
            title="第一章 项目概述",
            level=1,
            path="/chap1",
            old_path="/v1/chap1",
            new_path="/v2/chap1",
            old_order=0,
            new_order=0,
            children=[
                StructureNode(
                    title="1.1 建设目标",
                    level=2,
                    path="/chap1/section1",
                    old_path="/v1/chap1/s1",
                    new_path="/v2/chap1/s1",
                    old_order=0,
                    new_order=0
                ),
                StructureNode(
                    title="1.2 技术架构",
                    level=2,
                    path="/chap1/section2",
                    old_path="/v1/chap1/s2",
                    new_path="/v2/chap1/s2",
                    old_order=1,
                    new_order=1
                )
            ]
        ),
        StructureNode(
            title="第二章 需求分析",
            level=1,
            path="/chap2",
            old_path="/v1/chap2",
            new_path="/v2/chap2",
            old_order=1,
            new_order=1,
            children=[
                StructureNode(
                    title="2.1 功能需求",
                    level=2,
                    path="/chap2/section1",
                    old_path="/v1/chap2/s1",
                    new_path="/v2/chap2/s1",
                    old_order=0,
                    new_order=0
                )
            ]
        )
    ]
    
    # New document structure (with some changes)
    new_root = [
        StructureNode(
            title="第一章 项目概述",
            level=1,
            path="/chap1",
            old_path="/v1/chap1",
            new_path="/v2/chap1",
            old_order=0,
            new_order=0,
            children=[
                StructureNode(
                    title="1.1 建设目标",
                    level=2,
                    path="/chap1/section1",
                    old_path="/v1/chap1/s1",
                    new_path="/v2/chap1/s1",
                    old_order=0,
                    new_order=0
                ),
                StructureNode(
                    title="1.2 系统架构设计",  # Title changed
                    level=2,
                    path="/chap1/section2",
                    old_path="/v1/chap1/s2",
                    new_path="/v2/chap1/s2",
                    old_order=1,
                    new_order=1
                ),
                StructureNode(
                    title="1.3 部署方案",  # New section
                    level=2,
                    path="/chap1/section3",
                    old_path=None,
                    new_path="/v2/chap1/s3",
                    old_order=None,
                    new_order=2
                )
            ]
        ),
        StructureNode(
            title="第三章 需求分析",  # Chapter number changed
            level=1,
            path="/chap3",
            old_path="/v1/chap2",
            new_path="/v2/chap3",
            old_order=1,
            new_order=2,
            children=[
                StructureNode(
                    title="3.1 功能需求",
                    level=2,
                    path="/chap3/section1",
                    old_path="/v1/chap2/s1",
                    new_path="/v2/chap3/s1",
                    old_order=0,
                    new_order=0
                )
            ]
        )
    ]
    
    return old_root, new_root


def create_test_content():
    """Create sample content maps for testing"""
    
    old_content = {
        "/v1/chap1": ["本项目旨在构建一个高效的文档管理系统。"],
        "/v1/chap1/s1": ["实现文档的数字化管理。", "提高办公效率。"],
        "/v1/chap1/s2": ["采用微服务架构。", "支持高并发访问。"],
        "/v1/chap2": ["详细分析用户需求。"],
        "/v1/chap2/s1": ["用户登录功能。", "文档上传功能。"]
    }
    
    new_content = {
        "/v2/chap1": ["本项目旨在构建一个智能高效的文档管理系统。"],  # Modified
        "/v2/chap1/s1": ["实现文档的数字化管理。", "提高办公效率。"],  # Unchanged
        "/v2/chap1/s2": ["采用云原生微服务架构。", "支持高并发访问。", "保证系统稳定性。"],  # Modified
        "/v2/chap1/s3": ["部署在 Kubernetes 集群上。"],  # New
        "/v2/chap3": ["详细分析用户需求。"],
        "/v2/chap3/s1": ["用户登录功能。", "文档上传功能。", "文档下载功能。"]  # Modified
    }
    
    return old_content, new_content


def test_structure_matching():
    """Test structure matching algorithm"""
    print("\n" + "="*60)
    print("TEST 1: Structure Matching")
    print("="*60)
    
    old_tree, new_tree = create_test_trees()
    
    from engine.structure_matcher import StructureMatcher
    
    matcher = StructureMatcher()
    matched_old, matched_new = matcher.match_trees(old_tree, new_tree)
    
    # Check results
    print("\nStructure Match Results:")
    for node in matched_new:
        print(f"\n{node.title}")
        print(f"  Status: {node.status.value}")
        print(f"  Confidence: {node.confidence.value}")
        if node.match_record:
            print(f"  Reason: {node.match_record.reason}")
        
        for child in node.children:
            print(f"  └─ {child.title}")
            print(f"      Status: {child.status.value}")
            print(f"      Confidence: {child.confidence.value}")
            if child.match_record:
                print(f"      Reason: {child.match_record.reason}")
    
    # Assertions
    assert len(matched_new) == 2, "Should have 2 root nodes"
    
    # Check that moved chapter is detected
    chap3 = matched_new[1]
    assert chap3.status == NodeStatus.MATCHED or chap3.status == NodeStatus.MOVED
    
    print("\n✓ Structure matching test passed!")
    return True


def test_content_comparison():
    """Test content comparison algorithm"""
    print("\n" + "="*60)
    print("TEST 2: Content Comparison")
    print("="*60)
    
    old_tree, new_tree = create_test_trees()
    old_content, new_content = create_test_content()
    
    # First match structures
    from engine.structure_matcher import StructureMatcher
    matcher = StructureMatcher()
    _, matched_new = matcher.match_trees(old_tree, new_tree)
    
    # Then compare content
    from engine.content_comparator import ContentComparator
    comparator = ContentComparator()
    
    blocks = comparator.generate_content_diff(
        old_tree, matched_new, old_content, new_content
    )
    
    print(f"\nGenerated {len(blocks)} content blocks:")
    for i, block in enumerate(blocks[:5], 1):  # Show first 5 blocks
        print(f"\nBlock {i}:")
        print(f"  Structure ID: {block.structure_id}")
        print(f"  Status: {block.status.value}")
        print(f"  Confidence: {block.confidence.value}")
        if block.old_text:
            print(f"  Old: {block.old_text[:50]}...")
        if block.new_text:
            print(f"  New: {block.new_text[:50]}...")
        if block.diff_segments:
            print(f"  Diff segments: {len(block.diff_segments)}")
            for seg in block.diff_segments[:3]:
                print(f"    [{seg.type}] {seg.text[:30]}")
    
    assert len(blocks) > 0, "Should generate content blocks"
    
    print("\n✓ Content comparison test passed!")
    return True


def test_full_pipeline():
    """Test complete diff pipeline"""
    print("\n" + "="*60)
    print("TEST 3: Full HD-Diff Pipeline")
    print("="*60)
    
    old_tree, new_tree = create_test_trees()
    old_content, new_content = create_test_content()
    
    engine = HDDiffEngine()
    
    result = engine.run(
        old_doc_id="doc_v1",
        new_doc_id="doc_v2",
        old_doc_name="技术规范书_v1.docx",
        new_doc_name="技术规范书_v2.docx",
        old_tree=old_tree,
        new_tree=new_tree,
        old_content_map=old_content,
        new_content_map=new_content
    )
    
    # Get statistics
    stats = engine.get_statistics(result)
    
    print("\nDiff Statistics:")
    print(f"  Total nodes: {stats['total_nodes']}")
    print(f"  Matched nodes: {stats['matched_nodes']}")
    print(f"  Inserted nodes: {stats['inserted_nodes']}")
    print(f"  Deleted nodes: {stats['deleted_nodes']}")
    print(f"  Moved nodes: {stats['moved_nodes']}")
    print(f"  Total blocks: {stats['total_blocks']}")
    print(f"  Modified blocks: {stats['modified_blocks']}")
    print(f"  High confidence: {stats['high_confidence']}")
    print(f"  Medium confidence: {stats['medium_confidence']}")
    print(f"  Low confidence: {stats['low_confidence']}")
    
    # Verify result structure
    assert result.diff_id is not None
    assert result.meta.old_doc_id == "doc_v1"
    assert result.meta.new_doc_id == "doc_v2"
    assert len(result.structure_diff.root_nodes) > 0
    assert len(result.content_diff.blocks) > 0
    
    print("\n✓ Full pipeline test passed!")
    print(f"\nDiff ID: {result.diff_id}")
    
    return True


def main():
    """Run all tests"""
    print("\n" + "="*60)
    print("HD-DIFF ENGINE TEST SUITE")
    print("="*60)
    
    tests = [
        ("Structure Matching", test_structure_matching),
        ("Content Comparison", test_content_comparison),
        ("Full Pipeline", test_full_pipeline)
    ]
    
    passed = 0
    failed = 0
    
    for test_name, test_func in tests:
        try:
            if test_func():
                passed += 1
        except Exception as e:
            print(f"\n✗ {test_name} FAILED: {str(e)}")
            import traceback
            traceback.print_exc()
            failed += 1
    
    print("\n" + "="*60)
    print(f"TEST RESULTS: {passed} passed, {failed} failed")
    print("="*60 + "\n")
    
    return failed == 0


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
