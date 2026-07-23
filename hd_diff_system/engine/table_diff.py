"""
HD-Diff Table Difference Engine
Handles comparison of table structures and cell-level changes.
"""
from typing import List, Dict, Any, Tuple
import re

def parse_table_to_rows(table_text: str) -> List[List[str]]:
    """
    Parse a simple markdown-style table text into rows.
    Format:
    | Header1 | Header2 |
    | --- | --- |
    | Cell1 | Cell2 |
    """
    lines = table_text.strip().split('\n')
    rows = []
    
    for line in lines:
        # Skip separator lines (| --- | --- |)
        if re.match(r'^\s*\|?\s*[-:]+\s*(\|\s*[-:]+\s*)*\|?\s*$', line):
            continue
        
        # Extract cells
        cells = [cell.strip() for cell in line.split('|')]
        # Remove empty first/last cells (from leading/trailing |)
        if cells and cells[0] == '':
            cells = cells[1:]
        if cells and cells[-1] == '':
            cells = cells[:-1]
        
        if cells:  # Only add non-empty rows
            rows.append(cells)
    
    return rows

def align_table_rows(old_rows: List[List[str]], new_rows: List[List[str]]) -> List[Tuple[int, int]]:
    """
    Align rows between old and new tables based on first column (as primary key).
    Returns list of (old_idx, new_idx) pairs. -1 means inserted/deleted.
    """
    if not old_rows or not new_rows:
        return []
    
    # Build mapping from first column value to row index
    old_first_col = {row[0]: idx for idx, row in enumerate(old_rows) if row}
    new_first_col = {row[0]: idx for idx, row in enumerate(new_rows) if row}
    
    alignments = []
    used_old = set()
    used_new = set()
    
    # Match rows with same first column value
    for key in old_first_col:
        if key in new_first_col:
            old_idx = old_first_col[key]
            new_idx = new_first_col[key]
            if old_idx not in used_old and new_idx not in used_new:
                alignments.append((old_idx, new_idx))
                used_old.add(old_idx)
                used_new.add(new_idx)
    
    # Add deleted rows (in old but not matched)
    for idx in range(len(old_rows)):
        if idx not in used_old:
            alignments.append((idx, -1))
    
    # Add inserted rows (in new but not matched)
    for idx in range(len(new_rows)):
        if idx not in used_new:
            alignments.append((-1, idx))
    
    return alignments

def diff_cells(old_cells: List[str], new_cells: List[str]) -> List[Dict[str, Any]]:
    """
    Generate cell-level diff between two rows.
    Returns list of diff units for each cell.
    """
    # Simple character-level diff without importing compute_char_diff
    def simple_char_diff(old: str, new: str) -> List[Dict]:
        if old == new:
            return [{"type": "keep", "text": old}]
        
        # Simple approach: mark entire old as deleted, entire new as inserted
        result = []
        if old:
            result.append({"type": "del", "text": old})
        if new:
            result.append({"type": "ins", "text": new})
        return result
    
    max_len = max(len(old_cells), len(new_cells))
    cell_diffs = []
    
    for i in range(max_len):
        old_val = old_cells[i] if i < len(old_cells) else ""
        new_val = new_cells[i] if i < len(new_cells) else ""
        
        if old_val == new_val:
            cell_diffs.append({
                "column": i,
                "status": "unchanged",
                "old_value": old_val,
                "new_value": new_val,
                "inline_diff": [{"type": "keep", "text": old_val}]
            })
        elif not old_val:
            cell_diffs.append({
                "column": i,
                "status": "inserted",
                "old_value": "",
                "new_value": new_val,
                "inline_diff": [{"type": "ins", "text": new_val}]
            })
        elif not new_val:
            cell_diffs.append({
                "column": i,
                "status": "deleted",
                "old_value": old_val,
                "new_value": "",
                "inline_diff": [{"type": "del", "text": old_val}]
            })
        else:
            # Compute character-level diff
            inline_diff = simple_char_diff(old_val, new_val)
            cell_diffs.append({
                "column": i,
                "status": "modified",
                "old_value": old_val,
                "new_value": new_val,
                "inline_diff": inline_diff
            })
    
    return cell_diffs

def compute_table_diff(old_table_text: str, new_table_text: str) -> Dict[str, Any]:
    """
    Main function to compute table difference.
    Returns structured table diff result.
    """
    old_rows = parse_table_to_rows(old_table_text)
    new_rows = parse_table_to_rows(new_table_text)
    
    if not old_rows and not new_rows:
        return {"status": "unchanged", "rows": []}
    
    alignments = align_table_rows(old_rows, new_rows)
    
    row_diffs = []
    stats = {"inserted": 0, "deleted": 0, "modified": 0, "unchanged": 0}
    
    for old_idx, new_idx in alignments:
        if old_idx == -1:
            # Inserted row
            new_row = new_rows[new_idx]
            row_diffs.append({
                "status": "inserted",
                "old_row": None,
                "new_row": new_row,
                "cell_diffs": [
                    {"column": i, "status": "inserted", "value": cell}
                    for i, cell in enumerate(new_row)
                ]
            })
            stats["inserted"] += 1
            
        elif new_idx == -1:
            # Deleted row
            old_row = old_rows[old_idx]
            row_diffs.append({
                "status": "deleted",
                "old_row": old_row,
                "new_row": None,
                "cell_diffs": [
                    {"column": i, "status": "deleted", "value": cell}
                    for i, cell in enumerate(old_row)
                ]
            })
            stats["deleted"] += 1
            
        else:
            # Matched row - check for modifications
            old_row = old_rows[old_idx]
            new_row = new_rows[new_idx]
            
            if old_row == new_row:
                row_diffs.append({
                    "status": "unchanged",
                    "old_row": old_row,
                    "new_row": new_row,
                    "cell_diffs": []
                })
                stats["unchanged"] += 1
            else:
                cell_diffs = diff_cells(old_row, new_row)
                has_changes = any(cd["status"] != "unchanged" for cd in cell_diffs)
                
                row_status = "modified" if has_changes else "unchanged"
                if has_changes:
                    stats["modified"] += 1
                else:
                    stats["unchanged"] += 1
                
                row_diffs.append({
                    "status": row_status,
                    "old_row": old_row,
                    "new_row": new_row,
                    "cell_diffs": cell_diffs
                })
    
    return {
        "status": "modified" if (stats["inserted"] + stats["deleted"] + stats["modified"]) > 0 else "unchanged",
        "rows": row_diffs,
        "stats": stats,
        "old_row_count": len(old_rows),
        "new_row_count": len(new_rows)
    }
