"""
audio_recorder.py

실시간 음성 활동 감지(VAD) 기반 스마트 녹음 시스템

주요 기능:
1. 48kHz 마이크 입력을 16kHz로 다운샘플링
   - 하드웨어 샘플링 레이트와 모델 요구사항 사이의 변환
   - 3:1 비율로 다운샘플링하여 처리 효율성 향상
   
2. Silero VAD 모델을 이용한 실시간 음성 감지
   - 딥러닝 기반 음성/비음성 구분 (확률 0.0 ~ 1.0)
   - 이동 평균 필터로 노이즈 제거 및 안정성 향상
   
3. 음성 구간만 자동으로 녹음 (침묵 제외)
   - 침묵 구간은 버퍼링하지 않아 저장공간 절약
   - Pre-roll 기능으로 음성 시작 부분 누락 방지
   
4. 1분 단위 자동 분할 및 서버 전송
   - 60초마다 자동으로 파일 생성 및 업로드
   - 백그라운드 처리로 녹음 중단 없음
   
5. 음성 데이터 자동 증폭 (normalize)
   - 작은 소리를 자동으로 키워 STT 정확도 향상
   - 클리핑 방지를 위한 안전한 증폭 알고리즘
   
6. 3분 윈도우 기반 데이터 관리
   - 불필요한 데이터 자동 삭제로 메모리 효율화
   - 유의미한 음성만 서버로 전송

기술 스택:
- PyAudio: 실시간 마이크 입력 스트리밍
- Silero VAD: 딥러닝 기반 음성 활동 감지
- NumPy: 고속 오디오 신호 처리 및 변환
- Requests: HTTP 멀티파트 파일 업로드
- Threading: 논블로킹 백그라운드 파일 전송
- Torch: VAD 모델 추론 엔진

작동 원리:
    [마이크 48kHz] → [다운샘플링 16kHz] → [VAD 분석 (확률 계산)] 
    → [음성 구간 버퍼링 (침묵 제외)] → [1분 단위 WAV 저장] → [서버 전송 (재시도)]
    
성능 특성:
- 레이턴시: ~32ms (청크 크기에 의해 결정)
- 메모리: 최대 3분치 오디오 데이터 버퍼링
- 네트워크: 자동 재시도 및 연결 재사용으로 안정성 확보
"""

import pyaudio
import wave
import requests
import os
import threading
import queue
import numpy as np
import torch
import time
from datetime import datetime
from collections import deque
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry


# ============================================================
# 전역 설정
# ============================================================

# 서버 설정
SERVER_URL = "https://yourdomain.com/dialog/upload"  # 녹음된 오디오를 전송할 REST API 엔드포인트

# 녹음 시간 설정 (초 단위)
TARGET_DURATION = 60      # 목표 길이: 이 시간에 도달하면 자동으로 파일 저장 및 전송 트리거
CHECK_WINDOW = 180        # 검사 주기: 이 시간마다 축적된 데이터의 유지/삭제 여부 판단
MIN_KEEP_DURATION = 10    # 최소 보존 길이: CHECK_WINDOW 도달 시 이보다 짧으면 삭제 고려

# 샘플링 레이트 설정 (Hz)
MIC_RATE = 48000          # 마이크 하드웨어 샘플링 레이트 (입력 스트림의 실제 주파수)
VAD_RATE = 16000          # VAD 모델 요구 샘플링 레이트 (Silero VAD는 8k/16k 지원, 16k 사용)
                          # MIC_RATE를 VAD_RATE로 다운샘플링 (48000 / 16000 = 3:1)

# 오디오 포맷 설정
CHANNELS = 1              # 모노 (1채널) - VAD는 단일 채널만 지원
FORMAT = pyaudio.paInt16  # 16비트 부호 있는 정수 (-32768 ~ 32767)

# 청크 크기 설정 (샘플 단위)
VAD_CHUNK = 512           # VAD 모델 입력 단위 (16kHz 기준 약 32ms)
                          # 512 samples / 16000 Hz = 0.032초
MIC_CHUNK = VAD_CHUNK * 3 # 1536: 마이크에서 한 번에 읽는 샘플 수 (48kHz 기준 약 32ms)
                          # 다운샘플링 비율(3:1)을 고려하여 VAD_CHUNK의 3배

