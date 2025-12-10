"""
벡터 DB 동기화 유틸리티
API와 document_generator가 공유하는 벡터 DB 관리
"""

from pathlib import Path
from typing import Optional, List
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_chroma import Chroma
from datetime import datetime
import logging
import os
import re

logger = logging.getLogger(__name__)


class VectorDBSync:
    """
    벡터 DB 동기화 클래스
    
    Usage:
        sync = VectorDBSync(
            chroma_dir=Path("resource/chroma_db"),
            embedding_model=embedding
        )
        
        # 문서 추가/갱신
        sync.update_document("docs/example.md", "category", content, "주제")
        
        # 문서 삭제
        sync.delete_document("docs/example.md")
        
        # 문서 이동 (경로 변경)
        sync.move_document("docs/old.md", "docs/new.md")
        
        # 카테고리 변경 (폴더 이동)
        sync.update_category("docs/example.md", "new_category")
    """
    
    def __init__(
        self,
        chroma_dir: Path,
        embedding_model,
        chunk_size: int = 500,
        chunk_overlap: int = 50
    ):
        """
        Args:
            chroma_dir: ChromaDB 저장 디렉토리
            embedding_model: 임베딩 모델 (OllamaEmbeddings, OpenAIEmbeddings 등)
            chunk_size: 문서 분할 크기
            chunk_overlap: 청크 간 오버랩
        """
        self.chroma_dir = chroma_dir
        self.embedding_model = embedding_model
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        
        # Chroma 벡터 스토어 초기화
        self.vectorstore = Chroma(
            persist_directory=str(chroma_dir),
            embedding_function=embedding_model,
            collection_metadata={"hnsw:space": "cosine"}
        )
        
        # 텍스트 분할기
        self.text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            separators=["\n\n", "\n", ". ", " ", ""]
        )
    
    @staticmethod
    def cosine_distance_to_similarity(distance: float) -> float:
        """
        코사인 거리를 유사도로 변환합니다.
        
        ChromaDB의 cosine 거리는 L2 정규화된 거리로 0~1 범위입니다.
        
        Args:
            distance: 코사인 거리 (0에 가까울수록 유사, 1에 가까울수록 다름)
        
        Returns:
            유사도 점수 (0~1, 1에 가까울수록 유사, 0에 가까울수록 다름)
        
        Examples:
            distance=0.0 (완전 동일) → similarity=1.0
            distance=0.5 (중간) → similarity=0.5
            distance=1.0 (완전 다름) → similarity=0.0
        """
        similarity = 1.0 - distance
        return max(0.0, min(1.0, similarity))  # 범위 제한
    
    @staticmethod
    def _clean_markdown(content: str) -> str:
        """
        마크다운 요소를 제거하여 순수 텍스트로 변환
        - 이모지 제거
        - 제목 기호(#) 제거하되 텍스트는 유지
        - 리스트 마커(-, *, 숫자) 제거하되 내용은 유지
        - 강조 기호(**, __, `) 제거하되 내용은 유지
        - 구분선(---, ***) 제거
        - 코드 블록은 내용만 유지
        
        Args:
            content: 마크다운 텍스트
            
        Returns:
            정제된 순수 텍스트
        """
        text = content
        
        # 1. 코드 블록 처리 (```...``` 또는 `...`)
        # 코드 블록 내용은 유지하되 마커만 제거
        text = re.sub(r'```[\w]*\n?(.*?)```', r'\1', text, flags=re.DOTALL)
        text = re.sub(r'`([^`]+)`', r'\1', text)
        
        # 2. 제목 기호 제거 (# ## ### 등)
        text = re.sub(r'^#{1,6}\s+', '', text, flags=re.MULTILINE)
        
        # 3. 리스트 마커 제거 (-, *, 숫자.)
        text = re.sub(r'^[\s]*[-*+]\s+', '', text, flags=re.MULTILINE)
        text = re.sub(r'^[\s]*\d+\.\s+', '', text, flags=re.MULTILINE)
        
        # 4. 강조 기호 제거 (**, __, ~~)
        text = re.sub(r'\*\*([^*]+)\*\*', r'\1', text)  # **bold**
        text = re.sub(r'__([^_]+)__', r'\1', text)      # __bold__
        text = re.sub(r'\*([^*]+)\*', r'\1', text)      # *italic*
        text = re.sub(r'_([^_]+)_', r'\1', text)        # _italic_
        text = re.sub(r'~~([^~]+)~~', r'\1', text)      # ~~strikethrough~~
        
        # 5. 구분선 제거 (---, ***, ___)
        text = re.sub(r'^[\s]*[-*_]{3,}[\s]*$', '', text, flags=re.MULTILINE)
        
        # 6. 링크 처리 ([텍스트](URL) -> 텍스트만)
        text = re.sub(r'\[([^\]]+)\]\([^\)]+\)', r'\1', text)
        
        # 7. 이미지 처리 (![alt](URL) -> alt 텍스트만)
        text = re.sub(r'!\[([^\]]*)\]\([^\)]+\)', r'\1', text)
        
        # 8. 이모지 제거 (유니코드 이모지 범위)
        # 일반적인 이모지 범위: U+1F300 ~ U+1F9FF, U+2600 ~ U+26FF, U+2700 ~ U+27BF
        # Windows에서도 작동하도록 패턴 수정
        try:
            emoji_pattern = re.compile(
                "["
                "\U0001F300-\U0001F9FF"  # 이모지 기호
                "\U00002600-\U000026FF"  # 기타 기호
                "\U00002700-\U000027BF"  # 딩뱃 기호
                "\U0001F600-\U0001F64F"  # 감정 이모지
                "\U0001F680-\U0001F6FF"  # 교통 및 지도 기호
                "\U0001F1E0-\U0001F1FF"  # 국기
                "\U0001F900-\U0001F9FF"  # 보조 기호
                "\U0001FA00-\U0001FAFF"  # 확장 기호
                "]+",
                flags=re.UNICODE
            )
            text = emoji_pattern.sub('', text)
        except Exception:
            # Windows 환경에서 유니코드 범위 문제가 있을 경우 대체 방법
            pass
        
        # 추가: 일반적인 이모지 문자 직접 제거 (Windows 호환성)
        # 이모지가 단일 문자로 인식되지 않는 경우를 대비
        common_emojis = ['📋', '📝', '💬', '🔍', '🤖', '✅', '⚠️', '🗑️', '📌', '🔗', '📊', '📈', '📉', '🎯', '💡', '🔥', '⭐', '🌟']
        for emoji in common_emojis:
            text = text.replace(emoji, '')
        
        # 9. 연속된 공백 정리
        text = re.sub(r'\n{3,}', '\n\n', text)  # 3개 이상의 줄바꿈을 2개로
        text = re.sub(r'[ \t]+', ' ', text)      # 연속된 공백을 하나로
        
        # 10. 앞뒤 공백 제거
        text = text.strip()
        
        return text
    
    def _split_documents(self, documents: List[Document]) -> List[Document]:
        """문서를 청크로 분할"""
        splits = self.text_splitter.split_documents(documents)
        logger.info(f"문서 분할: {len(documents)}개 → {len(splits)}개 청크")
        return splits
    
    def _normalize_doc_path(self, doc_path: str) -> str:
        """문서 경로 정규화 (docs/로 시작하도록)"""
        doc_path = str(doc_path).replace('\\', '/')
        if not doc_path.startswith('docs/'):
            doc_path = f'docs/{doc_path}'
        return doc_path
    
    def _extract_category(self, doc_path: str) -> Optional[str]:
        """
        문서 경로에서 카테고리 추출 (중첩 폴더 지원)
        
        Examples:
            docs/file.md → None (카테고리 없음)
            docs/category/file.md → "category"
            docs/category/subcategory/file.md → "category/subcategory"
            docs/a/b/c/file.md → "a/b/c"
        """
        doc_path = self._normalize_doc_path(doc_path)
        parts = Path(doc_path).parts
        
        # docs/file.md → None (최상위)
        if len(parts) <= 2:
            return None
        
        # docs/category/.../file.md → "category/..."
        # 마지막 부분(파일명) 제외, "docs" 제외
        category_parts = parts[1:-1]  # docs와 파일명 제외
        return "/".join(category_parts)
    
    def update_document(
        self,
        doc_path: str,
        content: str,
        subject: str,
        category: Optional[str] = None
    ):
        """
        문서 추가 또는 갱신
        
        Args:
            doc_path: 문서 경로 (예: "docs/example.md" 또는 "docs/배송문의/배송지연.md")
            content: 문서 내용
            subject: 주제
            category: 카테고리 (없으면 경로에서 추출)
        """
        doc_path = self._normalize_doc_path(doc_path)
        
        if category is None:
            category = self._extract_category(doc_path)
        
        logger.info(f"벡터 DB 갱신 시작: {doc_path} (카테고리: {category})")
        
        # 0. 마크다운 전처리 (임베딩 전 정제)
        cleaned_content = self._clean_markdown(content)
        logger.debug(f"마크다운 전처리: {len(content)}자 → {len(cleaned_content)}자")
        
        # 1. 기존 벡터 삭제
        try:
            collection = self.vectorstore._collection
            existing = collection.get(where={"doc_path": doc_path})
            if existing['ids']:
                self.vectorstore.delete(ids=existing['ids'])
                logger.info(f"기존 벡터 삭제: {len(existing['ids'])}개 청크")
        except Exception as e:
            logger.warning(f"기존 벡터 삭제 실패 (신규 문서일 수 있음): {e}")
        
        # 2. 새 벡터 추가
        metadata = {
            'doc_path': doc_path,
            'doc_name': Path(doc_path).name,
            'subject': subject,
            'updated_at': datetime.now().isoformat()
        }
        
        # category가 있을 때만 메타데이터에 추가
        if category:
            metadata['category'] = category
        
        document = Document(
            page_content=cleaned_content,
            metadata=metadata
        )
        
        splits = self._split_documents([document])
        if splits:
            self.vectorstore.add_documents(splits)
            logger.info(f"새 벡터 추가: {len(splits)}개 청크")
        
        logger.info(f"벡터 DB 갱신 완료: {doc_path}")
    
    def delete_document(self, doc_path: str):
        """
        문서 삭제
        
        Args:
            doc_path: 삭제할 문서 경로
        """
        doc_path = self._normalize_doc_path(doc_path)
        logger.info(f"벡터 DB 삭제 시작: {doc_path}")
        
        try:
            collection = self.vectorstore._collection
            existing = collection.get(where={"doc_path": doc_path})
            if existing['ids']:
                self.vectorstore.delete(ids=existing['ids'])
                logger.info(f"벡터 삭제 완료: {len(existing['ids'])}개 청크")
            else:
                logger.warning(f"삭제할 벡터 없음: {doc_path}")
        except Exception as e:
            logger.error(f"벡터 삭제 실패: {e}")
            raise
    
    def move_document(self, old_path: str, new_path: str):
        """
        문서 이동 (경로 변경)
        
        Args:
            old_path: 기존 경로
            new_path: 새 경로
        """
        old_path = self._normalize_doc_path(old_path)
        new_path = self._normalize_doc_path(new_path)
        
        logger.info(f"벡터 DB 이동 시작: {old_path} → {new_path}")
        
        try:
            collection = self.vectorstore._collection
            existing = collection.get(where={"doc_path": old_path})
            
            if not existing['ids']:
                logger.warning(f"이동할 벡터 없음: {old_path}")
                return
            
            # 메타데이터 업데이트
            new_category = self._extract_category(new_path)
            new_doc_name = Path(new_path).name
            
            # ChromaDB는 메타데이터만 업데이트 불가능하므로
            # 1. 기존 문서 내용 가져오기
            # 2. 삭제
            # 3. 새 경로로 재추가
            
            # 기존 청크들 가져오기
            metadatas = existing['metadatas']
            documents_data = existing['documents']
            
            # 삭제
            self.vectorstore.delete(ids=existing['ids'])
            logger.info(f"기존 벡터 삭제: {len(existing['ids'])}개 청크")
            
            # 새 경로로 재추가
            new_docs = []
            for doc_content, metadata in zip(documents_data, metadatas):
                new_metadata = {
                    'doc_path': new_path,
                    'doc_name': new_doc_name,
                    'subject': metadata.get('subject', ''),
                    'updated_at': datetime.now().isoformat()
                }
                
                # category가 있을 때만 메타데이터에 추가
                if new_category:
                    new_metadata['category'] = new_category
                
                new_doc = Document(
                    page_content=doc_content,
                    metadata=new_metadata
                )
                new_docs.append(new_doc)
            
            if new_docs:
                self.vectorstore.add_documents(new_docs)
                logger.info(f"새 경로로 벡터 추가: {len(new_docs)}개 청크")
            
            logger.info(f"벡터 DB 이동 완료: {old_path} → {new_path}")
            
        except Exception as e:
            logger.error(f"벡터 이동 실패: {e}")
            raise
    
    def update_category(self, doc_path: str, new_category: str):
        """
        문서 카테고리 변경 (폴더 이동)
        
        Args:
            doc_path: 문서 경로
            new_category: 새 카테고리
        """
        doc_path = self._normalize_doc_path(doc_path)
        doc_name = Path(doc_path).name
        new_path = f"docs/{new_category}/{doc_name}"
        
        self.move_document(doc_path, new_path)
    
    def rename_category(self, old_category: str, new_category: str):
        """
        카테고리 이름 변경 (폴더 이름 변경, 중첩 폴더 지원)
        
        Args:
            old_category: 기존 카테고리 (예: "배송문의" 또는 "배송문의/긴급")
            new_category: 새 카테고리 (예: "고객문의" 또는 "배송문의/urgent")
        
        Examples:
            rename_category("배송문의", "고객문의")
            → "배송문의/긴급" → "고객문의/긴급"
            → "배송문의/일반" → "고객문의/일반"
            
            rename_category("배송문의/긴급", "배송문의/urgent")
            → "배송문의/긴급" → "배송문의/urgent"
            → "배송문의/일반"은 변경 없음
        """
        logger.info(f"벡터 DB 카테고리 이름 변경: {old_category} → {new_category}")
        
        try:
            collection = self.vectorstore._collection
            all_data = collection.get()
            
            if not all_data['ids']:
                logger.warning("벡터 DB 비어있음")
                return
            
            # 변경할 문서 찾기
            docs_to_update = []
            for i, metadata in enumerate(all_data['metadatas']):
                doc_category = metadata.get('category')  # None 가능
                doc_path = metadata.get('doc_path', '')
                
                # category가 None이면 스킵 (최상위 문서는 카테고리 이름 변경 대상 아님)
                if doc_category is None:
                    continue
                
                # 정확히 일치하거나 prefix로 시작하는 경우
                if doc_category == old_category or doc_category.startswith(f"{old_category}/"):
                    # 새 카테고리 계산
                    if doc_category == old_category:
                        updated_category = new_category
                    else:
                        # "배송문의/긴급" → "고객문의/긴급"
                        suffix = doc_category[len(old_category):]  # "/긴급"
                        updated_category = new_category + suffix
                    
                    # 새 경로 계산
                    old_path = Path(doc_path)
                    doc_name = old_path.name
                    new_path = f"docs/{updated_category}/{doc_name}"
                    
                    docs_to_update.append({
                        'id': all_data['ids'][i],
                        'content': all_data['documents'][i],
                        'old_metadata': metadata,
                        'new_category': updated_category,
                        'new_path': new_path
                    })
            
            if not docs_to_update:
                logger.warning(f"변경할 카테고리 없음: {old_category}")
                return
            
            # 기존 청크 삭제
            ids_to_delete = [doc['id'] for doc in docs_to_update]
            self.vectorstore.delete(ids=ids_to_delete)
            logger.info(f"기존 벡터 삭제: {len(ids_to_delete)}개 청크")
            
            # 새 메타데이터로 재추가
            new_docs = []
            for doc_info in docs_to_update:
                old_meta = doc_info['old_metadata']
                new_metadata = {
                    'doc_path': doc_info['new_path'],
                    'doc_name': Path(doc_info['new_path']).name,
                    'subject': old_meta.get('subject', ''),
                    'updated_at': datetime.now().isoformat()
                }
                
                # category가 있을 때만 메타데이터에 추가
                if doc_info['new_category']:
                    new_metadata['category'] = doc_info['new_category']
                
                new_doc = Document(
                    page_content=doc_info['content'],
                    metadata=new_metadata
                )
                new_docs.append(new_doc)
            
            if new_docs:
                self.vectorstore.add_documents(new_docs)
                logger.info(f"새 카테고리로 벡터 추가: {len(new_docs)}개 청크")
            
            logger.info(f"카테고리 이름 변경 완료: {old_category} → {new_category}")
            
        except Exception as e:
            logger.error(f"카테고리 이름 변경 실패: {e}")
            raise
    
    def delete_category(self, category: str):
        """
        카테고리 전체 삭제 (폴더 삭제, 중첩 폴더 지원)
        
        Args:
            category: 삭제할 카테고리 (예: "배송문의" 또는 "배송문의/긴급")
        
        Examples:
            delete_category("배송문의") 
            → "배송문의", "배송문의/긴급", "배송문의/일반" 모두 삭제
            
            delete_category("배송문의/긴급")
            → "배송문의/긴급"만 삭제, "배송문의/일반"은 유지
        """
        logger.info(f"벡터 DB 카테고리 삭제 시작: {category}")
        
        try:
            collection = self.vectorstore._collection
            all_data = collection.get()
            
            if not all_data['ids']:
                logger.warning("벡터 DB 비어있음")
                return
            
            # 카테고리가 일치하거나 하위 카테고리인 청크 찾기
            ids_to_delete = []
            for i, metadata in enumerate(all_data['metadatas']):
                doc_category = metadata.get('category')  # None 가능
                
                # category가 None이면 스킵 (최상위 문서는 카테고리 삭제 대상 아님)
                if doc_category is None:
                    continue
                
                # 정확히 일치하거나 prefix로 시작하는 경우
                if doc_category == category or doc_category.startswith(f"{category}/"):
                    ids_to_delete.append(all_data['ids'][i])
            
            if ids_to_delete:
                self.vectorstore.delete(ids=ids_to_delete)
                logger.info(f"카테고리 삭제 완료: {len(ids_to_delete)}개 청크")
            else:
                logger.warning(f"삭제할 카테고리 없음: {category}")
                
        except Exception as e:
            logger.error(f"카테고리 삭제 실패: {e}")
            raise
    
    def get_document_info(self, doc_path: str) -> dict:
        """
        문서 정보 조회
        
        Returns:
            {"chunk_count": int, "category": str, "subject": str, "updated_at": str}
        """
        doc_path = self._normalize_doc_path(doc_path)
        
        try:
            collection = self.vectorstore._collection
            existing = collection.get(where={"doc_path": doc_path})
            
            if not existing['ids']:
                return {"chunk_count": 0}
            
            # 첫 번째 청크의 메타데이터 반환
            metadata = existing['metadatas'][0]
            return {
                "chunk_count": len(existing['ids']),
                "category": metadata.get('category'),
                "subject": metadata.get('subject'),
                "updated_at": metadata.get('updated_at')
            }
            
        except Exception as e:
            logger.error(f"문서 정보 조회 실패: {e}")
            return {"chunk_count": 0, "error": str(e)}
    
    def reembed_all_documents(self, docs_root: Optional[Path] = None) -> dict:
        """
        벡터 스토어의 모든 문서를 원본 파일에서 읽어 현재 설정으로 재임베딩
        - 원본 파일에서 내용을 읽어 현재 CHUNK_SIZE로 재분할
        - 메타데이터(doc_path, subject, category 등)는 유지
        - 원본 파일이 없는 경우 해당 벡터 삭제
        
        ⚠️ 주의: 기존 벡터를 삭제하고 재생성하므로 실패 시 데이터 손실 가능
        
        Args:
            docs_root: 문서 루트 디렉토리 (기본값: resource/docs)
        
        Returns:
            {"success": bool, "total_docs": int, "reembedded_docs": int, "deleted_docs": int, "failed_docs": list}
        """
        logger.warning("⚠️ 원본 파일에서 모든 문서 재임베딩 시작 (기존 벡터 삭제됨)")
        logger.info(f"현재 청크 설정: CHUNK_SIZE={self.chunk_size}, CHUNK_OVERLAP={self.chunk_overlap}")
        
        # docs_root 설정 (기본값: resource/docs)
        if docs_root is None:
            # shared.config에서 DOCS_DIR 가져오기
            try:
                from shared.config import DOCS_DIR
                docs_root = DOCS_DIR.resolve()
            except ImportError:
                docs_root = Path("resource/docs").resolve()
        
        logger.info(f"문서 루트 디렉토리: {docs_root}")
        
        try:
            # 1. 모든 데이터 가져오기
            collection = self.vectorstore._collection
            all_data = collection.get()
            
            if not all_data['ids']:
                logger.info("벡터 DB 비어있음, 재임베딩 불필요")
                return {"success": True, "total_docs": 0, "reembedded_docs": 0, "deleted_docs": 0, "failed_docs": []}
            
            total_chunks = len(all_data['ids'])
            logger.info(f"총 {total_chunks}개 청크 발견")
            
            # 2. 문서별로 그룹화 (doc_path 기준)
            docs_by_path = {}
            chunk_ids_by_path = {}
            
            for i, metadata in enumerate(all_data['metadatas']):
                doc_path = metadata.get('doc_path')
                if not doc_path:
                    logger.warning(f"doc_path 없는 청크 발견: {all_data['ids'][i]}")
                    continue
                
                if doc_path not in docs_by_path:
                    docs_by_path[doc_path] = metadata
                    chunk_ids_by_path[doc_path] = []
                
                chunk_ids_by_path[doc_path].append(all_data['ids'][i])
            
            total_docs = len(docs_by_path)
            logger.info(f"총 {total_docs}개 고유 문서 발견")
            
            # 3. 각 문서별로 원본 파일 읽기 및 재임베딩
            reembedded_docs = 0
            deleted_docs = 0
            failed_docs = []
            
            for idx, (doc_path, metadata) in enumerate(docs_by_path.items(), 1):
                try:
                    # doc_path: "docs/작품감상/애니메이션.md"
                    # 실제 파일 경로 계산
                    # doc_path에서 "docs/" 제거 후 docs_root와 결합
                    relative_path = doc_path
                    if relative_path.startswith("docs/"):
                        relative_path = relative_path[5:]  # "docs/" 제거
                    
                    file_path = docs_root / relative_path
                    
                    if not file_path.exists():
                        # 파일이 없으면 벡터 삭제
                        logger.warning(f"[{idx}/{total_docs}] 파일 없음, 벡터 삭제: {file_path}")
                        old_chunk_ids = chunk_ids_by_path[doc_path]
                        self.vectorstore.delete(ids=old_chunk_ids)
                        logger.info(f"  🗑️ {len(old_chunk_ids)}개 청크 삭제됨")
                        deleted_docs += 1
                        failed_docs.append({"doc_path": doc_path, "reason": "file_not_found", "action": "deleted"})
                        continue
                    
                    # 원본 파일 읽기
                    content = file_path.read_text(encoding='utf-8')
                    logger.info(f"[{idx}/{total_docs}] 파일 읽기: {doc_path} ({len(content)} bytes)")
                    
                    # 마크다운 전처리 (임베딩 전 정제)
                    cleaned_content = self._clean_markdown(content)
                    logger.debug(f"  마크다운 전처리: {len(content)}자 → {len(cleaned_content)}자")
                    
                    # 기존 청크 삭제
                    old_chunk_ids = chunk_ids_by_path[doc_path]
                    self.vectorstore.delete(ids=old_chunk_ids)
                    logger.debug(f"  기존 {len(old_chunk_ids)}개 청크 삭제")
                    
                    # 새 Document 생성 (메타데이터 유지)
                    # updated_at만 갱신
                    new_metadata = metadata.copy()
                    new_metadata['updated_at'] = datetime.now().isoformat()
                    
                    document = Document(
                        page_content=cleaned_content,
                        metadata=new_metadata
                    )
                    
                    # 현재 CHUNK_SIZE로 재분할
                    splits = self._split_documents([document])
                    
                    # 재임베딩 및 추가
                    if splits:
                        self.vectorstore.add_documents(splits)
                        logger.info(f"  ✅ 새 {len(splits)}개 청크로 재임베딩 완료")
                        reembedded_docs += 1
                    else:
                        logger.warning(f"  청크 분할 결과 없음")
                        failed_docs.append({"doc_path": doc_path, "reason": "no_chunks", "action": "skipped"})
                    
                    # 진행 상황 로깅 (10개마다)
                    if idx % 10 == 0:
                        logger.info(f"진행: {idx}/{total_docs} 문서 처리 완료")
                
                except Exception as e:
                    logger.error(f"[{idx}/{total_docs}] 문서 재임베딩 실패: {doc_path} - {e}")
                    failed_docs.append({"doc_path": doc_path, "reason": str(e), "action": "failed"})
            
            logger.info(f"✅ 재임베딩 완료: {reembedded_docs}/{total_docs} 문서 성공, {deleted_docs}개 삭제됨")
            if failed_docs:
                logger.warning(f"⚠️ 처리된 문서: {len(failed_docs)}개")
                for failed in failed_docs[:5]:  # 처음 5개만 로그
                    logger.warning(f"  - {failed['doc_path']}: {failed['reason']} ({failed['action']})")
            
            return {
                "success": True,
                "total_docs": total_docs,
                "reembedded_docs": reembedded_docs,
                "deleted_docs": deleted_docs,
                "failed_docs": failed_docs
            }
            
        except Exception as e:
            logger.error(f"❌ 재임베딩 실패: {e}", exc_info=True)
            return {"success": False, "error": str(e)}


# 싱글톤 인스턴스 (필요 시)
_vector_sync_instance: Optional[VectorDBSync] = None


def get_vector_sync(
    chroma_dir: Optional[Path] = None,
    embedding_model=None,
    **kwargs
) -> VectorDBSync:
    """
    VectorDBSync 싱글톤 인스턴스 반환
    
    Usage:
        from shared.utils.vector_sync import get_vector_sync
        
        sync = get_vector_sync(
            chroma_dir=Path("resource/chroma_db"),
            embedding_model=embedding
        )
    """
    global _vector_sync_instance
    
    if _vector_sync_instance is None:
        if chroma_dir is None or embedding_model is None:
            raise ValueError("첫 호출 시 chroma_dir와 embedding_model 필요")
        
        # VectorDBSync 인스턴스 생성
        _vector_sync_instance = VectorDBSync(
            chroma_dir=chroma_dir,
            embedding_model=embedding_model,
            **kwargs
        )
    
    return _vector_sync_instance

