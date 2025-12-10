# ------------------------------------------------------------
# 프로젝트 설정
# ------------------------------------------------------------
import os, sys
from pathlib import Path
os.chdir(os.path.dirname(os.path.abspath(__file__)))

BASE_DIR = Path(__file__).parent
PROJECT_ROOT_DIR = BASE_DIR.parent

GLOBAL_IMPORT_PATHS = [
    str(BASE_DIR), # docker container 기준 경로
    str(PROJECT_ROOT_DIR), # local 기준 경로
]
sys.path.extend(GLOBAL_IMPORT_PATHS)

# 환경변수 로드
# ------------------------------------------------------------
from dotenv import load_dotenv
load_dotenv(PROJECT_ROOT_DIR / '.env.local')  # 로컬 개발 환경 우선 (있으면)
load_dotenv(PROJECT_ROOT_DIR / '.env')        # 기본 환경변수 (.env.local에 없는 것만 로드)

import logging

# 로깅 설정
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s | %(levelname)s | %(name)s - %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)

# ------------------------------------------------------------
# 모듈 임포트
# ------------------------------------------------------------
from fastapi import FastAPI
import asyncio, shutil
from contextlib import asynccontextmanager

# ------------------------------------------------------------
# Lifespan 이벤트 핸들러
# ------------------------------------------------------------
# @asynccontextmanager
# async def lifespan(app: FastAPI):
#     """애플리케이션 시작/종료 시 실행되는 이벤트 핸들러"""
#     # 시작 시 실행
#     start_periodic_init_task()
#     print("[Startup] 주기적 리소스 초기화 태스크가 활성화되었습니다. /api/dev/periodic_init으로 제어 가능합니다.")
    
#     yield
    
#     # 종료 시 실행
#     stop_periodic_init_task()
#     print("[Shutdown] 주기적 리소스 초기화 태스크가 중지되었습니다.")

# ------------------------------------------------------------
# FastAPI 애플리케이션 설정
# ------------------------------------------------------------
app = FastAPI(
    title="NBD API",
    description="NBD API (development version)",
    version="0.0.1",
    docs_url="/api/docs",
    openapi_url="/api/openapi.json",
    # lifespan=lifespan,
)

# ------------------------------------------------------------
# 라우터 등록
# ------------------------------------------------------------
from routers import api, dev

app.include_router(api.router)
app.include_router(dev.router)


# ------------------------------------------------------------
# 주기적 리소스 초기화 (테스트용 - 쉽게 제거 가능)
# ------------------------------------------------------------
# _periodic_task = None
# _periodic_enabled = True  # 기본값: 활성화

# async def periodic_init_resource():
#     """1분마다 리소스 디렉터리를 백업 상태로 되돌립니다."""
#     global _periodic_enabled
#     while _periodic_enabled:
#         await asyncio.sleep(60)  # 1분 대기
#         if not _periodic_enabled:
#             break
#         try:
#             backup_path = Path('resource_backup')
#             resource_path = Path('resource')
            
#             if not backup_path.exists():
#                 print(f"[Periodic Init] 백업 디렉터리가 없습니다: {backup_path}")
#                 continue
            
#             print("[Periodic Init] 리소스 초기화 시작...")
            
#             # resource 내부의 모든 파일/디렉터리 삭제
#             for item in resource_path.iterdir():
#                 if item.is_dir():
#                     shutil.rmtree(item)
#                 else:
#                     item.unlink()
            
#             # resource_backup의 내용을 resource로 복사
#             for item in backup_path.iterdir():
#                 dst = resource_path / item.name
#                 if item.is_dir():
#                     shutil.copytree(item, dst)
#                 else:
#                     shutil.copy2(item, dst)
            
#             print("[Periodic Init] 리소스 초기화 완료!")
#         except Exception as e:
#             print(f"[Periodic Init] 에러 발생: {e}")

# def start_periodic_init_task():
#     """주기적 리소스 초기화 태스크 시작"""
#     global _periodic_task, _periodic_enabled
#     if _periodic_task is None or _periodic_task.done():
#         _periodic_enabled = True
#         _periodic_task = asyncio.create_task(periodic_init_resource())
#         print("[Periodic Init] 주기적 리소스 초기화 태스크 시작 (1분 간격)")
#         return True
#     return False

# def stop_periodic_init_task():
#     """주기적 리소스 초기화 태스크 중지"""
#     global _periodic_task, _periodic_enabled
#     if _periodic_task and not _periodic_task.done():
#         _periodic_enabled = False
#         _periodic_task.cancel()
#         print("[Periodic Init] 주기적 리소스 초기화 태스크 중지")
#         return True
#     return False

# def get_periodic_init_status():
#     """주기적 리소스 초기화 상태 조회"""
#     global _periodic_task, _periodic_enabled
#     return {
#         "enabled": _periodic_enabled,
#         "running": _periodic_task is not None and not _periodic_task.done()
#     }

# ------------------------------------------------------------

# ------------------------------------------------------------
# 서버 실행
# ------------------------------------------------------------
if __name__ == "__main__":
    import uvicorn
    if (PROJECT_ROOT_DIR / ".dockerenv").exists():
        port = 8000
    else:
        port = 8001
    uvicorn.run(app, host="0.0.0.0", port=port)