# Pre-roll 설정 (음성 감지 직전 데이터 포함)
PRE_RECORD_SECONDS = 0.5  # 음성 시작 전 0.5초를 버퍼에 보관
                          # 음성 감지 지연으로 인한 앞부분 누락 방지
PRE_BUFFER_LEN = int(VAD_RATE / VAD_CHUNK * PRE_RECORD_SECONDS)
                          # 16000 / 512 * 0.5 = 15.625 ≈ 15 청크

# VAD 평활화 윈도우
VAD_WINDOW_SIZE = 10      # 최근 10개 프레임의 VAD 확률 평균 계산
                          # 순간적인 노이즈로 인한 오탐지 방지
                          # 10 frames * 32ms = 320ms 이동 평균

# 전송 작업 큐 (생산자-소비자 패턴)
audio_queue = queue.Queue()  # 메인 스레드(생산자)와 워커 스레드(소비자) 간 데이터 전달
                             # (프레임 리스트, 파일명) 튜플을 저장


# ============================================================
# VAD 모델 로드
# ============================================================

print("[초기화] VAD 모델 로딩 중...")

# Silero VAD 모델 다운로드 및 초기화
# - torch.hub를 통해 사전 학습된 모델 자동 다운로드
# - 최초 실행 시 ~/.cache/torch/hub/에 모델 파일 저장
# - 이후 실행 시 캐시된 모델 재사용 (force_reload=False)
model, utils = torch.hub.load(
    repo_or_dir='snakers4/silero-vad',  # GitHub 저장소 주소
    model='silero_vad',                  # 모델 이름
    force_reload=False,                  # 캐시 활용 (네트워크 절약)
    onnx=False                           # PyTorch 모델 사용 (ONNX 아님)
)

print("[완료] VAD 모델 로드 완료")
# 모델 출력: 0.0 (침묵/노이즈) ~ 1.0 (명확한 음성) 확률값


# ============================================================
# 오디오 처리 함수
# ============================================================

def normalize_audio_data(frames):
    """
    오디오 데이터 정규화 및 증폭
    
    목적:
        - 작은 소리를 자동으로 증폭하여 STT(Speech-to-Text) 정확도 향상
        - 마이크 거리나 볼륨 설정에 상관없이 일정한 음량 유지
        - 과도한 증폭으로 인한 음질 왜곡(클리핑) 방지
    
    알고리즘:
        1. 현재 오디오의 최대 진폭(max_val) 계산
        2. 목표 진폭(target_peak = 30000)과 비교
        3. 증폭 비율 = target_peak / max_val
        4. 증폭 후 -32768 ~ 32767 범위로 클리핑
    
    Args:
        frames: 16kHz 오디오 프레임 리스트 (각 요소는 bytes 타입)
                예: [b'\x00\x01\x02...', b'\x03\x04\x05...', ...]
    
    Returns:
        bytes: 정규화된 오디오 데이터 (WAV 파일 저장 가능한 형식)
    
    예시:
        입력: 최대 진폭 3000인 조용한 음성
        출력: 최대 진폭 30000으로 증폭 (10배)
        
        입력: 최대 진폭 50인 거의 들리지 않는 소리
        출력: 그대로 반환 (노이즈로 판단하여 증폭하지 않음)
    """
    # 빈 프레임 예외 처리
    if not frames:
        return b''
    
    # 바이트 리스트 → 단일 NumPy 배열 변환
    # b''.join()으로 모든 청크를 하나의 바이트 스트림으로 합침
    # np.frombuffer()로 int16 배열로 해석
    audio_data = np.frombuffer(b''.join(frames), dtype=np.int16)
    if len(audio_data) == 0:
        return b''
    
    # 최대 진폭 계산 (절댓값 중 최댓값)
    # 예: [-1000, 500, -3000, 2000] → max_val = 3000
    max_val = np.max(np.abs(audio_data))
    
    # 너무 작은 소리는 노이즈로 간주하고 증폭하지 않음
    if max_val < 100:
        return audio_data.tobytes()

    # 증폭 배율 계산
    target_peak = 30000  # int16 최대값(32767)의 약 91%
                         # 여유를 두어 클리핑 최소화
    factor = target_peak / max_val if max_val > 0 else 1.0
    
    # 증폭 적용 (1.0보다 클 때만 = 소리가 작을 때만)
    if factor > 1.0:
        # int16 → float32로 변환 (오버플로우 방지)
        amplified_data = audio_data.astype(np.float32) * factor
        
        # int16 범위로 클리핑 (-32768 ~ 32767)
        # 클리핑 예: 35000 → 32767, -40000 → -32768
        amplified_data = np.clip(amplified_data, -32768, 32767)
        
        # float32 → int16으로 다시 변환
        audio_data = amplified_data.astype(np.int16)
    
    # NumPy 배열 → 바이트로 변환하여 반환
    return audio_data.tobytes()


