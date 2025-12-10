"""
dialog_analyzer 에이전트
대화에서 키워드 추출 후 벡터 검색으로 관련 문서 찾기
"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '../..'))

from langchain_core.messages import AIMessage
from langchain_core.prompts import PromptTemplate
from langchain_core.output_parsers import StrOutputParser

from shared.model.llm import get_llm
from models import State
from tools import retrieve_similar_docs
from utils.logger import logger
from config import SIMILARITY_THRESHOLD


def dialog_analyzer(state: State) -> State:
    """
    1. 대화에서 핵심 키워드 추출 (LLM) - 1단계
    2. 이전 맥락 주제와 관련된 키워드가 있으면 핵심 키워드 중심으로 재추출 - 2단계
    3. 키워드로 벡터 검색
    4. 상위 5개 관련 문서 반환
    """
    logger.info("=== DIALOG ANALYZER 시작 ===")
    
    # 이전 맥락 정보 확인
    previous_subject = state.get("previous_subject")
    previous_dialog = state.get("previous_dialog", "")
    current_dialog = state.get("dialog", "")
    
    # 1단계: 기본 키워드 추출
    keyword_prompt = PromptTemplate.from_template("""
당신은 대화를 분석하여 핵심 키워드를 추출하는 전문가입니다.

대화 내용:
{transcript}

위 대화에서 **핵심 키워드나 짧게 요약된 문장 5~10개**를 추출하세요.
문서 검색에 사용될 것이므로 구체적이고 명확한 키워드나 요약 문장을 선택하세요.

출력 형식 (키워드나 요약 문장만, 쉼표로 구분):
키워드 또는 요약 문장1, 키워드 또는 요약 문장2, 키워드 또는 요약 문장3, ...

예시:
배송 지연, 주문 문의, 배송 지연 시 고객에게 주문 취소 요청, ...
    """)
    
    llm = get_llm()
    keyword_chain = keyword_prompt | llm | StrOutputParser()
    
    initial_keywords = keyword_chain.invoke({
        "transcript": current_dialog
    }).strip()
    
    logger.info(f"1단계 추출된 키워드: {initial_keywords}")
    
    # 2단계: 이전 맥락 주제와 관련성 판단 후, 관련이 있으면 핵심 키워드 중심으로 재추출
    keywords = initial_keywords
    
    if previous_subject:
        logger.info(f"이전 맥락 주제 존재: {previous_subject} → 2단계 관련성 판단 진행")
        
        refine_prompt = PromptTemplate.from_template("""
당신은 대화의 키워드를 분석하여 이전 맥락과의 연관성을 판단하고, 필요시 핵심 키워드를 재추출하는 전문가입니다.

이전 대화의 주제:
{previous_subject}

이전 대화록:
{previous_dialog}

현재 대화록에서 추출된 1단계 키워드:
{initial_keywords}

현재 대화 내용:
{transcript}


**작업 순서:**

1. **관련성 판단**: 
   위 1단계 키워드들을 분석하여, 이전 주제("{previous_subject}")와 **높은 관련이 있는 키워드**가 있는지 판단하세요.
   - 이전 주제와 직접적으로 연관되거나, 같은 맥락에서 이어지는 내용인지 확인하세요
   - 모든 키워드가 이전 주제와 큰 연관이 없다면, 기본 키워드를 그대로 사용하세요

2. **핵심 키워드 재추출** (이전 주제와 높은 관련이 있는 키워드가 있는 경우만):
   - 이전 주제와 관련이 높은 키워드들을 **핵심 키워드**로 식별하세요
   - 현재 대화록을 다시 분석하여, 이 핵심 키워드와 관련된 정보 위주로 **더 구체적이고 정확한 키워드**를 재추출하세요
   - 이전 주제와의 연속성을 고려하여, 맥락이 이어지는 부분에 집중하세요
   - 문서 검색에 최적화된 키워드 5~10개를 추출하세요

3. **출력 규칙**:
   - **이전 주제와 높은 관련이 있는 키워드가 있는 경우**: 재추출된 핵심 키워드만 출력 (쉼표로 구분)
   - **모든 키워드가 이전 주제와 큰 연관이 없는 경우**: 1단계 키워드를 그대로 출력 (변경 없음)

출력 예시 1 (관련 있는 경우 - 재추출):
배송 지연 처리 방법, 배송 지연 고객 대응, 배송 지연 환불 절차, ...

