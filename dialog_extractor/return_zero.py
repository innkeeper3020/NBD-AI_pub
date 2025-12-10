"""
return_zero.py

Return Zero (VITO) API를 사용한 음성 인식 및 화자 분리 모듈

주요 기능:
1. 음성 파일 업로드 및 전사(STT) 요청
2. 화자 분리(Diarization) 적용
3. 폴링을 통한 비동기 작업 결과 조회
4. 결과를 '화자: 내용' 형식으로 포맷팅

"""

import requests
import json
import time
import os
import dotenv



# ============================================================
# API 인증 정보
# ============================================================
dotenv.load_dotenv()

CLIENT_ID = os.getenv("CLIENT_ID")
CLIENT_SECRET = os.getenv("CLIENT_SECRET")


# ============================================================
# 인증 함수
# ============================================================

def get_access_token() -> str:
    """
    Return Zero API 인증 토큰 발급
    
    OAuth 2.0 클라이언트 자격증명 방식으로 액세스 토큰을 요청한다.
    발급된 토큰은 API 요청 시 Authorization 헤더에 포함되어야 한다.
    
    Returns:
        str: 액세스 토큰 문자열
    
    Raises:
        Exception: 토큰 발급 실패 시 (네트워크 오류, 잘못된 자격증명 등)
    

    """
    try:
        resp = requests.post(
            "https://openapi.vito.ai/v1/authenticate",
            data={
                "client_id": CLIENT_ID,
                "client_secret": CLIENT_SECRET
            }
        )
        resp.raise_for_status()  # 4xx, 5xx 응답 시 예외 발생
        
        token = resp.json()['access_token']
        print("[인증] 액세스 토큰 발급 완료")
        return token
        
    except Exception as e:
        print(f"[오류] 토큰 발급 실패: {e}")
        raise


# ============================================================
# 메인 처리 함수
# ============================================================

def transcribe_file(file_path: str) -> str:
    """
    음성 파일을 텍스트로 변환하고 화자를 분리
    
    처리 단계:
        1. OAuth 토큰 발급
        2. 음성 파일 업로드 및 전사 요청
        3. 폴링을 통한 작업 완료 대기
        4. 결과를 '화자번호: 발화 내용' 형식으로 변환
    
    Args:
        file_path: 처리할 WAV 파일의 전체 경로
    
    Returns:
        str: 화자별로 정리된 대화 텍스트
            예시:
            화자0: 안녕하세요
            화자1: 반갑습니다
            화자0: 오늘 날씨가 좋네요
    
    Raises:
        Exception: 파일 업로드, API 호출, 또는 결과 조회 중 오류 발생 시
    
    Note:
        - Whisper 모델 사용 (다국어 지원)
        - 화자 분리(Diarization) 활성화
        - 폴링 간격: 2초
    """
    print(f"\n[Return Zero API] 전사 요청 시작")
    print(f"[파일] {file_path}")
    
    # 1. 인증 토큰 발급
    token = get_access_token()
    headers = {'Authorization': f'bearer {token}'}

    # 2. 전사 설정
    config = {
        "use_diarization": True,        # 화자 분리 활성화
        "model_name": "whisper",        # Whisper 모델 사용
        "language": "multi",            # 다국어 모드
        "language_candiates": ['ko', 'en']  # 주요 언어: 한국어, 영어
    }

    try:
        # 3. 파일 업로드 및 전사 요청
        with open(file_path, 'rb') as file:
            resp = requests.post(
                "https://openapi.vito.ai/v1/transcribe",
                headers=headers,
                data={'config': json.dumps(config)},
                files={'file': file}
            )
        
        resp.raise_for_status()
        transcribe_id = resp.json()['id']
        print(f"[작업 ID] {transcribe_id}")
        print(f"[상태] 전사 작업 대기 중...")

        # 4. 폴링 (작업 완료 대기)
        while True:
            # 작업 상태 조회
            check_resp = requests.get(
                f"https://openapi.vito.ai/v1/transcribe/{transcribe_id}",
                headers=headers
            )
            check_resp.raise_for_status()
            status_data = check_resp.json()
            
            status = status_data['status']
            
            if status == 'completed':
                # 작업 완료
                print("[완료] 전사 작업 완료")
                utterances = status_data['results']['utterances']
                return format_result(utterances)
            
            elif status == 'failed':
                # 작업 실패
                error_msg = status_data.get('msg', '알 수 없는 오류')
                raise Exception(f"전사 작업 실패: {error_msg}")
            
            # 대기 후 재시도
            time.sleep(2)

    except Exception as e:
        print(f"[오류] 전사 처리 중 오류 발생: {e}")
        raise


# ============================================================
# 결과 포맷팅 함수
# ============================================================

def format_result(utterances: list) -> str:
    """
    API 응답을 사람이 읽기 쉬운 형식으로 변환
    
    각 발화(utterance)를 '화자번호: 발화 내용' 형식으로 변환하고
    줄바꿈으로 구분하여 하나의 문자열로 반환한다.
    
    Args:
        utterances: API 응답의 발화 목록
            각 항목은 다음 구조를 가짐:
            {
                "spk": 0,  # 화자 번호
                "msg": "안녕하세요",  # 발화 내용
                "start_at": 1000,  # 시작 시간 (ms)
                "duration": 2000   # 지속 시간 (ms)
            }
    
    Returns:
        str: 포맷팅된 대화 텍스트
    
    Note:
        타임스탬프는 생략하고 화자와 내용만 기록한다.
        필요시 start_at, duration을 활용하여 타임스탬프를 추가할 수 있습니다.
    """
    formatted_lines = []
    
    for utt in utterances:
        speaker = utt.get('spk', 0)  # 화자 번호 (기본값: 0)
        msg = utt['msg']              # 발화 내용
        
        # "화자{번호}: {내용}" 형식으로 포맷팅
        formatted_lines.append(f"화자{speaker}: {msg}")
    
    # 줄바꿈으로 연결하여 최종 텍스트 생성
    result_text = "\n".join(formatted_lines)
    
    print(f"[결과] 총 {len(utterances)}개의 발화 처리 완료")
    
    return result_text