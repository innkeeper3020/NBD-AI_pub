"""
음성 파일 수신 및 처리를 위한 FastAPI 서버

주요 기능:
1. 라즈베리 파이로부터 WAV 파일 수신
2. 비동기 파일 저장
3. 백그라운드에서 LangGraph 파이프라인 실행
4. 즉시 클라이언트에 응답 반환

아키텍처:
- FastAPI: 비동기 웹 프레임워크
- Uvicorn: ASGI 서버
- BackgroundTasks: 파이프라인 비동기 실행
- LangGraph: STT → 가치 판단 → 저장 워크플로우
"""

import os
import uvicorn
import aiofiles
from fastapi import (
    FastAPI,
    Request,
    UploadFile,
    File,
    HTTPException,
    BackgroundTasks
)
from werkzeug.utils import secure_filename

# LangGraph 파이프라인 임포트
try:
    from dialog_extractor import app as langgraph_app
except ImportError as e:
    print("="*50)
    print("[치명적 오류] dialog_extractor.py를 찾을 수 없습니다")
    print(e)
    print("="*50)
    exit()


# ============================================================
# 서버 설정
# ============================================================

UPLOAD_FOLDER = 'upload_wavefile'  # 업로드된 파일 임시 저장 경로
ALLOWED_EXTENSIONS = {'wav'}        # 허용된 파일 확장자

# FastAPI 애플리케이션 인스턴스
app = FastAPI(
    title="대화 처리 서버",
    description="음성 파일 수신 및 자동 처리 API",
    version="1.0.0",
    prefix="/dialog",
    docs_url="/dialog/docs",
    openapi_url="/dialog/openapi.json"
)

# 업로드 디렉토리 생성 (없을 경우)
os.makedirs(UPLOAD_FOLDER, exist_ok=True)


# ============================================================
# 유틸리티 함수
# ============================================================

def allowed_file(filename: str) -> bool:
    """
    파일 확장자가 허용된 형식인지 검증
    
    Args:
        filename: 검증할 파일 이름
    
    Returns:
        bool: WAV 파일이면 True, 아니면 False
    """
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


# ============================================================
# 백그라운드 작업 함수
# ============================================================

def run_pipeline_in_background(filepath: str, filename: str):
    """
    백그라운드에서 LangGraph 파이프라인을 실행하는 함수
    
    FastAPI의 BackgroundTasks를 통해 별도 스레드에서 실행되므로
    메인 서버는 블로킹되지 않고 즉시 응답을 반환할 수 있음
    
    실행 단계:
        1. STT 및 화자 분리 (Return Zero API)
        2. LLM 기반 대화 가치 판단 (Gemini)
        3. 가치 있는 대화만 Redis Queue에 저장 작업 전송
    
    Args:
        filepath: 처리할 WAV 파일의 전체 경로
        filename: 파일 이름 (로깅용)
    
    Note:
        이 함수는 동기식으로 실행되지만, 백그라운드 스레드에서
        실행되므로 HTTP 응답을 지연시키지 않음
    """
    print(f"\n[백그라운드 작업] 시작 - 파일: {filename}")
    
    try:
        # LangGraph 초기 상태 설정
        initial_state = {"wav_file_path": filepath}
        
        # 파이프라인 실행 (동기식이지만 백그라운드 스레드에서 실행됨)
        final_state = langgraph_app.invoke(initial_state)
        
        # 결과 확인 및 로깅
        if final_state.get("error"):
            print(f"[백그라운드 작업] 오류 발생 - {filename}: {final_state['error']}")
        else:
            is_worthy = final_state.get('is_worthy')
            status = "저장 예정" if is_worthy else "폐기됨"
            # print(f"[백그라운드 작업] 완료 - {filename}: {status}")
                 
    except Exception as e:
        print(f"[백그라운드 작업] 예외 발생 - {filename}: {e}")


# ============================================================
# API 엔드포인트
# ============================================================

@app.get("/dialog")
async def index():
    """
    서버 상태 확인 엔드포인트
    
    Returns:
        dict: 서버 상태 메시지
    """
    return {
        "status": "running",
        "message": "음성 파일 처리 서버가 정상 작동 중입니다"
    }


@app.post("/dialog/upload")
async def upload_file(
    background_tasks: BackgroundTasks,
    audio: UploadFile = File(...)
):
    """
    라즈베리 파이로부터 음성 파일을 수신하는 엔드포인트
    
    처리 흐름:
        1. 파일 형식 검증 (WAV만 허용)
        2. 안전한 파일명 생성
        3. 비동기로 파일 시스템에 저장
        4. 백그라운드 작업으로 파이프라인 시작
        5. 클라이언트에 즉시 응답 반환
    
    Args:
        background_tasks: FastAPI의 백그라운드 작업 관리자
        audio: 업로드된 파일 객체 (multipart/form-data)
    
    Returns:
        dict: 처리 결과 메시지
            - message: 파일 수신 완료 메시지
    
    Raises:
        HTTPException(400): 파일 형식이 WAV가 아닐 경우
        HTTPException(500): 파일 저장 또는 작업 시작 중 오류 발생
    
    Note:
        이 함수는 파이프라인이 완료될 때까지 기다리지 않고
        파일 저장 직후 즉시 200 OK를 반환함 (논블로킹 방식)
    """
    # 파일 형식 검증
    if not allowed_file(audio.filename):
        raise HTTPException(
            status_code=400,
            detail="허용되지 않는 파일 형식입니다 (WAV 파일만 가능)"
        )
    
    # 안전한 파일명 생성 (보안 취약점 방지)
    filename = secure_filename(audio.filename)
    save_path = os.path.join(UPLOAD_FOLDER, filename)
    
    try:
        # 비동기 파일 저장
        async with aiofiles.open(save_path, 'wb') as out_file:
            content = await audio.read()
            await out_file.write(content)
        
        print(f"[파일 수신] 저장 완료: {save_path}")

        # 백그라운드 작업 등록
        background_tasks.add_task(
            run_pipeline_in_background,
            save_path,
            filename
        )
        
        print(f"[서버] 클라이언트 응답 반환 (백그라운드 처리 시작)")
        
        # 클라이언트에 즉시 응답
        return {
            "status": "success",
            "message": f"{filename} 파일 수신 완료 (백그라운드 처리 시작됨)",
            "filename": filename
        }

    except Exception as e:
        print(f"[오류] 파일 처리 중 오류 발생: {e}")
        raise HTTPException(
            status_code=500,
            detail="서버 내부 오류가 발생했습니다"
        )


# ============================================================
# 서버 실행
# ============================================================

if __name__ == "__main__":
    print("\n" + "="*50)
    print("FastAPI 서버 시작")
    print(f"주소: http://0.0.0.0:8000")
    print(f"업로드 폴더: {UPLOAD_FOLDER}")
    print("="*50 + "\n")
    
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=8000,
    )
