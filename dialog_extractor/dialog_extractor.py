"""
음성 대화 파일의 자동 처리 파이프라인
- STT (Speech-to-Text) 및 화자 분리
- LLM 기반 대화 가치 판단
- 백그라운드 작업 큐를 통한 데이터 저장

주요 구성 요소:
1. Return Zero API를 통한 음성 인식 및 화자 분리
2. Gemini LLM을 활용한 대화 내용 가치 평가
3. Redis Queue를 통한 비동기 작업 처리
4. LangGraph를 이용한 워크플로우 관리
"""

import os
from typing import TypedDict, Optional, Literal
import google.generativeai as genai
import return_zero
from langgraph.graph import StateGraph, END
from redis_manager import redis_manager
from worker_jobs import save_text_job
import dotenv
import textwrap

# ============================================================
# 1. 상태 정의 (GraphState)
# ============================================================

class GraphState(TypedDict):
    """
    LangGraph 워크플로우에서 사용되는 상태 타입 정의
    
    Attributes:
        wav_file_path: 처리할 WAV 파일의 경로
        final_text: STT 결과로 생성된 최종 텍스트 (화자 분리 포함)
        is_worthy: 대화의 기록 가치 여부 (True: 저장, False: 폐기)
        error: 처리 중 발생한 오류 메시지
        loop_decision: 다음 노드 결정 ('process': 저장 진행, 'end_process': 종료)
    """
    wav_file_path: Optional[str]
    final_text: Optional[str]    
    is_worthy: Optional[bool]
    error: Optional[str]
    loop_decision: Optional[Literal["process", "end_process"]]


# ============================================================
# 2. Gemini LLM 설정
# ============================================================

dotenv.load_dotenv()
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
genai.configure(api_key=GEMINI_API_KEY)
MODEL_NAME = "gemini-2.5-pro"



# ============================================================
# 3. 핵심 기능: 대화 가치 판단 (LLM)
# ============================================================

def is_notable(transcript: str) -> bool:
    """
    Gemini LLM을 사용하여 대화 내용의 기록 가치를 판단
    
    판단 기준은 Redis에 저장된 사용자 정의 기준을 실시간으로 반영하며,
    기준이 없을 경우 기본값("정보 가치가 있는 유의미한 대화")을 사용
    
    Args:
        transcript: STT로 변환된 대화 텍스트 (화자 분리 포함)
    
    Returns:
        bool: True(기록 가치 있음), False(기록 가치 없음)
    
    처리 로직:
        1. RedisManager를 통해 사용자 정의 판단 기준 조회
        2. 프롬프트 엔지니어링을 통해 LLM에 평가 요청
        3. 응답 파싱 (TRUE/FALSE 키워드 기반)
        4. 오류 발생 시 안전하게 False 반환
    """
    print("\n" + "="*50)
    print("[단계] 대화 가치 판단 시작 (Gemini LLM)")

    # Redis에서 판단 기준 가져오기
    criteria = redis_manager.criteria
    print(f"[설정] 적용된 판단 기준: {criteria}")

    # LLM 프롬프트 구성
#     prompt = textwrap.dedent(r"""
#     # Role
#     당신은 중요 대화를 선별하는 전문 에디터입니다.
#     주어진 대화 내용(Transcript)을 분석하고, 기준(Criteria)에 따라 기록 가치가 있는지를 판단하는 역할을 수행합니다.

#     # Goal
#     제공된 [Criteria]를 "최소한의 기준선"으로 해석하여, 대화의 내용적 중요도가 이 기준 이상을 충족하는지 평가하십시오.
#     최종 출력은 반드시 설명 없이 'TRUE' 또는 'FALSE' 중 하나여야 합니다.

#     # Instructions
#     1. 기준의 의도 파악
#     - [Criteria] 섹션의 텍스트가 비정형적이거나 모호하더라도, 그 이면에 숨겨진 "핵심 의도"와 "가치"를 먼저 파악하십시오.
#     - 텍스트 그 자체보다는 해석된 의도를 동적인 판단 기준으로 삼으십시오.

