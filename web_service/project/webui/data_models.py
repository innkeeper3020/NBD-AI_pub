from pydantic import BaseModel
from typing import List, Optional

class DocNode(BaseModel):
    name: str
    path: str
    kind: str
    modified_at: str
    children: Optional[List['DocNode']] = None

class DocsResponseData(BaseModel):
    status: str
    how_to_use: str
    timestamp: str
    data: DocNode

class DocNodeWithDepth(BaseModel):
    """UI 렌더링을 위한 depth가 추가된 평탄화된 노드 모델"""
    node: DocNode
    depth: int
    display_name: str

DocNode.model_rebuild()