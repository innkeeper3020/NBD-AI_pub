"""
subject_router 에이전트
대화를 분석하여 주제를 추출하고, 신규/기존 여부 판단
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
from utils.file_handler import list_existing_categories
from config import DEFAULT_CATEGORIES


def subject_router(state: State) -> State:
    """
    벡터 검색 결과를 바탕으로 주제를 추출하고 기존 문서 매칭
    이전 맥락 정보는 참고용으로만 제공되며, 벡터 검색 결과와 현재 대화 내용을 우선적으로 고려하여 판단
    """
    logger.info("=== SUBJECT ROUTER 시작 ===")
    
    # 맥락 정보 확인 (참고용으로만 사용, 강제 적용하지 않음)
    context_switched = state.get("context_switched", True)
    previous_subject = state.get("previous_subject")
    previous_category = state.get("previous_category")
    previous_docs_name = state.get("previous_docs_name")
    previous_dialog = state.get("previous_dialog")
    
    if previous_subject:
        context_status = "유지" if not context_switched else "전환"
        logger.info(f"이전 맥락 정보 (참고용): 주제={previous_subject}, 상태={context_status}")
        logger.info("이전 맥락 정보는 참고용이며, 벡터 검색 결과와 현재 대화 내용을 우선적으로 고려하여 판단합니다")
    
    # 기존 카테고리 목록 수집 (기본 + docs 폴더에 존재하는 폴더들)
    existing_categories = list_existing_categories()
    all_categories = list(set(DEFAULT_CATEGORIES + existing_categories))
    all_categories.sort()  # 정렬하여 일관성 유지
    
    logger.info(f"사용 가능한 카테고리: {', '.join(all_categories)}")
    
    # 벡터 검색 결과 활용
    retrieved_docs = state.get("retrieved_docs", [])
    
    if retrieved_docs:
        # 검색된 문서 정보 (유사도 점수 포함)
        docs_info = "\n".join([
            f'''<문서 {i}> 
문서명: {doc['doc_name']} 
주제: {doc['subject']}
유사도: {doc['score']:.2f}
내용: 
{doc['content']}
</문서 {i}>'''
            for i, doc in enumerate(retrieved_docs, 1)
        ])
        logger.info(f"벡터 검색 결과 활용: {len(retrieved_docs)}개 문서")
    else:
        # 벡터 검색 결과 없음 → 새 주제로 간주
        docs_info = "없음"
        logger.info("벡터 검색 결과 없음 → 새 주제로 판단")
    
    # 카테고리 목록 (기본 + 기존 폴더)
    categories_list = ", ".join(all_categories)
    
    # 이전 맥락 정보 (참고용)
    previous_context_info = ""
    if previous_subject:
        context_status = "유지" if not context_switched else "전환"
        previous_context_info = f"""
이전 대화의 맥락 정보 (참고용):
- 맥락 상태: {context_status}
- 이전 주제: {previous_subject}
- 이전 문서명: {previous_docs_name or '없음'}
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
- 이전 대화록:
{dialog_preview}
"""
        
        # 맥락 상태에 따른 안내 추가
        if not context_switched:
            previous_context_info += """
**참고**: 맥락이 유지된 것으로 판단되었습니다. 이전 주제와 관련된 연속 대화일 가능성이 높습니다.
다만, 벡터 검색 결과와 현재 대화 내용을 종합적으로 고려하여 최종 주제와 문서 매칭을 판단하세요.
이전 주제와 다르게 판단될 수도 있으므로, 벡터 검색 결과를 우선적으로 참고하세요.
"""
        else:
            previous_context_info += """
**참고**: 맥락이 전환된 것으로 판단되었습니다. 이전 주제와는 별개로 새로운 주제를 판단하세요.
다만 이전 대화록을 참고하여 전체적인 맥락을 이해하는 데 도움이 될 수 있습니다.
"""
    
    # 프롬프트
    prompt = PromptTemplate.from_template("""
당신은 대화를 분석하여 주제를 파악하고, 검색된 관련 문서들과 비교하여 새로운 주제인지 기존 문서에 추가할 내용인지 판단하는 전문가입니다.

