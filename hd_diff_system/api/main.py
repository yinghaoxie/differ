"""
HD-Diff FastAPI 主应用
提供完整的 RESTful API 接口
"""

import os
import uuid
import json
from datetime import datetime
from typing import Dict, List, Optional, Any
from pathlib import Path

from fastapi import FastAPI, HTTPException, UploadFile, File, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, FileResponse
from pydantic import BaseModel, Field

from engine.diff_engine import HDDiffEngine
from parser.markdown_parser import MarkdownParser
from parser.docx_parser import DocxParser
from parser.txt_parser import TxtParser
from core.models import HDDiffResult


# ==================== 数据模型 ====================

class DiffTaskOptions(BaseModel):
    """差异任务选项"""
    enableMoveDetection: bool = True
    enableSplitMergeDetection: bool = True
    charDiffGranularity: str = "word"
    lowConfidenceThreshold: float = 0.65


class CreateDiffTaskRequest(BaseModel):
    """创建差异任务请求"""
    oldFileId: str
    newFileId: str
    options: Optional[DiffTaskOptions] = None


class TaskStatusResponse(BaseModel):
    """任务状态响应"""
    taskId: str
    status: str  # processing, completed, failed
    progress: int = 0
    message: str = ""
    result: Optional[Dict[str, Any]] = None


class OutlineNode(BaseModel):
    """大纲节点"""
    id: str
    title: str
    level: int
    number: str = ""
    status: str
    confidence: str
    changeTypes: List[str] = []
    matchReason: str = ""
    children: List['OutlineNode'] = []


class BlockSegment(BaseModel):
    """文本片段"""
    type: str  # keep, ins, del
    text: str


class ContentBlock(BaseModel):
    """内容块"""
    id: str
    type: str
    status: str
    confidence: str
    oldText: str = ""
    newText: str = ""
    inlineDiff: List[BlockSegment] = []


# ==================== 应用工厂 ====================

def create_app() -> FastAPI:
    """创建 FastAPI 应用实例"""
    
    app = FastAPI(
        title="HD-Diff API",
        description="层级文档差异对比系统 API",
        version="1.0.0"
    )
    
    # CORS 配置
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    
    # 内存存储 (生产环境应使用数据库)
    app.state.tasks: Dict[str, Dict] = {}
    app.state.documents: Dict[str, str] = {}
    app.state.results: Dict[str, HDDiffResult] = {}
    
    # 上传目录
    upload_dir = Path(__file__).parent.parent / "uploads"
    upload_dir.mkdir(exist_ok=True)
    app.state.upload_dir = str(upload_dir)
    
    return app


app = create_app()


# ==================== 工具函数 ====================

def get_parser(file_path: str):
    """根据文件扩展名获取解析器"""
    ext = os.path.splitext(file_path)[1].lower()
    
    if ext in ['.md', '.markdown']:
        return MarkdownParser()
    elif ext in ['.docx']:
        return DocxParser()
    elif ext in ['.txt']:
        return TxtParser()
    else:
        # 默认使用文本解析器
        return TxtParser()