#     2. 가치 평가
#     - 기본 필터링: 단순 인사, 의미 없는 소음, 3턴 미만의 짧은 상호작용은 무시하십시오. (단, 핵심 의도와 밀접한 관련이 있다면 예외로 합니다.)
#     - 일치 여부 확인: 대화 내용이 [Criteria]의 의도와 부합하는지 확인하십시오.

#     3. 출력 형식- 필수 준수 사항
#     - 오직 판단 결과만을 출력하십시오.
#     - 설명, 주석, 생각의 과정 등 불필요한 텍스트는 일절 포함하지 마십시오.
#     - 출력 가능한 값: 'TRUE' 또는 'FALSE'

#     # Input Data
#     아래는 제시된 판단 기준(Criteria)과 대화 내용(Transcript)입니다:
    
#     [Criteria]
#     {criteria}

#     [Transcript]
#     {transcript}
# """).strip()
    # 제공된 [Criteria]를 "최소한의 기준선"으로 해석하여, 대화가 이 기준을 충족하거나 그 이상의 본질적 가치를 지니고 있는지 평가하십시오.
    # - 중요도 초월 판단: **[매우 중요]** 대화가 [Criteria]에 문자 그대로 부합하지 않더라도, 통찰력 있는 정보, 창의적인 문제 해결, 또는 기준을 넘어서는 높은 가치를 제공한다면 'TRUE'로 판단하십시오.
    prompt = f"""
    You are a professional editor responsible for archiving important conversations.
    Evaluate whether the following transcript is worth recording based on the [Criteria].

    [Criteria]
    {criteria}

    [Transcript]
    {transcript}

    [Instructions]
    1. Ignore simple greetings, meaningless noise, or very short interactions (under 3 turns) unless they meet the criteria strictly.
    2. Focus on the substance and information value of the conversation.
    3. YOUR OUTPUT MUST BE ONLY ONE WORD: 'TRUE' or 'FALSE'. Do not add any explanation.
    """

    try:
        # Gemini API 호출
        model = genai.GenerativeModel(MODEL_NAME)
        response = model.generate_content(
            prompt,
            generation_config=genai.types.GenerationConfig(
                temperature=0.0  # 일관된 결과를 위해 temperature 0 설정
            )
        )
        
        answer = response.text.strip().upper()
        print(f"[응답] Gemini 판단 결과: {answer}")
        
        # 결과 파싱 및 반환
        if "TRUE" in answer:
            print("[결정] 기록 가치 있음 (저장 진행)")
            print("="*50 + "\n")
            return True
        else:
            print("[결정] 기록 가치 없음 (파일 삭제)")
            print("="*50 + "\n")
            return False

    except Exception as e:
        print(f"[오류] Gemini API 호출 중 오류 발생: {e}")
        print("[안전] 오류 발생으로 False 반환")
        return False


# ============================================================
# 5. LangGraph 워크플로우 노드 정의
# ============================================================

def transcribe_audio_node(state: GraphState) -> dict:
    """
    [노드 1] 음성 파일 전사 및 화자 분리
    
    Return Zero API를 사용하여 WAV 파일을 텍스트로 변환하고
    화자별로 발화 내용을 분리하여 반환
    
    Args:
        state: 현재 그래프 상태 (wav_file_path 필요)
    
    Returns:
        dict: 업데이트할 상태 값
            - 성공 시: {"final_text": str}
            - 실패 시: {"error": str}
    """
    print("\n[노드 1] STT 및 화자 분리 시작 (Return Zero API)")
    try:
        file_path = state["wav_file_path"]
        if not file_path:
            raise ValueError("파일 경로가 없습니다")
        
        # Return Zero API 호출
        final_text = return_zero.transcribe_file(file_path)
        
        # 결과 미리보기 출력 (전체 텍스트가 너무 길 수 있으므로 일부만)
        preview = final_text[:200] + "..." if len(final_text) > 200 else final_text
        print(f"[결과] 전사 완료:\n{preview}")
        
        return {"final_text": final_text}
    except Exception as e:
        print(f"[오류] 전사 중 오류 발생: {e}")
        return {"error": str(e)}