**⚠️ 중요: 카테고리 필드에는 반드시 구체적인 카테고리명만 출력하세요. "새 카테고리", "새로운 카테고리" 같은 설명은 절대 사용하지 마세요.**

현재 대화 내용:
{transcript}

추출된 키워드(참고용):
{keywords}

{previous_context}

관련 문서 (벡터 검색 결과):
{docs_info}

다음을 판단하세요:
1. 이 대화의 핵심 주제는 무엇입니까? (간결한 제목으로)
   - **중요**: 이전 맥락 정보가 제공된 경우 참고하되, 벡터 검색 결과와 현재 대화 내용을 우선적으로 고려하세요
   - 맥락이 유지된 것으로 판단되었더라도, 실제 대화 내용이 다르면 새로운 주제로 판단할 수 있습니다
2. 위 검색된 문서 중 이 대화 내용과 관련된 문서가 있습니까?
   - **우선순위**: 벡터 검색 결과를 가장 우선적으로 고려하세요
   - 이전 문서명이 제공되었더라도, 벡터 검색 결과에서 더 관련성 높은 문서가 있으면 그것을 선택하세요
   - 있다면 가장 관련성이 높은 문서명을 선택(유사도와는 상관없이 관련성이 높은 문서명을 선택)
   - 없다면 "없음"
3. **새로운 문서인 경우에만**: 이 대화의 카테고리를 결정하세요.
   - **중요**: 카테고리는 벡터 검색 결과의 문서 카테고리나 현재 대화 내용을 기반으로 판단하세요
   - 이전 카테고리 정보는 참고용일 뿐이며, 현재 대화 내용에 맞는 카테고리를 새로 판단하세요
   - 기존 카테고리: {categories}
   - **옵션 1**: 기존 카테고리 중 하나를 그대로 선택 (정말 명확하게 속할 때만)
   - **옵션 2**: 새로운 카테고리를 만들 때는 **반드시 구체적인 카테고리명을 제시**하세요
     * 예: "아이디어", "업무", "코딩" 
     * ❌ 절대 "새 카테고리", "새_카테고리", "새로운 카테고리" 같은 설명만 출력하지 마세요
     * ✅ 반드시 실제 카테고리명을 한글로 작성하세요
   - **옵션 3**: "없음" (일회성이거나 애매한 경우, 최상위에 저장)
   - **중요**: 카테고리는 나중에 비슷한 내용들이 같은 폴더에 모일 수 있을 때만 생성하세요
   - 기존 문서에 매칭되는 경우 카테고리는 "자동"으로 설정됩니다

**카테고리 필드 출력 규칙 (절대적으로 지켜야 합니다):**
1. 카테고리 필드에는 반드시 **구체적인 카테고리명**이 들어가야 합니다
2. "새 카테고리", "새로운 카테고리", "새_카테고리" 같은 설명은 **유효한 값이 아닙니다**
3. 새 카테고리를 만들 때는 대화 내용을 분석하여 적절한 한글 카테고리명을 직접 제시하세요
4. 카테고리명은 한글로만 작성 (영어나 특수문자 사용 금지)
5. 기존 카테고리와 동일한 형식으로 작성 (예: "아이디어", "업무", "코딩")

출력 형식 (정확히 따라주세요):
주제: [주제명]
카테고리: [기존 카테고리명 또는 새로운 카테고리명(한글만) 또는 "없음" 또는 "자동"]
매칭: [기존 문서명 또는 "없음"]

**중요**: 카테고리 필드는 반드시 다음 중 하나여야 합니다:
- 기존 카테고리명 (예: "아이디어", "업무", "코딩")
- 새로운 구체적인 카테고리명 (예: "아이디어", "업무", "코딩")
- "없음"
- "자동"

❌ 절대 사용하지 마세요: "새 카테고리", "새로운 카테고리", "새_카테고리" 등

예시 1 (새 문서 - 기존 카테고리):
주제: 프로젝트 일정 논의
카테고리: 업무
매칭: 없음

