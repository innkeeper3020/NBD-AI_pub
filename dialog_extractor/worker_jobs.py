"""

Redis Queue(RQ) 워커가 실행하는 백그라운드 작업 정의

주요 기능:
1. 전사된 대화 텍스트를 Redis DB에 저장
2. 처리 완료 후 원본 음성 파일 삭제
3. 작업 성공/실패 상태 반환

아키텍처:
- Redis DB 0: Job Queue (작업 대기열)
- Redis DB 1: Data Storage (대화 텍스트 저장소)
- RQ Worker: 이 파일의 함수들을 백그라운드에서 실행

실행 방법:
    터미널에서 워커 프로세스 시작:
    $ rq worker default --worker-class rq.worker.SimpleWorker


"""

import os
import redis
from redis_manager import redis_manager


# # ============================================================
# # Redis 데이터 저장소 연결 (DB 1)
# # ============================================================

# try:
#     DATA_DB = redis.Redis(host=os.getenv("REDIS_HOST"), port=os.getenv("REDIS_PORT"), db=1)
#     DATA_DB.ping()
#     print("[워커] Redis Data Storage (db=1) 연결 완료")
# except Exception as e:
#     print(f"[오류] Redis (db=1) 연결 실패: {e}")
#     DATA_DB = None


# ============================================================
# RQ 작업 함수
# ============================================================

def save_text_job(file_path: str, final_text: str) -> dict:
    """
    대화 텍스트를 Redis에 저장하고 원본 파일을 삭제하는 작업
    
    이 함수는 RQ 워커에 의해 백그라운드에서 실행한다.
    메인 서버의 process_and_save_node에서 큐에 추가된 작업을
    비동기적으로 처리한다.
    
    처리 단계:
        1. Redis List(conversations_queue)에 텍스트 추가
        2. 원본 음성 파일 삭제
        3. 처리 결과 반환
    
    Args:
        file_path: 처리 완료 후 삭제할 원본 WAV 파일 경로
        final_text: Redis에 저장할 전사된 대화 텍스트
            형식: "화자0: 내용\n화자1: 내용\n..."
    
    Returns:
        dict: 작업 결과
            성공 시: {"status": "success"}
            실패 시: {"status": "error", "message": str}
    
    Redis 데이터 구조:
        Key: conversations_queue
        Type: List
        Value: 대화 텍스트들의 리스트 (FIFO 큐)
        
        웹 애플리케이션에서 LPOP 또는 LRANGE로 조회 가능
    
    Note:
        - RPUSH: 리스트의 오른쪽(끝)에 추가 (큐의 enqueue와 동일)
        - 파일 삭제는 저장 성공 후에만 수행한다
    """
    print(f"\n{'='*50}")
    print(f"[REDIS] 작업 시작")
    print(f"{'='*50}")
    print(f"[파일] {file_path}")

    try:
        # 1. Redis에 대화 텍스트 저장
        print("[저장] Redis List에 데이터 추가 중...")
        
        redis_manager.push_dialog(final_text)
        
        print("[완료] 데이터 저장 성공")
        
        # 저장된 내용 미리보기 (로깅용)
        preview = final_text[:150] + "..." if len(final_text) > 150 else final_text
        print(f"\n[미리보기]\n{'-'*50}")
        print(preview)
        print(f"{'-'*50}\n")

        # 2. 원본 음성 파일 삭제
        if os.path.exists(file_path):
            os.remove(file_path)
            print(f"[삭제] 원본 파일 삭제 완료: {file_path}")
        else:
            print(f"[경고] 파일이 이미 존재하지 않음: {file_path}")

        print(f"{'='*50}")
        print("[REDIS] 작업 완료")
        print(f"{'='*50}\n")
        
        return {"status": "success"}
        
    except Exception as e:
        print(f"[오류] 작업 처리 중 오류 발생: {e}")
        print(f"{'='*50}\n")
        return {
            "status": "error",
            "message": str(e)
        }