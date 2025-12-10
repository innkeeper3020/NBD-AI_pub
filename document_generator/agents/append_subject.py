"""
append_in_exist_subject 에이전트
기존 문서에 새로운 대화 내용 추가/편집
"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '../..'))

from langchain_core.messages import AIMessage
from langchain_core.prompts import PromptTemplate
from langchain_core.output_parsers import StrOutputParser

from shared.model.llm import get_llm
from models import State
from utils.file_handler import load_docs, remove_insight_section
from utils.logger import logger


def append_in_exist_subject(state: State) -> State:
    """
    기존 문서에 새로운 대화 내용 반영
    """
    logger.info("=== APPEND IN EXIST SUBJECT 시작 ===")
    
    # 카테고리와 파일명 조합하여 경로 생성
    category = state.get("category")
    if category and category.strip():
        file_path = f"{category}/{state['origin_docs_name']}"
    else:
        file_path = state["origin_docs_name"]
    
    # 기존 문서 로드
    existing_content = load_docs(file_path)
    
    if not existing_content:
        logger.warning(f"문서 없음: {file_path}, 새 문서로 전환")
        # 문서가 없으면 new_subject처럼 동작
        from .new_subject import new_subject
        return new_subject(state)
    
    # AI Insight 섹션 제거 (나중에 재생성)
    content_without_insight = remove_insight_section(existing_content)
    
    prompt = PromptTemplate.from_template("""
당신은 기존 문서를 새로운 대화 내용을 반영하여 업데이트하는 전문가입니다.
대화의 흐름을 정리하는 것이 글쓰기의 목표로, 대화 내용을 종합하여 요약본으로 적기 보다는, 대화의 흐름을 따라가며 시간 흐름에 따라 체계적으로 정리하는 것이 중요합니다.
이후에 사용자가 작성된 문서를 보고 대화의 내용과 흐름을 복기하고, 중요 사항을 파악할 수 있도록 문서를 작성하는 서기관의 관점으로 작성하세요.
또한 당신의 출력은 바로 문서로 작성되니, 이 요청에 대한 별도의 대답(네, 알겠습니다, ~ 하겠습니다 등 당신이 나에게 하는 대답)은 응답에 포함 하지 말고, 오직 출력할 문서내용만 출력하세요.


기존 문서:
{existing_content}

새로운 대화:
{transcript}

작업 지침:
1. "주요 내용" 섹션에 새로운 정보를 자연스럽게 통합
2. "관련 대화" 섹션에 새 대화 흐름 추가 (화자정보는 생략하고 주요 대화 내용만 추가)
3. 중복 내용은 통합하되, 새로운 정보는 추가하고, 이전 정보는 유지할 필요 없는 내용이라면 삭제 및 통합
4. 기존 문서의 [new] 접두사는 제거하고, 새로 추가되는 내용은 해당 문단의 맨 앞 접두사로 [new]를 붙여서 추가
5. 기존 문서에 새로 추가되는 내용이라면, 해당 문단의 맨 앞 접두사로 [new]를 붙이거나 기존 [new] 접두사를 유지
6. [new] 접두사는 존재한다면 한 문단에 한번만 사용되도록 함
7. 모순되는 내용이 있다면 최신 정보를 우선하되 이전 정보도 언급
8. 전체 문서의 일관성과 가독성 유지
9. AI Insight 섹션삭제 (이미 삭제되었으나, 혹시 남아있다면 삭제)

업데이트된 전체 문서를 출력하세요.
    """)
    
    llm = get_llm()
    chain = prompt | llm | StrOutputParser()
    
    updated_content = chain.invoke({
        "existing_content": content_without_insight,
        "transcript": state["dialog"],
    })
    
    logger.info(f"문서 갱신 완료: {state['origin_docs_name']}")
    
    return {
        "docs_contents": updated_content,
        "messages": state["messages"] + [
            AIMessage(f"[APPEND] 기존 문서 갱신: {state['origin_docs_name']}")
        ]
    }