def run_diff_task(task_id: str, old_file: str, new_file: str, options: dict):
    """后台执行差异计算任务"""
    try:
        # 更新状态
        app.state.tasks[task_id]['status'] = 'processing'
        app.state.tasks[task_id]['progress'] = 20
        
        # 解析文档
        old_parser = get_parser(old_file)
        new_parser = get_parser(new_file)
        
        old_tree = old_parser.parse(old_file)
        app.state.tasks[task_id]['progress'] = 40
        
        new_tree = new_parser.parse(new_file)
        app.state.tasks[task_id]['progress'] = 60
        
        # 构建内容映射 - DocumentTree has root_nodes and content_map
        old_content_map = {path: [block.get('text', '') for block in blocks] 
                          for path, blocks in old_tree.content_map.items()}
        new_content_map = {path: [block.get('text', '') for block in blocks] 
                          for path, blocks in new_tree.content_map.items()}
        
        # Extract node lists for engine
        old_tree_nodes = old_tree.root_nodes
        new_tree_nodes = new_tree.root_nodes
        
        # Convert DocumentNode to StructureNode format expected by engine
        def convert_to_structure_node(doc_node) -> 'StructureNode':
            from core.models import StructureNode as SN, NodeStatus, ConfidenceLevel
            sn = SN(
                id=doc_node.id,
                title=doc_node.title,
                level=doc_node.level,
                number=doc_node.number or "",
                path=f"/{doc_node.id}",
                status=NodeStatus.MATCHED,  # Default, will be updated by matcher
                confidence=ConfidenceLevel.HIGH
            )
            if doc_node.content:
                sn.content_preview = doc_node.content
            if doc_node.children:
                sn.children = [convert_to_structure_node(child) for child in doc_node.children]
            return sn
        
        old_nodes = [convert_to_structure_node(n) for n in old_tree_nodes]
        new_nodes = [convert_to_structure_node(n) for n in new_tree_nodes]
        
        # 执行差异计算 - using the correct method signature
        engine = HDDiffEngine()
        
        # Get document names from file paths
        old_name = os.path.basename(old_file)
        new_name = os.path.basename(new_file)
        
        result = engine.run(
            old_doc_id=old_file,
            new_doc_id=new_file,
            old_doc_name=old_name,
            new_doc_name=new_name,
            old_tree=old_nodes,
            new_tree=new_nodes,
            old_content_map=old_content_map,
            new_content_map=new_content_map
        )
        
        # 保存结果
        app.state.results[task_id] = result
        app.state.tasks[task_id]['status'] = 'completed'
        app.state.tasks[task_id]['progress'] = 100
        app.state.tasks[task_id]['result'] = {
            'diffId': result.diff_id,
            'xmlUrl': f'/api/v1/diff/{result.diff_id}/xml',
            'jsonUrl': f'/api/v1/diff/{result.diff_id}/json'
        }
        
    except Exception as e:
        import traceback
        traceback.print_exc()
        app.state.tasks[task_id]['status'] = 'failed'
        app.state.tasks[task_id]['message'] = str(e)


# ==================== API 接口 ====================

@app.post("/api/v1/diff/tasks")
async def create_diff_task(
    request: CreateDiffTaskRequest,
    background_tasks: BackgroundTasks
):
    """创建差异对比任务"""
    
    # 检查文件是否存在
    upload_dir = app.state.upload_dir
    old_file = os.path.join(upload_dir, request.oldFileId)
    new_file = os.path.join(upload_dir, request.newFileId)
    
    if not os.path.exists(old_file):
        raise HTTPException(status_code=404, detail=f"Old file not found: {request.oldFileId}")
    if not os.path.exists(new_file):
        raise HTTPException(status_code=404, detail=f"New file not found: {request.newFileId}")
    
    # 创建任务
    task_id = f"task_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:8]}"
    
    options = request.options.dict() if request.options else {}
    
    app.state.tasks[task_id] = {
        'taskId': task_id,
        'status': 'pending',
        'progress': 0,
        'oldFileId': request.oldFileId,
        'newFileId': request.newFileId,
        'options': options,
        'created_at': datetime.now().isoformat()
    }
    
    # 后台执行任务
    background_tasks.add_task(run_diff_task, task_id, old_file, new_file, options)
    
    return {'taskId': task_id, 'status': 'pending'}


@app.get("/api/v1/diff/tasks/{task_id}")
async def get_task_status(task_id: str):
    """查询任务状态"""
    
    if task_id not in app.state.tasks:
        raise HTTPException(status_code=404, detail="Task not found")
    
    task = app.state.tasks[task_id]
    return TaskStatusResponse(
        taskId=task['taskId'],
        status=task['status'],
        progress=task['progress'],
        message=task.get('message', ''),
        result=task.get('result')
    ).dict()


