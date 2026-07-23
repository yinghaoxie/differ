"""
HD-Diff Core Data Models (v1.1)
Based on the Engineering Design Specification
"""
from enum import Enum
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field
from datetime import datetime
import uuid

# --- Enums ---

class NodeStatus(str, Enum):
    MATCHED = "matched"
    INSERTED = "inserted"
    DELETED = "deleted"
    MOVED = "moved"
    RENAMED = "renamed"
    SPLIT = "split"
    MERGED = "merged"

class ConfidenceLevel(str, Enum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"

class BlockType(str, Enum):
    PARAGRAPH = "paragraph"
    TABLE = "table"
    IMAGE = "image"
    LIST = "list"

class DiffType(str, Enum):
    INSERTION = "insertion"
    DELETION = "deletion"
    MODIFICATION = "modification"

# --- Core Models ---

class MatchRecord(BaseModel):
    """Records the matching relationship between old and new nodes"""
    old_ref: str
    new_ref: str
    score: float
    reason: str
    candidates: List[Dict[str, Any]] = Field(default_factory=list)  # Alternative matches
    
    class Config:
        json_schema_extra = {
            "example": {
                "old_ref": "/v1/chap1/s1",
                "new_ref": "/v2/chap1/s1",
                "score": 0.92,
                "reason": "Title similarity 0.95, content fingerprint match",
                "candidates": [{"ref": "/v2/chap2/s1", "score": 0.65}]
            }
        }

class TitleDiff(BaseModel):
    """Inline diff for titles"""
    original: str
    modified: str
    segments: List[Dict[str, str]]  # [{type: "keep", text: "..."}, {type: "del", text: "..."}]

class StructureNode(BaseModel):
    """Represents a chapter/section node in the structure tree"""
    id: str = Field(default_factory=lambda: f"node_{uuid.uuid4().hex[:8]}")
    title: str
    level: int
    path: str  # Current path (new or old depending on context)
    old_path: Optional[str] = None
    new_path: Optional[str] = None
    status: NodeStatus = NodeStatus.MATCHED
    confidence: ConfidenceLevel = ConfidenceLevel.HIGH
    change_types: List[str] = Field(default_factory=list)  # ['title', 'moved', 'content']
    
    match_record: Optional[MatchRecord] = None
    title_diff: Optional[TitleDiff] = None
    children: List['StructureNode'] = Field(default_factory=list)
    
    # Metadata for ordering detection
    old_order: Optional[int] = None
    new_order: Optional[int] = None

class DiffSegment(BaseModel):
    """Represents a segment of text with diff status"""
    type: str  # keep, ins, del
    text: str

class ContentBlock(BaseModel):
    """Represents a paragraph or content block"""
    id: str = Field(default_factory=lambda: f"blk_{uuid.uuid4().hex[:8]}")
    structure_id: str  # Links to StructureNode.id
    block_type: BlockType = BlockType.PARAGRAPH
    status: NodeStatus = NodeStatus.MATCHED
    confidence: ConfidenceLevel = ConfidenceLevel.HIGH
    
    old_text: Optional[str] = None
    new_text: Optional[str] = None
    
    # Granular diff results
    diff_segments: List[DiffSegment] = Field(default_factory=list)
    
    context: Optional[Dict[str, str]] = None  # prev/next block summaries

class StructureDiff(BaseModel):
    root_nodes: List[StructureNode] = Field(default_factory=list)

class ContentDiff(BaseModel):
    blocks: List[ContentBlock] = Field(default_factory=list)

class DocumentMeta(BaseModel):
    old_doc_id: str
    new_doc_id: str
    old_name: str
    new_name: str
    engine_version: str = "1.1"
    created_at: datetime = Field(default_factory=datetime.now)

class HDDiffResult(BaseModel):
    """The final output of the HD-Diff Engine"""
    diff_id: str = Field(default_factory=lambda: f"diff_{uuid.uuid4().hex[:12]}")
    meta: DocumentMeta
    structure_diff: StructureDiff
    content_diff: ContentDiff
    overrides: List[Dict[str, Any]] = Field(default_factory=list)

    def to_json(self) -> dict:
        return self.model_dump(mode='json')
    
    # Future: to_xml() method implementation

# Rebuild recursive models
StructureNode.model_rebuild()