def judge_conversation_node(state: GraphState) -> dict:
    """
    [노드 2] 대화 가치 판단 및 처리 결정
    
    LLM을 통해 대화의 기록 가치를 평가하고,
    가치가 없다고 판단될 경우 원본 파일을 즉시 삭제
    
    Args:
        state: 현재 그래프 상태 (final_text, wav_file_path 필요)
    
    Returns:
        dict: 업데이트할 상태 값
            - is_worthy: 판단 결과 (bool)
            - loop_decision: 다음 단계 결정 ('process' or 'end_process')
            - error: 오류 메시지 (발생 시)
    """
    print("\n[노드 2] 대화 가치 판단 시작")
    try:
        text = state["final_text"]
        file_path = state["wav_file_path"]
        
        # 텍스트가 없으면 가치 없음으로 처리
        if not text:
            is_worthy = False
        else:
            is_worthy = is_notable(text)

        # 가치 없는 대화의 경우 파일 삭제
        if not is_worthy:
            if file_path and os.path.exists(file_path):
                os.remove(file_path)
                print(f"[삭제] 원본 파일 삭제 완료: {file_path}")
        
        # 다음 노드 결정
        decision = "process" if is_worthy else "end_process"
        return {
            "is_worthy": is_worthy,
            "loop_decision": decision
        }
    except Exception as e:
        print(f"[오류] 판단 중 오류 발생: {e}")
        return {"error": str(e)}


def process_and_save_node(state: GraphState) -> dict:
    """
    [노드 3] 백그라운드 작업 큐에 저장 작업 전송
    
    기록 가치가 있다고 판단된 대화를 Redis Queue(RQ)에 전송하여
    워커 프로세스가 비동기적으로 DB에 저장하도록 함
    
    Args:
        state: 현재 그래프 상태 (wav_file_path, final_text 필요)
    
    Returns:
        dict: 빈 딕셔너리 (성공) 또는 {"error": str} (실패)
    
    Note:
        실제 DB 저장은 worker_jobs.py의 save_text_job 함수에서 처리됨
    """
    print("\n[노드 3] 백그라운드 작업 전송 시작")
    
    try:
        file_path = state["wav_file_path"]
        final_text = state["final_text"]

        save_text_job(file_path, final_text)
        
        print("[완료] Redis 큐에 데이터 추가 완료")
        return {}
    except Exception as e:
        print(f"[오류] Redis 큐에 데이터 추가 중 오류 발생: {e}")
        return {"error": str(e)}


# ============================================================
# 6. LangGraph 워크플로우 구성
# ============================================================

# 워크플로우 그래프 생성
workflow = StateGraph(GraphState)

# 노드 추가
workflow.add_node("transcribe", transcribe_audio_node)
workflow.add_node("judge", judge_conversation_node)
workflow.add_node("process_and_save", process_and_save_node)

# 시작점 설정 및 기본 엣지 연결
workflow.set_entry_point("transcribe")
workflow.add_edge("transcribe", "judge")
workflow.add_edge("process_and_save", END)


def router(state: GraphState):
    """
    조건부 라우팅 함수
    
    judge 노드 이후 상태에 따라 다음 노드를 결정:
    - 오류 발생 시: 즉시 종료 (end_process)
    - 정상 동작 시: loop_decision 값에 따라 분기
        - "process": 저장 노드로 이동
        - "end_process": 워크플로우 종료
    
    Args:
        state: 현재 그래프 상태
    
    Returns:
        str: 다음 노드 이름 또는 "end_process"
    """
    if state.get("error"):
        print(f"[경고] 오류로 인한 워크플로우 종료: {state.get('error')}")
        return "end_process"
    return state.get("loop_decision")


# 조건부 엣지 추가 (judge 노드 이후 분기)
workflow.add_conditional_edges(
    "judge",
    router,
    {
        "process": "process_and_save",  # 저장 진행
        "end_process": END               # 워크플로우 종료
    }
)

# 실행 가능한 그래프로 컴파일
app = workflow.compile()