@app.get("/api/v1/diff/{diff_id}/outline")
async def get_outline(diff_id: str):
    """获取结构大纲"""
    
    # 查找对应的结果
    result = None
    for task_id, task in app.state.tasks.items():
        if task.get('result') and task['result'].get('diffId') == diff_id:
            result = app.state.results.get(task_id)
            break
    
    if not result:
        raise HTTPException(status_code=404, detail="Diff result not found")
    
    # 构建大纲树
    def build_outline_node(node) -> OutlineNode:
        children = [build_outline_node(child) for child in node.children]
        return OutlineNode(
            id=node.id,
            title=node.title,
            level=node.level,
            number=node.number or "",
            status=node.status.value,
            confidence=node.confidence.value,
            changeTypes=node.change_types,
            matchReason=node.match_record.reason if node.match_record else "",
            children=children
        )
    
    outline = [build_outline_node(node) for node in result.structure_nodes]
    
    return {'diffId': diff_id, 'outline': [o.dict() for o in outline]}


@app.get("/api/v1/diff/{diff_id}/blocks")
async def get_blocks(diff_id: str, structureId: Optional[str] = None):
    """获取正文差异块"""
    
    # 查找对应的结果
    result = None
    for task_id, task in app.state.tasks.items():
        if task.get('result') and task['result'].get('diffId') == diff_id:
            result = app.state.results.get(task_id)
            break
    
    if not result:
        raise HTTPException(status_code=404, detail="Diff result not found")
    
    # 过滤块
    blocks = result.content_blocks
    if structureId:
        blocks = [b for b in blocks if b.structure_id == structureId]
    
    # 转换为响应格式
    def build_block(block) -> ContentBlock:
        inline_segments = []
        if block.diff_segments:
            for seg in block.diff_segments:
                inline_segments.append(BlockSegment(
                    type=seg.segment_type,
                    text=seg.text
                ))
        
        return ContentBlock(
            id=block.id,
            type=block.block_type,
            status=block.status.value,
            confidence=block.confidence.value,
            oldText=block.old_text or "",
            newText=block.new_text or "",
            inlineDiff=inline_segments
        )
    
    response_blocks = [build_block(b) for b in blocks]
    
    return {
        'structureId': structureId or 'all',
        'blocks': [b.dict() for b in response_blocks]
    }


@app.get("/api/v1/diff/{diff_id}/json")
async def get_diff_json(diff_id: str):
    """获取完整差异结果 (JSON 格式)"""
    
    # 查找对应的结果
    result = None
    for task_id, task in app.state.tasks.items():
        if task.get('result') and task['result'].get('diffId') == diff_id:
            result = app.state.results.get(task_id)
            break
    
    if not result:
        raise HTTPException(status_code=404, detail="Diff result not found")
    
    return result.to_dict()


@app.get("/api/v1/diff/{diff_id}/xml")
async def get_diff_xml(diff_id: str):
    """获取完整差异结果 (XML 格式)"""
    
    # 查找对应的结果
    result = None
    for task_id, task in app.state.tasks.items():
        if task.get('result') and task['result'].get('diffId') == diff_id:
            result = app.state.results.get(task_id)
            break
    
    if not result:
        raise HTTPException(status_code=404, detail="Diff result not found")
    
    from fastapi.responses import Response
    xml_content = result.to_xml()
    
    return Response(
        content=xml_content,
        media_type="application/xml"
    )


@app.post("/api/v1/upload")
async def upload_file(file: UploadFile = File(...)):
    """上传文件"""
    
    upload_dir = app.state.upload_dir
    file_path = os.path.join(upload_dir, file.filename)
    
    with open(file_path, 'wb') as f:
        content = await file.read()
        f.write(content)
    
    # 生成文件 ID
    file_id = f"{uuid.uuid4().hex}_{file.filename}"
    new_path = os.path.join(upload_dir, file_id)
    os.rename(file_path, new_path)
    
    return {
        'fileId': file_id,
        'filename': file.filename,
        'size': len(content)
    }


@app.get("/health")
async def health_check():
    """健康检查"""
    return {'status': 'healthy', 'timestamp': datetime.now().isoformat()}


# ==================== 启动事件 ====================

@app.on_event("startup")
async def startup_event():
    """应用启动时的初始化"""
    print("HD-Diff API Server starting...")
    print(f"Upload directory: {app.state.upload_dir}")


@app.on_event("shutdown")
async def shutdown_event():
    """应用关闭时的清理"""
    print("HD-Diff API Server shutting down...")
