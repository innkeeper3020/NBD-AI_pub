"""
AI_insight 에이전트
AI 인사이트 생성하여 문서 끝에 추가
"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '../..'))

from datetime import datetime
from langchain_core.messages import AIMessage
from langchain_core.prompts import PromptTemplate
from langchain_core.output_parsers import StrOutputParser

from shared.model.llm import get_llm
from models import State
from utils.logger import logger


def ai_insight(state: State) -> State:
    """
    AI 인사이트 생성 및 문서에 추가
    """
    logger.info("=== AI INSIGHT 시작 ===")
    
    prompt = PromptTemplate.from_template("""
당신은 현재 사용자들의 대화와 그것을 요약/정리한 문서를 분석하여 추가로 제공해줄 만 한 정보나, 앞으로 확장 가능한 대화 진행 방향 등, 대화가 더 매끄럽게 진행될 수 있도록 첨언 사항을 제공하는 전문가입니다.

다음 관점에서 인사이트를 생성하세요:
1. **주요 발견사항**: 대화와 문서에서 발견된 패턴, 트렌드, 중요한 사실
2. **제안사항**: 개선이나 추가 조치가 필요한 부분
3. **대화 확장 방향**: 대화가 더 매끄럽고 창의적으로 맥락에 맞게 확장되어 진행될 수 있도록 확장 가능한 대화 진행 방향. 대화가 수집된 맥락에서 적절하고 확장 가능한 대화 진행 방향을 3~4개 작성하세요.
4. **주의사항**: 주의가 필요한 이슈나 잠재적 문제점
5. **(참고사항, 출력에는 미포함)대화가 수집된 맥락**: 대화가 수집된 맥락을 참고하여 그 분위기에 맞는 인사이트를 작성하세요. 만약 실제 대화의 분위기가 기술된 맥락과 상이하게 다르다면, 실제 대화의 분위기에 맞는 인사이트를 작성하세요.
각 섹션별로 너무 길지 않게 작성하세요. 전체 인사이트는 15줄 이내로 작성해야 합니다.

주제: {subject}

대화가 수집된 맥락: {criteria}

문서 내용:
{docs_contents}

원본 대화:
{transcript}


출력 형식 (정확히 따라주세요):

---
## 🤖 AI Insight

### 주요 발견사항
(내용을 구체적으로 작성)

### 제안사항
(실행 가능한 제안을 작성)

### 대화 확장 방향
(확장 가능한 대화 진행 방향을 2~3개 작성)

### 주의사항
(주의가 필요한 부분을 작성)

    """)
    
    llm = get_llm()
    chain = prompt | llm | StrOutputParser()
    
    insight = chain.invoke({
        "subject": state["subject"],
        "criteria": state["criteria"],
        "docs_contents": state["docs_contents"],
        "transcript": state["dialog"],
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    })
    
    # 문서 끝에 인사이트 추가
    final_docs = state["docs_contents"] + "\n\n" + insight
    
    logger.info("AI 인사이트 생성 완료")
    
    return {
        "docs_contents": final_docs,
        "ai_insight": insight,
        "messages": state["messages"] + [
            AIMessage("[AI_INSIGHT] 인사이트 생성 완료")
        ]
    }

