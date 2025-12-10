"""
API용 벡터 DB 헬퍼
"""

import sys
import os
from pathlib import Path

# shared 모듈 경로 추가
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '../..'))

from shared.utils.vector_sync import VectorDBSync
from typing import Optional
import logging

logger = logging.getLogger(__name__)

# 전역 VectorDBSync 인스턴스
_vector_sync: Optional[VectorDBSync] = None


def init_vector_sync():
    """벡터 DB 동기화 초기화"""
    global _vector_sync
    
    if _vector_sync is not None:
        return _vector_sync
    
    # 임베딩 모델 초기화 (환경변수에서)
    embedding_provider = os.getenv("EMBEDDING_PROVIDER", "ollama")
    embedding_model_name = os.getenv("EMBEDDING_MODEL", "mxbai-embed-large")
    embedding_base_url = os.getenv("EMBEDDING_BASE_URL", "http://ollama:11434")
    
    if embedding_provider == "ollama":
        from langchain_ollama import OllamaEmbeddings
        embedding = OllamaEmbeddings(
            model=embedding_model_name,
            base_url=embedding_base_url
        )
    elif embedding_provider == "openai":
        from langchain_openai import OpenAIEmbeddings
        embedding = OpenAIEmbeddings(model=embedding_model_name)
    else:
        raise ValueError(f"지원하지 않는 임베딩 제공자: {embedding_provider}")
    
    # VectorDBSync 초기화
    chroma_dir = Path("resource/chroma_db")
    _vector_sync = VectorDBSync(
        chroma_dir=chroma_dir,
        embedding_model=embedding,
        chunk_size=int(os.getenv("CHUNK_SIZE", "500")),
        chunk_overlap=int(os.getenv("CHUNK_OVERLAP", "50"))
    )
    
    logger.info(f"벡터 DB 동기화 초기화 완료: {chroma_dir}")
    return _vector_sync


def get_vector_sync() -> VectorDBSync:
    """벡터 DB 동기화 인스턴스 반환"""
    if _vector_sync is None:
        return init_vector_sync()
    return _vector_sync


def sync_file_content(file_path: str, content: str, subject: str = ""):
    """
    파일 내용을 벡터 DB에 동기화
    
    Args:
        file_path: 파일 경로 (예: "docs/example.md" 또는 "docs/배송문의/배송지연.md")
        content: 파일 내용
        subject: 주제 (제목에서 추출 가능)
    """
    try:
        sync = get_vector_sync()
        
        # 제목에서 주제 추출 (간단히)
        if not subject and content:
            first_line = content.split('\n')[0]
            subject = first_line.replace('#', '').strip()
        
        sync.update_document(
            doc_path=file_path,
            content=content,
            subject=subject
        )
        logger.info(f"✅ 벡터 DB 동기화 완료: {file_path}")
        
    except Exception as e:
        logger.error(f"❌ 벡터 DB 동기화 실패: {file_path} - {e}")
        # 에러를 던지지 않음 (파일 작업은 성공했으므로)


def sync_file_delete(file_path: str):
    """
    파일 삭제 시 벡터 DB에서도 삭제
    
    Args:
        file_path: 삭제된 파일 경로
    """
    try:
        sync = get_vector_sync()
        sync.delete_document(file_path)
        logger.info(f"✅ 벡터 DB 삭제 완료: {file_path}")
        
    except Exception as e:
        logger.error(f"❌ 벡터 DB 삭제 실패: {file_path} - {e}")


def sync_file_move(old_path: str, new_path: str):
    """
    파일 이동 시 벡터 DB에서도 이동
    
    Args:
        old_path: 기존 경로
        new_path: 새 경로
    """
    try:
        sync = get_vector_sync()
        sync.move_document(old_path, new_path)
        logger.info(f"✅ 벡터 DB 이동 완료: {old_path} → {new_path}")
        
    except Exception as e:
        logger.error(f"❌ 벡터 DB 이동 실패: {old_path} → {new_path} - {e}")


def sync_category_delete(category: str):
    """
    카테고리(폴더) 삭제 시 벡터 DB에서도 삭제
    
    Args:
        category: 삭제된 카테고리
    """
    try:
        sync = get_vector_sync()
        sync.delete_category(category)
        logger.info(f"✅ 벡터 DB 카테고리 삭제 완료: {category}")
        
    except Exception as e:
        logger.error(f"❌ 벡터 DB 카테고리 삭제 실패: {category} - {e}")


def sync_category_rename(old_category: str, new_category: str):
    """
    카테고리(폴더) 이름 변경 시 벡터 DB에서도 변경
    
    Args:
        old_category: 기존 카테고리
        new_category: 새 카테고리
    """
    try:
        sync = get_vector_sync()
        sync.rename_category(old_category, new_category)
        logger.info(f"✅ 벡터 DB 카테고리 이름 변경 완료: {old_category} → {new_category}")
        
    except Exception as e:
        logger.error(f"❌ 벡터 DB 카테고리 이름 변경 실패: {old_category} → {new_category} - {e}")