예시 2 (새 문서 - 새 카테고리 생성):
주제: 고객 피드백 정리
카테고리: 고객피드백
매칭: 없음

예시 2-1 (잘못된 출력 - 절대 이렇게 하지 마세요):
주제: 고객 피드백 정리
카테고리: 새 카테고리  ← ❌ 잘못된 형식! 구체적인 카테고리명을 제시해야 합니다
매칭: 없음

예시 3 (새 문서 - 카테고리 불명확):
주제: 점심 메뉴 추천
카테고리: 없음
매칭: 없음

예시 4 (기존 문서 매칭):
주제: 배송 지연 후속 조치
카테고리: 자동
매칭: 배송_문의.md
    """)
    
    # LLM 실행
    llm = get_llm()
    chain = prompt | llm | StrOutputParser()
    
    result = chain.invoke({
        "transcript": state["dialog"],
        "keywords": state.get("keywords", ""),
        "previous_context": previous_context_info,
        "docs_info": docs_info,
        "categories": categories_list  # 기본 + 기존 폴더 모두 포함
    })
    
    logger.info(f"분석 결과:\n{result}")
    
    # 결과 파싱
    subject = "미분류"
    category_from_llm = None
    match = "없음"
    
    # 잘못된 카테고리 값 패턴 (필터링 대상)
    invalid_category_patterns = [
        "새 카테고리", "새로운 카테고리", "새_카테고리", 
        "new category", "new_category", "새 카테고리명"
    ]
    
    for line in result.split('\n'):
        line = line.strip()
        if line.startswith("주제:"):
            subject = line.replace("주제:", "").strip()
        elif line.startswith("카테고리:"):
            cat_value = line.replace("카테고리:", "").strip()
            # 잘못된 패턴 체크
            if any(pattern in cat_value for pattern in invalid_category_patterns):
                logger.warning(f"⚠️ 잘못된 카테고리 형식 감지: '{cat_value}' → '없음'으로 처리")
                category_from_llm = None
            # "없음" 또는 "자동"이 아니면 카테고리로 설정
            elif cat_value not in ["없음", "자동", ""]:
                category_from_llm = cat_value
        elif line.startswith("매칭:"):
            match = line.replace("매칭:", "").strip()
    
    # 매칭 검증 및 카테고리 결정
    category = None
    if retrieved_docs:
        valid_doc_names = [doc['doc_name'] for doc in retrieved_docs]
        subject_exists = match != "없음" and match in valid_doc_names
        
        # 기존 문서 매칭 시: 기존 문서의 카테고리 사용
        if subject_exists:
            for doc in retrieved_docs:
                if doc['doc_name'] == match:
                    category = doc.get('category')  # category가 없으면 None
                    break
    else:
        # 벡터 검색 결과 없음 → 무조건 새 문서
        subject_exists = False
    
    # 새 문서인 경우: LLM이 판단한 카테고리 사용
    if not subject_exists:
        category = category_from_llm
        
        # 새 카테고리인 경우 로그
        if category and category not in all_categories:
            logger.info(f"🆕 새 카테고리 생성: {category}")
    
    origin_docs_name = match if subject_exists else None
    
    logger.info(f"추출된 주제: {subject}")
    logger.info(f"기존 문서 매칭: {match} (존재={subject_exists})")
    logger.info(f"카테고리: {category or '없음 (최상위에 저장)'}")
    
    return {
        "subject": subject,
        "category": category,  # None이면 최상위에 저장
        "subject_exists": subject_exists,
        "origin_docs_name": origin_docs_name,
        "messages": state["messages"] + [
            AIMessage(f"[SUBJECT_ROUTER] 주제: {subject}, 카테고리: {category or '없음'}, 매칭: {match}")
        ]
    }


def subject_route_condition(state: State) -> str:
    """
    조건부 라우팅
    """
    if state["subject_exists"]:
        logger.info("→ 기존 문서 편집 루트")
        return "append_in_exist_subject"
    else:
        logger.info("→ 새 문서 생성 루트")
        return "new_subject"

