"""
new_subject 에이전트
새로운 주제에 대한 문서 생성
"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '../..'))

from langchain_core.messages import AIMessage
from langchain_core.prompts import PromptTemplate
from langchain_core.output_parsers import StrOutputParser

from shared.model.llm import get_llm
from models import State
from utils.file_handler import sanitize_filename
from utils.logger import logger


def new_subject(state: State) -> State:
    """
    새로운 주제의 문서 생성
    """
    logger.info("=== NEW SUBJECT 시작 ===")
    
    prompt = PromptTemplate.from_template("""
당신은 대화 내용을 체계적인 문서로 정리하는 전문가입니다.
대화의 흐름을 정리하는 것이 글쓰기의 목표로, 대화 내용을 종합하여 요약본으로 적기 보다는, 대화의 흐름을 따라가며 시간 흐름에 따라 체계적으로 정리하는 것이 중요합니다.
이후에 사용자가 작성된 문서를 보고 대화의 내용과 흐름을 복기하고, 중요 사항을 파악할 수 있도록 문서를 작성하는 서기관의 관점으로 작성하세요.
또한 당신의 출력은 바로 문서로 작성되니, 이 요청에 대한 별도의 대답(네, 알겠습니다, ~ 하겠습니다 등 당신이 나에게 하는 대답)은 응답에 포함 하지 말고, 오직 출력할 문서내용만 출력하세요.

다음 대화를 바탕으로 "{subject}" 주제의 문서를 작성하세요.

대화 내용:
{transcript}

문서 구조 (반드시 이 형식을 따르세요):

# {subject}

## 📋 개요
(이 대화에 대한 간단한 설명)

## 📋 대화 흐름
(대화의 흐름을 시간 흐름에 따라 체계적으로 정리, 화자정보는 생략하고 주요 대화 내용만 추가)
- (주요 대화 내용1)
- (주요 대화 내용2)
- ...

## 📝 주요 내용
(대화에서 추출한 핵심 내용을 구조화하여 작성)
- 핵심 사항 1
- 핵심 사항 2
- ...

## 💬 관련 대화
**요약:** (대화 요약, 화자정보는 생략하고 주요 대화 내용만 요약)

## 🔍 추가 정보
(필요한 경우 추가 정보나 참고사항)

---
""")
    
    llm = get_llm()
    chain = prompt | llm | StrOutputParser()
    
    docs_contents = chain.invoke({
        "subject": state["subject"],
        "transcript": state["dialog"],
    })
    
    # 파일명 생성
    filename = sanitize_filename(state["subject"])
    
    logger.info(f"새 문서 생성 완료: {filename}")
    
    return {
        "docs_contents": docs_contents,
        "origin_docs_name": filename,
        "messages": state["messages"] + [
            AIMessage(f"[NEW_SUBJECT] 새 문서 생성: {filename}")
        ]
    }