def int2float(sound):
    """
    int16 오디오 데이터를 float32로 변환 (VAD 모델 입력 형식)
    
    배경:
        - Silero VAD 모델은 -1.0 ~ 1.0 범위의 float32 텐서를 요구
        - PyAudio는 -32768 ~ 32767 범위의 int16 데이터를 제공
        - 따라서 정규화가 필요함
    
    변환 공식:
        float_value = int16_value / 32768
        
    Args:
        sound: int16 NumPy 배열 (예: [100, -200, 500, -1000])
    
    Returns:
        np.ndarray: float32 배열, -1.0 ~ 1.0 범위
                   (예: [0.00305, -0.00610, 0.01526, -0.03052])
    
    예시:
        입력: np.array([32767, 0, -32768], dtype=np.int16)
        출력: np.array([1.0, 0.0, -1.0], dtype=np.float32)
    """
    # 최대 절댓값 계산 (정규화 기준)
    abs_max = np.abs(sound).max()
    
    # int16 → float32 타입 변환
    sound = sound.astype('float32')
    
    # 0이 아닌 경우에만 정규화 (ZeroDivisionError 방지)
    if abs_max > 0:
        sound *= 1/32768  # int16의 최대 절댓값으로 나눔
    
    # 다차원 배열을 1차원으로 압축 (VAD 모델 입력 형식)
    # 예: [[1, 2], [3, 4]] → [1, 2, 3, 4]
    sound = sound.squeeze()
    
    return sound


# ============================================================
# 백그라운드 작업 함수
# ============================================================

