"""
Shared Model Module

공통 모델 및 인터페이스를 제공합니다.

- api_models: API 요청/응답 모델
- docs_tree: 문서 트리 구조
- llm: LLM 통합 인터페이스 (Ollama, OpenAI, Gemini, Claude 지원)
"""

# API 모델
from .api_models import (
    CommonRequest,
    FileRequest,
    MoveFileRequest,
    ChatRequest,
    CommonResponse,
)

# 문서 트리
from .docs_tree import (
    DocBase,
    DocFile,
    DocDirectory,
    DocTreeNode,
    build_docs_tree,
    deserialize_docs_tree,
    normalize_path,
)

# LLM 인터페이스 (LangChain 기반)
try:
    from .llm import (
        get_llm,
        reset_llm,
    )
    LLM_AVAILABLE = True
except ImportError:
    LLM_AVAILABLE = False
    get_llm = None
    reset_llm = None

__all__ = [
    # API Models
    "CommonRequest",
    "FileRequest",
    "MoveFileRequest",
    "ChatRequest",
    "CommonResponse",
    # Docs Tree
    "DocBase",
    "DocFile",
    "DocDirectory",
    "DocTreeNode",
    "build_docs_tree",
    "deserialize_docs_tree",
    "normalize_path",
    # LLM Interface (LangChain)
    "get_llm",
    "reset_llm",
    "LLM_AVAILABLE",
]

