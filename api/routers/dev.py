"""
개발용 API 라우터
"""
from fastapi import APIRouter, HTTPException
import os
from shared.model.api_models import CommonResponse
from shared.model.llm import reset_llm
from pathlib import Path
import shutil
import sys
from typing import Union

from shared.model.llm import get_llm
from shared.db_manager.redis_manager import redis_manager

router = APIRouter(prefix="/api/dev", tags=["dev"])

# main.py의 함수들을 임포트하기 위한 경로 설정
BASE_DIR = Path(__file__).parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))


@router.get("/generate_dialog")
async def generate_dialog(additional_order: Union[str, None] = None) -> CommonResponse:
    """
    더미 대화 생성 및 Redis Push (개발용)
    
    LLM을 사용하여 더미 대화를 생성하고 Redis 큐에 Push합니다.
    
    Args:
        additional_order (str): 추가적인 주문 정보
    
    Returns:
        CommonResponse:
            - data (dict): 생성된 대화 내용 및 길이
    """
    try:
        # 1. LLM으로 대화 생성
        llm = get_llm()
        
        # 추가 주문 사항 처리
        additional_instruction = ""
        if additional_order:
            additional_instruction = f"0. [최우선 반영] 추가 주문 사항: {additional_order} (이 내용을 반영하되, 아래 형식은 반드시 준수할 것)"

        prompt = f"""
다음 조건에 맞는 창의적이고 자연스러운 대화 스크립트를 작성하세요.

[조건]
{additional_instruction}
1. 화자 설정: 1~5명의 화자를 상황에 맞게 자유롭게 설정, 그러나 이 설정은 대화에서만 유효하며, 출력할 결과물에는 화자1, 화자2 와 같이 작성되어야 함.(예: 연구원 A/B/C, 친구1/2, 김대리/이과장 등).
2. 형식: 각 발화 사이에는 빈 줄 없이 바로 다음 줄로 이어져야 함.
3. 제약: 이 대화록은 대화 녹음을 STT한 것으로 가정한다. 따라서 문장부호나 기호 등은 포함될 수 없다.
4. 주제: 아래 예시를 포함하여 매우 다양하고 창의적인 상황을 스스로 설정할 것. 주제를 하나 선정했다면, 다른 주제와 섞지 말 것.
   - AI 분야 연구실에서 최신 논문이나 실험 결과에 대한 심도 깊은 학술적 토론
   - 점심 메뉴 고르기 같은 아주 평범한 일상 대화
   - 평범한 수다 떨다가 갑자기 기발한 스타트업 아이디어가 튀어나오는 상황
   - 판타지 소설 속 등장인물들의 대화
   - 미래 도시에서의 시민들의 대화
   - (그 외 당신이 상상할 수 있는 모든 다양한 상황)
5. 길이: 10~20턴 정도.
6. 출력: 오직 대화 내용만 출력할 것 (상황 설명, 서론, 결론, 번호 붙이기 등 제외).
7. 당신의 출력은 바로 문서로 작성되니, 이 요청에 대한 별도의 대답(네, 알겠습니다, ~ 하겠습니다 등 당신이 나에게 하는 대답)은 응답에 포함 하지 말고, 오직 출력할 스크립트만 출력할 것.

[예시 형식]
화자1: 이번 모델의 성능 향상이 꽤 인상적인데요?
화자2: 네, 특히 어텐션 메커니즘을 수정한 부분이 주효했던 것 같습니다.
화자3: 그래? 구체적으로 어떤 부분에서 로스가 줄어들었나?
화자4: 초반 수렴 속도가 2배 정도 빨라졌습니다.
"""
        
        response = llm.invoke(prompt)
        
        # AIMessage 객체면 content 추출 (Gemini, OpenAI 등)
        # 문자열이면 그대로 사용 (Ollama)
        dialog = response.content if hasattr(response, 'content') else str(response)
        
        # 2. Redis에 Push
        redis_manager.push_dialog(dialog)
        
        return CommonResponse(
            status="success",
            how_to_use='Redis 큐에 대화가 추가되었습니다.',
            data={
                "length": len(dialog),
                "full_content": dialog
            }
        )
        
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"대화 생성 실패: {str(e)}"
        )


@router.get("/reset_rag")
async def reset_rag() -> CommonResponse:
    """
    벡터 스토어의 모든 문서를 원본 파일에서 재임베딩 (개발용)
    
    - 원본 .md 파일에서 내용을 읽어 현재 CHUNK_SIZE로 재분할
    - 현재 임베딩 모델로 재임베딩
    - 메타데이터(doc_path, subject, category 등)는 유지
    - 백그라운드 작업으로 실행되어 즉시 응답 반환
    
    ⚠️ 주의: 기존 벡터를 삭제하고 재생성하므로 실패 시 데이터 손실 가능
    
    Returns:
        CommonResponse:
            - status: "started" (백그라운드 작업 시작됨)
            - how_to_use: 안내 메시지
    """
    try:
        from utils.vector_helper import get_vector_sync
        import logging
        from threading import Thread
        
        logger = logging.getLogger(__name__)
        
        def run_reembedding():
            """백그라운드에서 재임베딩 실행"""
            try:
                logger.info("🔄 재임베딩 백그라운드 작업 시작")
                sync = get_vector_sync()
                result = sync.reembed_all_documents()
                
                if result.get("success"):
                    logger.info(
                        f"✅ 재임베딩 완료: "
                        f"{result.get('reembedded_docs')}/{result.get('total_docs')} 문서 성공, "
                        f"{result.get('deleted_docs', 0)}개 삭제됨"
                    )
                    if result.get('failed_docs'):
                        logger.warning(f"⚠️ 처리된 문서: {len(result['failed_docs'])}개")
                        for failed in result['failed_docs'][:5]:
                            logger.warning(f"  - {failed['doc_path']}: {failed['reason']} ({failed.get('action', 'N/A')})")
                else:
                    logger.error(f"❌ 재임베딩 실패: {result.get('error', 'Unknown error')}")
            except Exception as e:
                logger.error(f"❌ 재임베딩 백그라운드 작업 실패: {e}", exc_info=True)
        
        # 백그라운드 스레드로 실행
        thread = Thread(target=run_reembedding, daemon=True)
        thread.start()
        
        return CommonResponse(
            status="started",
            how_to_use="벡터 스토어 재임베딩이 백그라운드에서 시작되었습니다. 로그를 확인하여 진행 상황을 모니터링하세요.",
            data={
                "message": "재임베딩 작업이 백그라운드에서 실행 중입니다.",
                "check_logs": "docker logs -f api"
            }
        )
        
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"재임베딩 시작 실패: {str(e)}"
        )

@router.get("/clear_context")
async def clear_context() -> CommonResponse:
    """
    Redis 주제 맥락 초기화 (개발용)
    """
    try:
        redis_manager.clear_context()
        return CommonResponse(
            status="success",
            data={
                "message": "Redis 주제 맥락이 초기화되었습니다.",
                "context": redis_manager.load_context()
            },
            how_to_use="Redis 주제 맥락이 초기화되었습니다.",
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Redis 초기화 실패: {str(e)}")