def send_audio_worker():
    """
    서버 전송 워커 스레드 (백그라운드 비동기 처리)
    
    역할:
        - 메인 녹음 루프와 독립적으로 파일 저장 및 HTTP 전송
        - 네트워크 지연이 실시간 녹음에 영향을 주지 않도록 분리
        - 전송 실패 시 자동 재시도로 안정성 확보
    
    동작 방식:
        1. audio_queue에서 (프레임 리스트, 파일명) 튜플 대기
        2. 튜플을 받으면 즉시 처리 시작
        3. 오디오 정규화 → WAV 저장 → HTTP POST → 파일 삭제
        4. 큐가 빌 때까지 반복
        5. None을 받으면 종료 (메인 스레드에서 전송하는 종료 신호)
    
    재시도 전략:
        - 총 3회 재시도 (최초 시도 + 3회 = 총 4번 시도)
        - 재시도 간격: 1초, 2초, 4초 (지수 백오프)
        - HTTP 500, 502, 503, 504 에러 시 자동 재시도
        - SSL 오류나 연결 끊김도 자동으로 복구 시도
    
    에러 처리:
        - 모든 예외를 캐치하여 프로그램 중단 방지
        - 전송 실패 파일은 자동 삭제 (디스크 정리)
        - 실패 원인을 로그로 출력하여 디버깅 지원
    
    성능 최적화:
        - requests.Session 사용으로 TCP 연결 재사용
        - Connection pooling으로 네트워크 오버헤드 감소
        - Connection: close 헤더로 EOF 에러 방지
    """
    # HTTP 세션 생성 (연결 재사용을 위한 핵심 객체)
    # - 같은 서버로의 여러 요청에서 TCP 연결을 재사용
    # - 헤더, 쿠키 등을 자동으로 관리
    session = requests.Session()
    
    # 재시도 전략 설정
    retries = Retry(
        total=3,                              # 최대 재시도 횟수
        backoff_factor=1,                     # 재시도 간격 계산: {backoff factor} * (2 ** {retry count})
                                              # 1회: 1초, 2회: 2초, 3회: 4초
        status_forcelist=[500, 502, 503, 504], # 이 HTTP 상태 코드에서만 재시도
                                               # 500: Internal Server Error
                                               # 502: Bad Gateway
                                               # 503: Service Unavailable
                                               # 504: Gateway Timeout
        allowed_methods=["POST"]               # POST 요청도 재시도 허용
                                               # (기본적으로 POST는 멱등성 없어 재시도 안 함)
    )
    
    # HTTP 어댑터에 재시도 전략 적용
    adapter = HTTPAdapter(max_retries=retries)
    session.mount("http://", adapter)   # http:// URL에 적용
    session.mount("https://", adapter)  # https:// URL에 적용
    
    print("[워커] 전송 스레드 준비 완료 (재전송 모드 ON)")

    # 무한 루프: 큐에서 작업을 계속 가져옴
    while True:
        # 블로킹 방식으로 큐에서 아이템 가져오기
        # 큐가 비어있으면 아이템이 들어올 때까지 대기
        item = audio_queue.get()
        
        # 종료 신호 감지 (메인 스레드에서 None을 전송)
        if item is None:
            break
        
        # 작업 데이터 언팩킹
        frames, filename = item
        
        try:
            # ========================================
            # 1단계: 오디오 데이터 정규화 (음량 증폭)
            # ========================================
            amplified_bytes = normalize_audio_data(frames)
            
            # ========================================
            # 2단계: WAV 파일로 저장
            # ========================================
            with wave.open(filename, 'wb') as wf:
                wf.setnchannels(CHANNELS)                                    # 채널 수 (1 = 모노)
                wf.setsampwidth(pyaudio.PyAudio().get_sample_size(FORMAT))  # 샘플 크기 (2 = 16bit)
                wf.setframerate(VAD_RATE)                                    # 샘플링 레이트 (16000Hz)
                wf.writeframes(amplified_bytes)                              # 실제 오디오 데이터 쓰기
            
            # 파일 길이 계산 및 로그 출력
            # 공식: (프레임 수 * 청크 크기) / 샘플링 레이트
            duration = len(frames) * VAD_CHUNK / VAD_RATE
            print(f"[전송 시작] {filename} (길이: {duration:.1f}초)")
            
            # ========================================
            # 3단계: 서버에 파일 전송 (재시도 포함)
            # ========================================
            with open(filename, 'rb') as f:
                # Connection: close 헤더 추가
                # - 서버가 응답 후 연결을 즉시 닫도록 명시
                # - "EOF occurred in violation of protocol" 에러 방지
                headers = {'Connection': 'close'}
                
                # HTTP POST 요청으로 파일 업로드
                response = session.post(
                    SERVER_URL,                        # 업로드 엔드포인트
                    files={'audio': (filename, f)},    # 멀티파트 폼 데이터 (파일 이름, 파일 객체)
                    headers=headers,                   # 커스텀 헤더
                    verify=False,                      # SSL 인증서 검증 비활성화
                                                       # (자체 서명 인증서 사용 시 필요)
                    timeout=(10, 120)                  # 타임아웃 (연결 10초, 전송 120초)
                )
                
                # HTTP 에러 발생 시 예외 발생 (4xx, 5xx)
                # 재시도 로직이 실패한 경우 여기서 예외 발생
                response.raise_for_status()
            
            # ========================================
            # 4단계: 로컬 파일 삭제 (디스크 정리)
            # ========================================
            if os.path.exists(filename):
                os.remove(filename)
            
            print(f"[전송 완료] {filename}")
            
        except Exception as e:
            # 모든 예외 캐치 (네트워크 오류, 파일 I/O 오류 등)
            print(f"[워커 오류] {filename} 전송 실패: {e}")
            
            # 실패한 파일도 삭제 (디스크 용량 관리)
            # 필요시 실패 파일을 별도 디렉터리로 이동하는 로직 추가 가능
            if os.path.exists(filename):
                os.remove(filename)
                
        finally:
            # 큐 작업 완료 신호 (queue.join()과 함께 사용)
            audio_queue.task_done()
    
    # 루프 종료 후 세션 정리
    # - 열려있는 모든 연결 닫기
    # - 리소스 해제
    session.close()
    print("[워커] 전송 스레드 종료")


