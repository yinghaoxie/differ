"""
HD-Diff Database Layer
Provides SQLite persistence for diff tasks, results, and overrides.
"""
import sqlite3
import json
import threading
from datetime import datetime
from typing import Optional, List, Dict, Any
from pathlib import Path

DB_PATH = Path(__file__).parent.parent / "hd_diff.db"
_lock = threading.Lock()

def get_connection() -> sqlite3.Connection:
    """Get a thread-safe database connection."""
    conn = sqlite3.connect(str(DB_PATH), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    """Initialize database schema."""
    with _lock:
        conn = get_connection()
        cursor = conn.cursor()
        
        # Tasks table
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS diff_tasks (
            id TEXT PRIMARY KEY,
            old_doc_name TEXT NOT NULL,
            new_doc_name TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'pending',
            progress INTEGER DEFAULT 0,
            error_message TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            completed_at TIMESTAMP
        )
        """)
        
        # Results table (stores XML/JSON)
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS diff_results (
            task_id TEXT PRIMARY KEY,
            structure_diff_json TEXT,
            content_diff_json TEXT,
            full_xml TEXT,
            stats_json TEXT,
            FOREIGN KEY (task_id) REFERENCES diff_tasks(id)
        )
        """)
        
        # Overrides table (manual corrections)
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS diff_overrides (
            id TEXT PRIMARY KEY,
            task_id TEXT NOT NULL,
            node_id TEXT NOT NULL,
            action_type TEXT NOT NULL,
            old_ref TEXT,
            new_ref TEXT,
            operator_id TEXT DEFAULT 'system',
            reason TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (task_id) REFERENCES diff_tasks(id)
        )
        """)
        
        conn.commit()
        conn.close()

def save_task(task_id: str, old_name: str, new_name: str, status: str = 'pending'):
    """Create a new task record."""
    with _lock:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("""
        INSERT INTO diff_tasks (id, old_doc_name, new_doc_name, status)
        VALUES (?, ?, ?, ?)
        """, (task_id, old_name, new_name, status))
        conn.commit()
        conn.close()

def update_task_status(task_id: str, status: str, progress: int = None, error: str = None):
    """Update task status and progress."""
    with _lock:
        conn = get_connection()
        cursor = conn.cursor()
        if error:
            cursor.execute("""
            UPDATE diff_tasks 
            SET status = ?, progress = ?, error_message = ?, completed_at = CURRENT_TIMESTAMP
            WHERE id = ?
            """, (status, progress, error, task_id))
        elif status == 'completed':
            cursor.execute("""
            UPDATE diff_tasks 
            SET status = ?, progress = ?, completed_at = CURRENT_TIMESTAMP
            WHERE id = ?
            """, (status, progress or 100, task_id))
        else:
            cursor.execute("""
            UPDATE diff_tasks 
            SET status = ?, progress = ?
            WHERE id = ?
            """, (status, progress, task_id))
        conn.commit()
        conn.close()

def save_result(task_id: str, structure_diff: dict, content_diff: dict, full_xml: str, stats: dict):
    """Save diff results to database."""
    with _lock:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("""
        INSERT OR REPLACE INTO diff_results 
        (task_id, structure_diff_json, content_diff_json, full_xml, stats_json)
        VALUES (?, ?, ?, ?, ?)
        """, (
            task_id,
            json.dumps(structure_diff),
            json.dumps(content_diff),
            full_xml,
            json.dumps(stats)
        ))
        conn.commit()
        conn.close()

def get_task(task_id: str) -> Optional[Dict[str, Any]]:
    """Get task details."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM diff_tasks WHERE id = ?", (task_id,))
    row = cursor.fetchone()
    conn.close()
    return dict(row) if row else None

def get_result(task_id: str) -> Optional[Dict[str, Any]]:
    """Get diff results."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM diff_results WHERE task_id = ?", (task_id,))
    row = cursor.fetchone()
    conn.close()
    if not row:
        return None
    
    result = dict(row)
    result['structure_diff_json'] = json.loads(result['structure_diff_json'])
    result['content_diff_json'] = json.loads(result['content_diff_json'])
    result['stats_json'] = json.loads(result['stats_json'])
    return result

def save_override(task_id: str, node_id: str, action: str, old_ref: str, new_ref: str, reason: str, operator: str = 'user'):
    """Save a manual override."""
    with _lock:
        conn = get_connection()
        cursor = conn.cursor()
        override_id = f"ov_{task_id}_{node_id}_{datetime.now().timestamp()}"
        cursor.execute("""
        INSERT INTO diff_overrides 
        (id, task_id, node_id, action_type, old_ref, new_ref, reason, operator_id)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (override_id, task_id, node_id, action, old_ref, new_ref, reason, operator))
        conn.commit()
        conn.close()
        return override_id

def get_overrides(task_id: str) -> List[Dict[str, Any]]:
    """Get all overrides for a task."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM diff_overrides WHERE task_id = ? ORDER BY created_at", (task_id,))
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]

# Initialize DB on module load
init_db()
