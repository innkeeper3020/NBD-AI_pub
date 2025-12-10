"""
LangGraph 파이프라인 정의
"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from langgraph.graph import StateGraph, START, END
from langchain_core.messages import SystemMessage

from models import State
from agents import (
    dialog_analyzer,
    context_switcher,
    subject_router,
    subject_route_condition,
    new_subject,
    append_in_exist_subject,
    ai_insight,
    final_reviewer,
    write
)
from shared.db_manager.redis_manager import redis_manager
from utils.logger import logger


# 그래프 빌더
graph_builder = StateGraph(State)

# 노드 추가
graph_builder.add_node("dialog_analyzer", dialog_analyzer)
graph_builder.add_node("context_switcher", context_switcher)
graph_builder.add_node("subject_router", subject_router)
graph_builder.add_node("new_subject", new_subject)
graph_builder.add_node("append_in_exist_subject", append_in_exist_subject)
graph_builder.add_node("ai_insight", ai_insight)
graph_builder.add_node("final_reviewer", final_reviewer)
graph_builder.add_node("write", write)

# 엣지 정의
graph_builder.add_edge(START, "dialog_analyzer")
graph_builder.add_edge("dialog_analyzer", "context_switcher")
graph_builder.add_edge("context_switcher", "subject_router")

# 조건부 분기
graph_builder.add_conditional_edges(
    "subject_router",
    subject_route_condition,
    {
        "new_subject": "new_subject",
        "append_in_exist_subject": "append_in_exist_subject"
    }
)

# 합류
graph_builder.add_edge("new_subject", "ai_insight")
graph_builder.add_edge("append_in_exist_subject", "ai_insight")
graph_builder.add_edge("ai_insight", "final_reviewer")
graph_builder.add_edge("final_reviewer", "write")
graph_builder.add_edge("write", END)

# 컴파일
graph = graph_builder.compile()

logger.info("LangGraph 파이프라인 초기화 완료")

# 그래프 시각화 이미지 생성
try:
    from pathlib import Path
    png_data = graph.get_graph().draw_mermaid_png()
    output_path = Path(__file__).parent / 'resource' / 'graph_visualization.png'
    with open(output_path, "wb") as f:
        f.write(png_data)
    logger.debug(f"📊 그래프 이미지 생성: {output_path}")
except Exception as e:
    logger.debug(f"그래프 이미지 생성 생략: {e}")


def process_dialog(dialog: str) -> dict:
    """
    대화 처리 파이프라인 실행
    
    Args:
        dialog: 대화 transcript 문자열
        
    Returns:
        처리 결과 상태
    """
    # 1. 이전 맥락 로드
    previous_context = redis_manager.load_context()
    previous_subject = previous_context.get("subject") if previous_context else None
    previous_category = previous_context.get("category") if previous_context else None
    previous_docs_name = previous_context.get("docs_name") if previous_context else None
    previous_dialog = previous_context.get("dialog") if previous_context else None
    
    if previous_context:
        dialog_length = len(previous_dialog) if previous_dialog else 0
        logger.info(f"이전 맥락 로드: 주제={previous_subject}, 카테고리={previous_category}, 문서={previous_docs_name}, 대화록={dialog_length}자")
    else:
        logger.info("이전 맥락 없음 (첫 실행 또는 맥락 초기화됨)")
    
    # 2. 상태 초기화 (맥락 정보 포함)
    state = State(
        dialog=dialog,
        criteria=redis_manager.criteria,
        keywords="",
        retrieved_docs=[],
        category=None,  # 카테고리 초기화
        subject="",
        subject_exists=False,
        origin_docs_name=None,
        docs_contents="",
        ai_insight="",
        messages=[SystemMessage("Document Generator 시작")],
        task_history=[],
        # 맥락 정보
        previous_subject=previous_subject,
        previous_category=previous_category,
        previous_docs_name=previous_docs_name,
        previous_dialog=previous_dialog,
        context_switched=True  # 기본값 (context_switcher에서 판단)
    )
    
    # 3. 그래프 실행
    result = graph.invoke(state)
    
    # 4. 현재 맥락 저장 (실행 완료 후)
    if result.get("subject"):
        redis_manager.save_context(
            subject=result.get("subject", ""),
            category=result.get("category"),
            docs_name=result.get("origin_docs_name"),
            dialog=dialog  # 현재 대화록 저장
        )
        logger.info(f"맥락 저장 완료: 주제={result.get('subject')}, 카테고리={result.get('category')}, 문서={result.get('origin_docs_name')}, 대화록={len(dialog)}자")
    
    return result

