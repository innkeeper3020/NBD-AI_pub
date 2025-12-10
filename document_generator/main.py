"""
메인 실행 파일
5초마다 Dialog DB에서 대화를 가져와 처리
"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from langchain_core.tracers.context import tracing_v2_enabled
import time
from dotenv import load_dotenv

load_dotenv()

from config import POLLING_INTERVAL_SECONDS, LANGCHAIN_TRACING_V2, LANGCHAIN_PROJECT
from shared.db_manager.redis_manager import redis_manager
from utils.logger import logger
from pipeline import process_dialog


def process_one_dialog():
    """
    큐에서 대화 하나를 가져와 처리
    작업이 완료될 때까지 반드시 완료
    """
    start_time = time.time()
    
    # 1. 더미 큐에서 대화 가져오기 (순수 transcript 문자열)
    dialog = redis_manager.dialog
    
    if not dialog:
        # 큐가 비어있을 때는 아무 로그도 출력하지 않음
        logger.debug("큐가 비어있음")
        return
    
    # 대화 수신 시에만 로그 출력
    logger.info("=" * 60)
    logger.info("📬 대화 수신")
    logger.info(f"   내용 길이: {len(dialog)}자")
    
    # 2. LangGraph 파이프라인 실행
    try:
        # LangSmith 추적 활성화된 컨텍스트에서 실행
        if LANGCHAIN_TRACING_V2:
            # 메타데이터를 태그로 포함
            tags = [
                "dialog_processing",
            ]
            with tracing_v2_enabled(
                project_name=LANGCHAIN_PROJECT,
                tags=tags
            ):
                result = process_dialog(dialog)
        else:
            result = process_dialog(dialog)
        
        logger.info(f"✅ 처리 완료")
        logger.info(f"   주제: {result['subject']}")
        logger.info(f"   문서: {result['origin_docs_name']}")
        logger.info(f"   기존 문서: {'예' if result['subject_exists'] else '아니오'}")
        
    except Exception as e:
        logger.error(f"❌ 처리 실패: {e}")
        redis_manager.push_dialog(dialog, top_priority=True)
        logger.exception(e)
        # TODO: 재시도 큐로 이동
    
    elapsed = time.time() - start_time
    logger.info(f"⏱️  소요 시간: {elapsed:.2f}초")
    logger.info("=" * 60)


def main():
    """
    메인 루프
    작업 완료 후 POLLING_INTERVAL_SECONDS 대기하고 다음 작업 시작
    """
    logger.info("🚀 Document Generator 시작")
    logger.info(f"   - 폴링 주기: {POLLING_INTERVAL_SECONDS}초 (작업 완료 후 대기)")
    if LANGCHAIN_TRACING_V2:
        logger.info(f"   - LangSmith 추적: 활성화 (프로젝트: {LANGCHAIN_PROJECT})")
    logger.info("-" * 60)
    
    try:
        while True:
            # 대화 하나 처리
            process_one_dialog()
            time.sleep(POLLING_INTERVAL_SECONDS)
            
    except KeyboardInterrupt:
        logger.info("\n⏹️  사용자 중단 (Ctrl+C)")
        logger.info("⏹️  Document Generator 종료")
    except Exception as e:
        logger.error(f"❌ 치명적 오류: {e}")
        logger.exception(e)
        raise


if __name__ == "__main__":
    main()

