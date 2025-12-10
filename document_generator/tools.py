"""
RAG 도구 - 벡터 DB 관리
"""

import sys
import os

# shared 모듈 경로 추가
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from langchain_core.tools import tool

from config import (
    CHROMA_DIR, 
    CHUNK_SIZE, 
    CHUNK_OVERLAP, 
    EMBEDDING_PROVIDER,
    EMBEDDING_MODEL,
    EMBEDDING_BASE_URL
)
from utils.logger import logger
from shared.utils.vector_sync import get_vector_sync


# 임베딩 모델 초기화
def get_embedding_model():
    """임베딩 모델 생성"""
    if EMBEDDING_PROVIDER == "ollama":
        from langchain_ollama import OllamaEmbeddings
        logger.info(f"Ollama 임베딩 사용: {EMBEDDING_MODEL} @ {EMBEDDING_BASE_URL}")
        return OllamaEmbeddings(
            model=EMBEDDING_MODEL,
            base_url=EMBEDDING_BASE_URL
        )
    elif EMBEDDING_PROVIDER == "openai":
        from langchain_openai import OpenAIEmbeddings
        logger.info(f"OpenAI 임베딩 사용: {EMBEDDING_MODEL}")
        return OpenAIEmbeddings(model=EMBEDDING_MODEL)
    else:
        raise ValueError(f"지원하지 않는 임베딩 제공자: {EMBEDDING_PROVIDER}")

embedding = get_embedding_model()

# VectorDBSync 초기화
vector_sync = get_vector_sync(
    chroma_dir=CHROMA_DIR,
    embedding_model=embedding,
    chunk_size=CHUNK_SIZE,
    chunk_overlap=CHUNK_OVERLAP
)

# 벡터 스토어 (검색용)
vectorstore = vector_sync.vectorstore


def update_vector_db(doc_name: str, category: str, content: str, subject: str):
    """
    벡터 DB에서 해당 문서 갱신
    
    Args:
        doc_name: 파일명 (예: "배송_지연.md")
        category: 카테고리/폴더명 (예: "배송문의", None이면 최상위)
        content: 문서 내용
        subject: 주제
    """
    # category가 없으면 최상위에 저장
    if category and category.strip():
        doc_path = f"docs/{category}/{doc_name}"
    else:
        doc_path = f"docs/{doc_name}"
        category = None  # 벡터 DB 메타데이터에는 None으로 저장
    
    vector_sync.update_document(
        doc_path=doc_path,
        content=content,
        subject=subject,
        category=category
    )


@tool
def retrieve_similar_docs(query: str, top_k: int = 3, threshold: float = 0.7):
    """
    유사 문서 검색 (유사도 점수 포함)
    
    Args:
        query: 검색 쿼리
        top_k: 반환할 문서 수
        threshold: 유사도 임계값 (0~1, 기본 0.7, 이 값 이상만 반환)
        
    Returns:
        (Document, score) 튜플 리스트 (score는 0~1, 높을수록 유사)
    """
    # similarity_search_with_score 사용
    # ChromaDB는 cosine distance 반환 (0~1 범위, 작을수록 유사)
    results = vectorstore.similarity_search_with_score(query, k=top_k)
    
    # 점수 변환: 코사인 거리(0~1)를 유사도(1~0)로 변환
    results_with_similarity = [
        (doc, vector_sync.cosine_distance_to_similarity(score)) for doc, score in results
    ]
    
    # 임계값 필터링
    filtered_results = [
        (doc, sim) for doc, sim in results_with_similarity if sim >= threshold
    ]
    
    logger.info(f'''{query}
                                                           벡터 검색 완료: {len(results_with_similarity)}개 → 임계값 {threshold} 필터링 후 {len(filtered_results)}개''')
    for i, (doc, sim) in enumerate(filtered_results[:3]):
        logger.debug(f"  [{i+1}] {doc.metadata.get('doc_name', 'unknown')} (유사도: {sim:.3f})")
    
    return filtered_results


def get_all_subjects() -> list:
    """벡터 DB에 저장된 모든 주제 목록"""
    try:
        collection = vectorstore._collection
        metadatas = collection.get()['metadatas']
        subjects = list(set(m.get('subject', '') for m in metadatas if m.get('subject')))
        return subjects
    except Exception as e:
        logger.error(f"주제 목록 조회 실패: {e}")
        return []

