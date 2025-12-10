"""
context_switcher 에이전트
이전 주제 맥락과 현재 대화를 비교하여 맥락 전환 여부 판단
"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '../..'))

from langchain_core.messages import AIMessage
from langchain_core.prompts import PromptTemplate
from langchain_core.output_parsers import StrOutputParser

from shared.model.llm import get_llm
from models import State
from utils.logger import logger


def context_switcher(state: State) -> State:
    """
    이전 주제 맥락과 현재 대화를 비교하여 맥락 전환 여부 판단
    
    Returns:
        context_switched: True면 맥락 전환, False면 맥락 유지
    """
    logger.info("=== CONTEXT SWITCHER 시작 ===")
    
    previous_subject = state.get("previous_subject")
    previous_category = state.get("previous_category")
    previous_docs_name = state.get("previous_docs_name")
    previous_dialog = state.get("previous_dialog")
    current_dialog = state.get("dialog", "")
    
    # 이전 맥락이 없으면 맥락 전환으로 간주 (첫 실행)
    if not previous_subject:
        logger.info("이전 맥락 없음 → 맥락 전환으로 판단")
        return {
            "context_switched": True,
            "messages": state["messages"] + [
                AIMessage("[CONTEXT_SWITCHER] 이전 맥락 없음 → 새 맥락 시작")
            ]
        }
    
    # 이전 맥락 정보 구성
    previous_context_info = f"""
이전 주제: {previous_subject}
이전 카테고리: {previous_category or '없음'}
이전 문서명: {previous_docs_name or '없음'}
"""
    
    # 이전 대화록이 있으면 추가
    if previous_dialog:
        # 대화록이 너무 길면 첫 500자 + (생략) + 마지막 500자 형식으로 표시
        if len(previous_dialog) > 1000:
            first_part = previous_dialog[:500]
            last_part = previous_dialog[-500:]
            dialog_preview = f"{first_part}\n\n... (중간 생략) ...\n\n{last_part}"
        else:
            dialog_preview = previous_dialog
        previous_context_info += f"""
이전 대화록:
{dialog_preview}
"""
    
    # 프롬프트
    prompt = PromptTemplate.from_template("""
당신은 대화의 맥락이 전환되었는지 유지되었는지 판단하는 전문가입니다.
현재의 대화 내용이 이전 대화로부터 이어질 수 있는 맥락인지 판단하세요.

이전 대화의 주제 맥락:
{previous_context}

현재 대화 내용:
{current_dialog}

**중요**: 이전 대화록이 제공된 경우, 이전 대화의 내용과 현재 대화의 내용을 비교하여 맥락이 이어지는지 판단하세요.

다음을 판단하세요:
1. 현재 대화가 이전 주제와 **동일한 맥락**에서 이어지는 대화인가요?
   - 같은 주제에 대한 추가 정보나 세부 내용인 경우 → 맥락 유지
   - 같은 주제이지만 세부 내용이 달라도, 전체적으로 같은 주제 범주에 속하는 경우 → 맥락 유지
2. 현재 대화가 **완전히 다른 주제**로 전환된 대화인가요?
   - 전혀 다른 주제로 바뀐 경우 → 맥락 전환

**중요 판단 기준:**
- 같은 주제의 연속 대화이지만 세부 내용이 달라도 → 맥락 유지
- 예: "배송 지연" 주제에서 "배송 지연 처리 방법" → 맥락 유지
- 예: "배송 지연" 주제에서 "제품 환불" → 맥락 전환

출력 형식 (정확히 따라주세요):
맥락: [유지 또는 전환]

예시 1 (맥락 유지):
맥락: 유지

예시 2 (맥락 전환):
맥락: 전환
    """)
    
    llm = get_llm()
    chain = prompt | llm | StrOutputParser()
    
    result = chain.invoke({
        "previous_context": previous_context_info,
        "current_dialog": current_dialog
    })
    
    logger.info(f"맥락 판단 결과:\n{result}")
    
    # 결과 파싱
    context_switched = True  # 기본값은 전환
    for line in result.split('\n'):
        line = line.strip()
        if line.startswith("맥락:"):
            value = line.replace("맥락:", "").strip()
            if value == "유지":
                context_switched = False
            elif value == "전환":
                context_switched = True
            break
    
    if context_switched:
        logger.info(f"🔄 맥락 전환 감지 → 새 주제로 진행")
    else:
        logger.info(f"✅ 맥락 유지 → 이전 주제({previous_subject}) 계속 사용")
    
    return {
        "context_switched": context_switched,
        "messages": state["messages"] + [
            AIMessage(f"[CONTEXT_SWITCHER] 맥락: {'전환' if context_switched else '유지'} (이전 주제: {previous_subject})")
        ]
    }