출력 예시 2 (관련 없는 경우 - 기본 키워드 그대로):
{initial_keywords}
        """)
        
        refine_chain = refine_prompt | llm | StrOutputParser()
        
        refined_keywords = refine_chain.invoke({
            "previous_subject": previous_subject,
            "previous_dialog": previous_dialog,
            "transcript": current_dialog,
            "initial_keywords": initial_keywords
        }).strip()
        
        # 재추출된 키워드가 기본 키워드와 다른 경우에만 사용
        if refined_keywords.strip() and refined_keywords != initial_keywords:
            keywords = refined_keywords
            logger.info(f"2단계 재추출된 핵심 키워드: {keywords}")
        else:
            keywords = initial_keywords
            logger.info("이전 주제와 관련 없음 → 1단계 기본 키워드 그대로 사용")
    else:
        logger.info("이전 맥락 없음 → 1단계 키워드만 사용")
    
    logger.info(f"최종 사용 키워드: {keywords}")
    
    # 3. 벡터 검색 (통합 검색 + 개별 검색)
    try:
        all_results = []  # 모든 검색 결과를 저장할 리스트
        
        # 3-1. 통합 검색: 모든 키워드를 한 문장으로 합쳐서 검색
        logger.info("통합 검색 실행: 모든 키워드 통합")
        combined_results = retrieve_similar_docs.invoke({
            "query": keywords,
            "top_k": 5,
            "threshold": SIMILARITY_THRESHOLD
        })
        all_results.extend(combined_results)
        logger.info(f"통합 검색 결과: {len(combined_results)}개")
        
        # 3-2. 개별 검색: 각 키워드를 개별적으로 검색
        # 키워드를 쉼표로 분리 (공백 제거)
        keyword_list = [kw.strip() for kw in keywords.split(',') if kw.strip()]
        
        if len(keyword_list) > 1:  # 키워드가 2개 이상일 때만 개별 검색
            logger.info(f"개별 검색 실행: {len(keyword_list)}개 키워드")
            for i, keyword in enumerate(keyword_list, 1):
                try:
                    individual_results = retrieve_similar_docs.invoke({
                        "query": keyword,
                        "top_k": 3,  # 개별 검색은 각각 3개씩
                        "threshold": SIMILARITY_THRESHOLD
                    })
                    all_results.extend(individual_results)
                    logger.debug(f"  키워드 {i}/{len(keyword_list)}: '{keyword}' → {len(individual_results)}개 결과")
                except Exception as e:
                    logger.warning(f"개별 키워드 '{keyword}' 검색 실패: {e}")
                    continue
            logger.info(f"개별 검색 완료: 총 {len(all_results)}개 결과 수집")
        
        # 3-3. 결과 통합 및 중복 제거 (doc_name 기준, 최고 유사도 점수 유지)
        doc_dict = {}  # doc_name을 키로 하는 딕셔너리
        for doc, score in all_results:
            doc_name = doc.metadata.get("doc_name", "unknown")
            # 이미 존재하는 문서면 더 높은 점수로 업데이트
            if doc_name not in doc_dict or score > doc_dict[doc_name]["score"]:
                doc_dict[doc_name] = {
                    "doc": doc,
                    "score": score
                }
        
        # 3-4. 유사도 점수 기준으로 정렬하여 상위 5개만 선택
        sorted_docs = sorted(
            doc_dict.values(),
            key=lambda x: x["score"],
            reverse=True
        )[:5]
        
        # 결과 포맷팅
        retrieved_docs = []
        for item in sorted_docs:
            doc = item["doc"]
            score = item["score"]
            retrieved_docs.append({
                "doc_name": doc.metadata.get("doc_name", "unknown"),
                "category": doc.metadata.get("category"),  # category 추가 (없으면 None)
                "subject": doc.metadata.get("subject", ""),
                "content": doc.page_content[:500],  # 500자 제한
                "score": score  # 유사도 점수 (0~1, 높을수록 유사)
            })
        
        # 문서 정보 로깅
        doc_logs = []
        doc_logs.append(f"벡터 검색 완료: 통합+개별 검색 결과 통합 후 상위 {len(retrieved_docs)}개 문서 선별")
        for i, doc in enumerate(retrieved_docs, 1):
            doc_logs.append(
                f"""  {i}. {doc['doc_name']} (유사도: {doc['score']:.3f})
--------------------------------
{doc['content'][:150]}
. . .
--------------------------------"""
            )
        if doc_logs:
            logger.info("\n".join(doc_logs))
    
    except Exception as e:
        logger.warning(f"벡터 검색 실패: {e}")
        logger.info("빈 벡터 DB또는 유사한 문서가 없음 - 새 주제로 진행")
        retrieved_docs = []
    
    # 메시지 구성
    keyword_info = f"키워드: {keywords}"
    if previous_subject and keywords != initial_keywords:
        keyword_info += f" (1단계: {initial_keywords[:50]}..., 2단계 재추출됨)"
    
    return {
        "keywords": keywords,
        "retrieved_docs": retrieved_docs,
        "messages": state["messages"] + [
            AIMessage(f"[DIALOG_ANALYZER] {keyword_info}, 검색된 문서: {len(retrieved_docs)}개")
        ]
    }

