"""
데이터 모델 정의

State: LangGraph 상태
Task: 작업 이력 추적
"""

from typing import TypedDict, List, Optional, Literal
from pydantic import BaseModel, Field
from langchain_core.messages import AnyMessage


class Task(BaseModel):
    """에이전트 작업 추적"""
    
    agent: Literal[
        "dialog_analyzer",
        "context_switcher",
        "subject_router",
        "new_subject",
        "append_in_exist_subject",
        "AI_insight",
        "final_reviewer",
        "write"
    ] = Field(
        ...,
        description="""
        작업을 수행하는 agent의 종류.
        - dialog_analyzer: 대화에서 키워드 추출 및 벡터 검색
        - context_switcher: 이전 맥락과 현재 대화 비교하여 맥락 전환 여부 판단
        - subject_router: 대화에서 주제를 추출하고 신규/기존 여부 판단
        - new_subject: 새로운 주제에 대한 문서 생성
        - append_in_exist_subject: 기존 문서에 내용 추가/편집
        - AI_insight: AI 인사이트 생성 및 문서에 추가
        - final_reviewer: 최종 결과물 검토 및 교정
        - write: 마크다운 파일 저장 및 벡터 DB 갱신
        """
    )
    
    done: bool = Field(..., description="작업 완료 여부")
    description: str = Field(..., description="작업 설명")
    done_at: str = Field(default="", description="완료 시각")
    
    def to_dict(self):
        return {
            "agent": self.agent,
            "done": self.done,
            "description": self.description,
            "done_at": self.done_at
        }


class State(TypedDict):
    """LangGraph 상태 정의"""
    
    # 입력 데이터
    dialog: str                        # 원본 대화 transcript (순수 문자열)
    criteria: str                      # 대화가 수집된 맥락
    
    # RAG 검색 결과
    keywords: str                      # 추출된 키워드
    retrieved_docs: List[dict]         # 벡터 검색 결과 [{doc_name, content, score}, ...]
    
    # 분석 결과
    category: Optional[str]            # 카테고리 (없으면 최상위에 저장)
    subject: str                       # 추출된 주제
    subject_exists: bool               # 기존 주제 여부
    origin_docs_name: Optional[str]    # 기존 문서명 (있는 경우)
    
    # 맥락 관리
    previous_subject: Optional[str]     # 이전 실행의 주제
    previous_category: Optional[str]   # 이전 실행의 카테고리
    previous_docs_name: Optional[str]   # 이전 실행의 문서명
    previous_dialog: Optional[str]      # 이전 실행의 대화록
    context_switched: bool             # 맥락 전환 여부 (True: 전환됨, False: 유지됨)
    
    # 문서 내용
    docs_contents: str                 # 현재 문서 내용
    ai_insight: str                    # AI 인사이트
    
    # 메타데이터
    messages: List[AnyMessage]         # 에이전트 간 메시지
    task_history: List[Task]           # 작업 이력
