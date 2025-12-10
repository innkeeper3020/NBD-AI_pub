"""
write 에이전트
마크다운 파일 저장 및 벡터 DB 갱신
"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '../..'))

from langchain_core.messages import AIMessage

from models import State
from utils.file_handler import save_docs
from utils.logger import logger
from tools import update_vector_db


def write(state: State) -> State:
    """
    문서 저장 및 벡터 DB 갱신
    """
    logger.info("=== WRITE 시작 ===")
    
    # 카테고리 가져오기 (없으면 None)
    category = state.get("category")
    
    # 1. 마크다운 파일 저장
    # category가 있으면 "category/filename.md", 없으면 "filename.md"
    if category and category.strip():
        file_path = f"{category}/{state['origin_docs_name']}"
    else:
        file_path = state["origin_docs_name"]
    
    save_docs(file_path, state["docs_contents"])
    
    # 2. 벡터 DB 갱신
    try:
        update_vector_db(
            doc_name=state["origin_docs_name"],
            category=category,  # None이면 최상위에 저장
            content=state["docs_contents"],
            subject=state["subject"]
        )
        logger.info("✅ 벡터 DB 갱신 완료")
    except Exception as e:
        logger.error(f"벡터 DB 갱신 실패: {e}")
        # 파일은 저장되었으므로 계속 진행
    
    logger.info(f"✅ 모든 저장 완료: {file_path}")
    
    return {
        "messages": state["messages"] + [
            AIMessage(f"[WRITE] 저장 완료: {file_path}")
        ]
    }

