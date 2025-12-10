"""
설정 관리
"""

import os
from pathlib import Path
from dotenv import load_dotenv

# Import shared configuration
from shared.config import (
    CHUNK_SIZE,
    CHUNK_OVERLAP,
    SIMILARITY_THRESHOLD,
    EMBEDDING_PROVIDER,
    EMBEDDING_MODEL,
    EMBEDDING_BASE_URL,
    LLM_PROVIDER,
    LLM_MODEL,
    LLM_TEMPERATURE,
    LLM_BASE_URL
)

# 프로젝트 루트 (document_generator의 상위 폴더)
_PROJECT_ROOT = Path(__file__).parent.parent

# 환경변수 로드 (프로젝트 루트 기준)
load_dotenv(_PROJECT_ROOT / '.env.local')  # 로컬 개발 환경 우선 (있으면)
load_dotenv(_PROJECT_ROOT / '.env')        # 기본 환경변수 (.env.local에 없는 것만 로드)

# document_generator 루트
PROJECT_ROOT = Path(__file__).parent

# 리소스 디렉토리 (API와 공유)
RESOURCE_DIR = PROJECT_ROOT / "resource"
DOCS_DIR = RESOURCE_DIR / "docs"
CHROMA_DIR = RESOURCE_DIR / "chroma_db"
LOGS_DIR = RESOURCE_DIR / "logs"

# 디렉토리 생성
for dir_path in [RESOURCE_DIR, DOCS_DIR, CHROMA_DIR, LOGS_DIR]:
    dir_path.mkdir(parents=True, exist_ok=True)

# 스케줄러 설정
POLLING_INTERVAL_SECONDS = int(os.getenv("POLLING_INTERVAL_SECONDS", "5"))

# 기본 카테고리 목록 (폭넓은 분류)
DEFAULT_CATEGORIES = [
    "업무",      # 업무 관련 문서
    "아이디어",  # 아이디어, 기획, 제안
    "회의",      # 회의록, 미팅 노트
    "일상",      # 일상적인 대화, 기타
    "계획",      # 계획, 목표, 목록
]

# 로깅 설정
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")

# LangSmith 설정 (옵션)
LANGCHAIN_TRACING_V2 = os.getenv("LANGCHAIN_TRACING_V2", "True").lower() == "true"
LANGCHAIN_API_KEY = os.getenv("LANGCHAIN_API_KEY")
LANGCHAIN_PROJECT = os.getenv("LANGCHAIN_PROJECT", "document-generator")
LANGCHAIN_ENDPOINT = os.getenv("LANGCHAIN_ENDPOINT", "https://api.smith.langchain.com")

