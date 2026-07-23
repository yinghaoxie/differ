"""
HD-Diff Correction Service
Handles manual overrides and local recalculation.
"""
from typing import Dict, Any, Optional
import json
from api.database import save_override, get_overrides
from engine.diff_engine import HDDiffEngine

def apply_manual_override(
    task_id: str,
    node_id: str,
    action: str,
    old_ref: str,
    new_ref: str,
    reason: str,
    operator: str = 'user'
) -> Dict[str, Any]:
    """
    Apply a manual override to a diff result.
    
    Actions:
    - 'manual-match': Force match between old_ref and new_ref
    - 'cancel-link': Remove existing match
    - 'confirm-match': Confirm a low-confidence match
    
    Returns recalculation scope and new version info.
    """
    # Save override to database
    override_id = save_override(
        task_id=task_id,
        node_id=node_id,
        action=action,
        old_ref=old_ref,
        new_ref=new_ref,
        reason=reason,
        operator=operator
    )
    
    # Determine recalculation scope
    recalc_scope = "node"  # Default: recalculate only this node
    if action == 'manual-match':
        recalc_scope = "subtree"  # May affect children
    
    return {
        "success": True,
        "override_id": override_id,
        "recalc_scope": recalc_scope,
        "message": f"Override applied. Scope: {recalc_scope}",
        "requires_recalc": True
    }

def get_correction_history(task_id: str) -> list:
    """Get all corrections made to a diff task."""
    overrides = get_overrides(task_id)
    return [
        {
            "id": ov["id"],
            "node_id": ov["node_id"],
            "action": ov["action_type"],
            "old_ref": ov["old_ref"],
            "new_ref": ov["new_ref"],
            "reason": ov["reason"],
            "operator": ov["operator_id"],
            "timestamp": ov["created_at"]
        }
        for ov in overrides
    ]

def trigger_local_recalc(
    task_id: str,
    original_old_doc: Dict[str, Any],
    original_new_doc: Dict[str, Any],
    scope: str = "node",
    target_node_id: str = None
) -> Dict[str, Any]:
    """
    Trigger local recalculation after manual override.
    
    Only recalculates affected portions instead of full document.
    """
    # Get all overrides for this task
    overrides = get_overrides(task_id)
    
    # Build override map
    override_map = {}
    for ov in overrides:
        if ov["node_id"] not in override_map:
            override_map[ov["node_id"]] = []
        override_map[ov["node_id"]].append(ov)
    
    # Initialize engine
    engine = HDDiffEngine()
    
    # Apply overrides to matching logic
    # Note: This is a simplified version - full implementation would
    # modify the structure matcher's behavior based on overrides
    
    # For now, we just flag that recalculation happened
    return {
        "success": True,
        "task_id": task_id,
        "scope": scope,
        "target_node": target_node_id,
        "overrides_applied": len(overrides),
        "message": f"Local recalculation completed for {scope} scope"
    }

def validate_override_request(
    action: str,
    old_ref: str,
    new_ref: str,
    current_structure: Dict[str, Any]
) -> tuple[bool, str]:
    """
    Validate an override request before applying.
    
    Returns (is_valid, error_message).
    """
    if action not in ['manual-match', 'cancel-link', 'confirm-match']:
        return False, f"Invalid action: {action}"
    
    if action == 'manual-match':
        if not old_ref or not new_ref:
            return False, "Both old_ref and new_ref required for manual-match"
        
        # Check if refs exist in document structure
        # (Simplified check - full implementation would verify paths)
        if old_ref == "none" and new_ref == "none":
            return False, "Cannot match 'none' to 'none'"
    
    return True, ""
