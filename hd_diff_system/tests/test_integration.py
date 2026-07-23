"""
HD-Diff Integration Tests
End-to-end tests for the complete system.
"""
import pytest
import time
from pathlib import Path

from engine.diff_engine import HDDiffEngine
from parser.markdown_parser import MarkdownParser
from parser.txt_parser import TxtParser
from api.database import (
    save_task, update_task_status, save_result, 
    get_task, get_result, save_override, get_overrides
)
from api.correction_service import apply_manual_override, get_correction_history
from engine.table_diff import compute_table_diff

class TestIntegration:
    """Integration tests for HD-Diff system."""
    
    def test_end_to_end_flow(self):
        """Test complete flow: parse -> diff -> save -> retrieve."""
        # Create test documents
        old_doc = """# 第一章 引言
这是引言内容。

## 1.1 背景
项目背景说明。

## 1.2 目标
项目目标描述。
"""
        
        new_doc = """# 第一章 引言
这是更新后的引言内容。

## 1.2 目标
项目目标进行了修改。

## 1.3 范围
新增的范围说明。
"""
        
        # Parse documents
        parser = MarkdownParser()
        old_tree = parser.parse(old_doc, "old.md")
        new_tree = parser.parse(new_doc, "new.md")
        
        assert old_tree is not None
        assert new_tree is not None
        
        # Run diff engine
        engine = HDDiffEngine()
        result = engine.compare_documents(old_tree, new_tree)
        
        assert result is not None
        # Convert HDDiffResult object to dict
        result_dict = result.to_json()
        assert 'structure_diff' in result_dict
        assert 'content_diff' in result_dict
        
        # Save to database
        task_id = "test_e2e_001"
        save_task(task_id, "old.md", "new.md", "processing")
        save_result(
            task_id=task_id,
            structure_diff=result_dict['structure_diff'],
            content_diff=result_dict['content_diff'],
            full_xml="<xml>test</xml>",
            stats=result_dict.get('meta', {}).get('statistics', {})
        )
        update_task_status(task_id, "completed", 100)
        
        # Retrieve from database
        task = get_task(task_id)
        assert task is not None
        assert task['status'] == 'completed'
        
        db_result = get_result(task_id)
        assert db_result is not None
        assert 'structure_diff_json' in db_result
        
        print("✓ End-to-end flow test passed!")
    
    def test_move_detection(self):
        """Test that chapter moves are correctly detected."""
        old_doc = """# 报告

## 1. 第一部分
内容 A

## 2. 第二部分
内容 B
"""
        
        new_doc = """# 报告

## 2. 第二部分
内容 B - 已修改

## 1. 第一部分
内容 A
"""
        
        parser = MarkdownParser()
        old_tree = parser.parse(old_doc, "old.md")
        new_tree = parser.parse(new_doc, "new.md")
        
        engine = HDDiffEngine()
        result = engine.compare_documents(old_tree, new_tree)
        
        # Check that sections are marked as moved, not deleted+inserted
        result_json = result.to_json()
        structure = result_json['structure_diff']
        moved_count = 0
        
        def count_moved(nodes):
            nonlocal moved_count
            for node in nodes:
                if node.get('status') == 'moved':
                    moved_count += 1
                if 'children' in node and node['children']:
                    count_moved(node['children'])
        
        count_moved(structure.get('nodes', []))
        
        # At least one section should be marked as moved
        assert moved_count >= 1, f"Expected at least 1 moved section, got {moved_count}"
        print(f"✓ Move detection test passed! Detected {moved_count} moved sections.")
    
    def test_manual_override(self):
        """Test manual override workflow."""
        task_id = "test_override_001"
        
        # Save a task
        save_task(task_id, "doc_v1.md", "doc_v2.md", "completed")
        
        # Apply manual override
        result = apply_manual_override(
            task_id=task_id,
            node_id="node_001",
            action="manual-match",
            old_ref="/v1/chap1",
            new_ref="/v2/chap2",
            reason="业务确认章节已移动",
            operator="test_user"
        )
        
        assert result['success'] is True
        assert 'override_id' in result
        
        # Verify override was saved
        history = get_correction_history(task_id)
        assert len(history) > 0
        assert history[0]['node_id'] == 'node_001'
        assert history[0]['action'] == 'manual-match'
        
        print("✓ Manual override test passed!")
    
    def test_table_diff(self):
        """Test table difference computation."""
        old_table = """| 项目 | 数量 | 单价 |
| --- | --- | --- |
| CPU | 4 | 1000 |
| 内存 | 8 | 500 |
| 硬盘 | 2 | 800 |"""
        
        new_table = """| 项目 | 数量 | 单价 |
| --- | --- | --- |
| CPU | 8 | 1200 |
| 内存 | 16 | 600 |
| 显卡 | 1 | 2000 |"""
        
        result = compute_table_diff(old_table, new_table)
        
        assert result['status'] == 'modified'
        assert result['stats']['modified'] > 0  # CPU and 内存 modified
        assert result['stats']['deleted'] == 1   # 硬盘 deleted
        assert result['stats']['inserted'] == 1  # 显卡 inserted
        
        # Check specific row changes
        rows = result['rows']
        cpu_row = next((r for r in rows if r['old_row'] and r['old_row'][0] == 'CPU'), None)
        assert cpu_row is not None
        assert cpu_row['status'] == 'modified'
        
        print("✓ Table diff test passed!")
    
    def test_confidence_scoring(self):
        """Test confidence scoring for matches."""
        old_doc = """# 技术规格

## 1.1 系统架构
详细说明...
"""
        
        new_doc = """# 技术规范

## 1.1 系统架构设计
详细内容...
"""
        
        parser = MarkdownParser()
        old_tree = parser.parse(old_doc, "old.md")
        new_tree = parser.parse(new_doc, "new.md")
        
        engine = HDDiffEngine()
        result = engine.compare_documents(old_tree, new_tree)
        
        # Check that confidence levels are assigned
        def check_confidence(nodes):
            for node in nodes:
                assert 'confidence' in node
                assert node['confidence'] in ['high', 'medium', 'low']
                if 'children' in node and node['children']:
                    check_confidence(node['children'])
        
        check_confidence(result.to_json()['structure_diff'].get('nodes', []))
        print("✓ Confidence scoring test passed!")
    
    def test_large_document_performance(self):
        """Test performance with larger document."""
        # Generate large document
        old_sections = []
        new_sections = []
        
        for i in range(50):
            old_sections.append(f"## {i+1}. 第{i+1}节\n这是第{i+1}节的内容。\n")
            if i % 5 == 0:
                # Modify some sections
                new_sections.append(f"## {i+1}. 第{i+1}节 (修订版)\n这是更新后的第{i+1}节内容。\n")
            else:
                new_sections.append(f"## {i+1}. 第{i+1}节\n这是第{i+1}节的内容。\n")
        
        old_doc = "# 大型文档\n\n" + "\n".join(old_sections)
        new_doc = "# 大型文档\n\n" + "\n".join(new_sections)
        
        parser = MarkdownParser()
        old_tree = parser.parse(old_doc, "large_old.md")
        new_tree = parser.parse(new_doc, "large_new.md")
        
        engine = HDDiffEngine()
        
        start_time = time.time()
        result = engine.compare_documents(old_tree, new_tree)
        elapsed = time.time() - start_time
        
        # Should complete within reasonable time (< 5 seconds for 50 sections)
        assert elapsed < 5.0, f"Performance test failed: took {elapsed:.2f}s"
        assert result is not None
        
        print(f"✓ Large document performance test passed! ({elapsed:.2f}s for 50 sections)")
    
    def test_error_handling(self):
        """Test error handling for invalid inputs."""
        engine = HDDiffEngine()
        
        # Test with empty trees (using proper DocumentTree structure)
        from parser.base_parser import DocumentTree
        
        empty_tree = DocumentTree(
            document_id="empty",
            document_name="empty.md",
            version="1.0"
        )
        result = engine.compare_documents(empty_tree, empty_tree)
        assert result is not None
        
        print("✓ Error handling test passed!")

def run_integration_tests():
    """Run all integration tests."""
    print("\n" + "="*60)
    print("HD-DIFF INTEGRATION TESTS")
    print("="*60 + "\n")
    
    test_suite = TestIntegration()
    tests = [
        ("End-to-End Flow", test_suite.test_end_to_end_flow),
        ("Move Detection", test_suite.test_move_detection),
        ("Manual Override", test_suite.test_manual_override),
        ("Table Diff", test_suite.test_table_diff),
        ("Confidence Scoring", test_suite.test_confidence_scoring),
        ("Large Document Performance", test_suite.test_large_document_performance),
        ("Error Handling", test_suite.test_error_handling),
    ]
    
    passed = 0
    failed = 0
    
    for test_name, test_func in tests:
        try:
            print(f"Running: {test_name}...")
            test_func()
            passed += 1
        except Exception as e:
            print(f"✗ {test_name} FAILED: {str(e)}")
            failed += 1
    
    print("\n" + "="*60)
    print(f"RESULTS: {passed} passed, {failed} failed")
    print("="*60 + "\n")
    
    return failed == 0

if __name__ == "__main__":
    success = run_integration_tests()
    exit(0 if success else 1)