# ============================================================
# 메인 녹음 함수
# ============================================================

def record_advanced_48k():
    """
    48kHz 마이크 입력을 16kHz로 다운샘플링하여 VAD 기반 스마트 녹음
    
    전체 흐름:
        [하드웨어] → [샘플링] → [다운샘플링] → [VAD 분석] → [버퍼링] → [저장] → [전송]
    
    핵심 알고리즘:
        1. 실시간 스트리밍: 마이크에서 48kHz 데이터를 32ms마다 읽음
        2. 다운샘플링: 3:1 비율로 16kHz 변환 (VAD 모델 요구사항)
        3. VAD 분석: 각 청크의 음성 확률 계산 (0.0 ~ 1.0)
        4. 평활화: 최근 10개 프레임의 이동 평균으로 노이즈 제거
        5. Pre-roll: 음성 감지 전 0.5초를 항상 버퍼에 유지
        6. 선택적 녹음: 음성 구간만 버퍼에 저장 (침묵은 제외)
        7. 자동 분할: 1분 도달 시 자동 저장 및 전송
        8. 데이터 관리: 3분마다 불필요한 데이터 정리
    
    상태 변수:
        - is_speaking: 현재 음성 중인지 여부 (True/False)
        - last_speech_time: 마지막 음성 감지 시각 (초 단위 타임스탬프)
        - window_start_time: 3분 윈도우 시작 시각
    
    버퍼:
        - pre_buffer: 순환 버퍼 (deque), 고정 길이 15개 청크 (~0.5초)
        - vad_history: 순환 버퍼 (deque), 고정 길이 10개 VAD 확률값
        - speech_buffer: 동적 리스트, 실제 음성 데이터 저장 (가변 길이)
    
    종료 조건:
        - Ctrl+C (KeyboardInterrupt) 감지 시 안전하게 종료
        - 스트림 정리 및 워커 스레드 종료 신호 전송
    """
    # PyAudio 인스턴스 생성
    audio = pyaudio.PyAudio()
    
    # ========================================
    # 마이크 스트림 초기화
    # ========================================
    try:
        stream = audio.open(
            format=FORMAT,                # pyaudio.paInt16 (16비트 정수)
            channels=CHANNELS,            # 1 (모노)
            rate=MIC_RATE,                # 48000 (하드웨어 샘플링 레이트)
            input=True,                   # 입력 모드 (녹음)
            input_device_index=2,         # 마이크 장치 번호
                                          # 시스템마다 다름. 확인 방법:
                                          # for i in range(audio.get_device_count()):
                                          #     print(i, audio.get_device_info_by_index(i))
            frames_per_buffer=MIC_CHUNK   # 1536 샘플 (약 32ms)
        )
    except Exception as e:
        print(f"[오류] 마이크 초기화 실패: {e}")
        print("      마이크가 연결되어 있는지 확인하세요.")
        print("      또는 input_device_index 값을 변경해보세요.")
        return

    print(f"\n{'='*60}")
    print(f"[녹음 시작] 입력: {MIC_RATE}Hz → 변환: {VAD_RATE}Hz")
    print(f"[설정] 청크: {MIC_CHUNK}샘플 (~{MIC_CHUNK/MIC_RATE*1000:.1f}ms)")
    print(f"[설정] Pre-roll: {PRE_RECORD_SECONDS}초, VAD 평활화: {VAD_WINDOW_SIZE}프레임")
    print(f"{'='*60}\n")

    # ========================================
    # 백그라운드 워커 스레드 시작
    # ========================================
    # daemon=True: 메인 스레드 종료 시 워커도 자동 종료
    threading.Thread(target=send_audio_worker, daemon=True).start()

    # ========================================
    # 버퍼 초기화
    # ========================================
    # Pre-roll 버퍼: 최근 0.5초의 오디오를 항상 유지
    # maxlen 설정으로 자동으로 오래된 데이터 삭제 (FIFO 큐)
    pre_buffer = deque(maxlen=PRE_BUFFER_LEN)  # 약 15개 청크
    
    # VAD 확률 히스토리: 최근 10개 프레임의 확률값 저장
    # 초기값을 0.0으로 채워서 처음 10프레임 동안 안정적인 평균 계산
    vad_history = deque([0.0] * VAD_WINDOW_SIZE, maxlen=VAD_WINDOW_SIZE)
    
    # 실제 음성 데이터 저장소 (가변 길이 리스트)
    speech_buffer = []

    # ========================================
    # 타이밍 변수 초기화
    # ========================================
    window_start_time = time.time()  # 3분 윈도우 시작 시각 (UNIX 타임스탬프)
    last_speech_time = 0             # 마지막 음성 감지 시각 (초기값 0 = 아직 음성 없음)
    is_speaking = False              # 현재 음성 상태 플래그

    # ========================================
    # 메인 녹음 루프
    # ========================================
    while True:
        try:
            # ============================================================
            # 1단계: 마이크에서 48kHz 데이터 읽기
            # ============================================================
            # - MIC_CHUNK(1536) 샘플 읽기 → 약 32ms 분량
            # - exception_on_overflow=False: 버퍼 오버플로우 시에도 프로그램 중단 안 함
            #   (CPU 부하가 높을 때 일시적으로 발생 가능)
            raw_data = stream.read(MIC_CHUNK, exception_on_overflow=False)
            
            # ============================================================
            # 2단계: 48kHz → 16kHz 다운샘플링 (핵심 변환!)
            # ============================================================
            # 바이트 스트림 → NumPy int16 배열
            # 예: b'\x00\x01\x02\x03...' → [256, 770, ...]
            data_int16_48k = np.frombuffer(raw_data, dtype=np.int16)
            
            # 3:1 다운샘플링 (매 3번째 샘플만 선택)
            # [0, 1, 2, 3, 4, 5, 6, 7, 8, ...] → [0, 3, 6, ...]
            # 1536 샘플 → 512 샘플
            # 이는 간단한 데시메이션 (decimation) 방식
            # 주의: Anti-aliasing 필터 없음 (실시간 처리 우선)
            data_int16_16k = data_int16_48k[::3]
            
            # NumPy 배열 → 바이트 스트림 (버퍼 저장용)
            data_16k_bytes = data_int16_16k.tobytes()
            
            # ============================================================
            # 3단계: Pre-roll 버퍼에 저장
            # ============================================================
            # 음성 감지 전에도 항상 최근 0.5초를 유지
            # 이유: VAD가 음성을 감지하는 순간에는 이미 음성이 시작된 후이므로
            #       시작 부분이 잘릴 수 있음. Pre-roll로 이를 방지
            pre_buffer.append(data_16k_bytes)

            # ============================================================
            # 4단계: VAD 확률 계산 (음성 감지)
            # ============================================================
            # int16 → float32 변환 (VAD 모델 입력 형식)
            audio_float32 = int2float(data_int16_16k)
            
            # Silero VAD 모델 추론
            # 입력: float32 NumPy 배열, 샘플링 레이트
            # 출력: 음성일 확률 (0.0 ~ 1.0의 스칼라 값)
            #   0.0에 가까움 → 침묵/노이즈
            #   1.0에 가까움 → 명확한 음성
            raw_prob = model(torch.from_numpy(audio_float32), VAD_RATE).item()
            
            # 이동 평균으로 노이즈 제거 (평활화)
            # 이유: 순간적인 노이즈로 인한 오탐지 방지
            # 예: [0.1, 0.9, 0.2] → 평균 0.4 (단일 노이즈 0.9 무시)
            vad_history.append(raw_prob)
            smoothed_prob = sum(vad_history) / len(vad_history)

            # ============================================================
            # 5단계: 음성 감지 및 버퍼링
            # ============================================================
            if smoothed_prob > 0.5:  # 음성 감지 임계값 (0.5 = 50% 확률)
                                     # 조정 가능: 높이면 더 확실한 음성만, 낮추면 더 민감하게
                
                # 마지막 음성 감지 시각 갱신
                last_speech_time = time.time()
                
                # 음성 시작 감지 (이전 프레임까지는 침묵이었음)
                if not is_speaking:
                    is_speaking = True
                    print("\n[대화 감지] 녹음 시작", end="")
                    
                    # Pre-roll 버퍼의 모든 데이터를 speech_buffer로 이동
                    # 이를 통해 음성 시작 부분이 잘리지 않음
                    speech_buffer.extend(pre_buffer)
                
                # 현재 프레임을 speech_buffer에 추가
                speech_buffer.append(data_16k_bytes)
                
            else:
                # 침묵 구간: speech_buffer에 추가하지 않음
                # (침묵은 저장하지 않아 용량 절약)
                
                # 음성 종료 감지
                if is_speaking:
                    is_speaking = False
                    print(" [대화 종료]", end="")

            # ============================================================
            # 6단계: 1분 도달 시 자동 저장 및 전송
            # ============================================================
            # 현재 버퍼에 저장된 오디오 길이 계산
            # 공식: (프레임 수 * 프레임당 샘플 수) / 샘플링 레이트
            # 예: (1875 * 512) / 16000 = 60.0초
            current_duration = len(speech_buffer) * VAD_CHUNK / VAD_RATE
            
            if current_duration >= TARGET_DURATION:  # 60초 이상
                # 타임스탬프 기반 파일명 생성
                # 예: final_20231207_143052.wav
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                filename = f"final_{timestamp}.wav"
                
                # 큐에 전송 작업 추가 (백그라운드 워커가 처리)
                # list()로 복사하여 전달 (원본 버퍼는 초기화될 예정)
                audio_queue.put((list(speech_buffer), filename))
                print(f"\n[완료] 1분 데이터 전송 예약: {filename}")
                
                # 버퍼 및 타이밍 변수 초기화 (새로운 녹음 시작)
                speech_buffer = []
                window_start_time = time.time()
                last_speech_time = 0

            # ============================================================
            # 7단계: 3분 윈도우 체크 (데이터 유지/폐기 판단)
            # ============================================================
            # 목적: 장시간 침묵 시 불필요한 데이터 자동 삭제
            if time.time() - window_start_time >= CHECK_WINDOW:  # 180초(3분) 경과
                
                # 마지막 음성 이후 경과 시간 계산
                silence_duration = time.time() - last_speech_time
                
                # 삭제 조건:
                # 1. 축적된 데이터가 10초 미만 (MIN_KEEP_DURATION)
                # 2. 마지막 음성 후 5초 이상 침묵
                # → 의미 있는 대화가 아닌 것으로 판단
                if current_duration < MIN_KEEP_DURATION and silence_duration > 5.0:
                    print(f"\n[삭제] 3분 경과, 데이터 부족 ({current_duration:.1f}초)")
                    speech_buffer = []  # 버퍼 비우기
                else:
                    # 데이터가 충분하거나 최근에 음성이 있었음 → 유지
                    print(f"\n[유지] 3분 경과, 데이터 보존 ({current_duration:.1f}초)")
                
                # 새로운 3분 윈도우 시작
                window_start_time = time.time()

        except KeyboardInterrupt:
            # Ctrl+C 입력 시 안전하게 종료
            print("\n\n[종료] 사용자 중단 (Ctrl+C)")
            break
            
        except Exception as e:
            # 예외 발생 시 로그 출력 후 계속 진행
            # 일시적인 오류로 인한 프로그램 중단 방지
            print(f"\n[오류] {e}")
            continue

    # ========================================
    # 정리 작업 (종료 시 실행)
    # ========================================
    print("[종료] 스트림 정리 중...")
    
    # 마이크 스트림 중지 및 닫기
    stream.stop_stream()  # 녹음 중지
    stream.close()        # 리소스 해제
    
    # PyAudio 인스턴스 종료
    audio.terminate()
    
    # 워커 스레드에 종료 신호 전송
    # None을 큐에 추가하면 워커가 루프를 빠져나옴
    audio_queue.put(None)
    
    print("[완료] 녹음 종료")


# ============================================================
# 프로그램 시작점
# ============================================================

if __name__ == "__main__":
    record_advanced_48k()
