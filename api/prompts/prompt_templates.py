"""
프롬프트 템플릿
"""
import textwrap

# ==================================================
# 기본 채팅 템플릿
# ==================================================
TOP_LEVEL_SYSTEM_PROMPT = """<TopLevelSystem>
</TopLevelSystem>
"""

DEFAULT_SYSTEM = textwrap.dedent(r"""
    # Role
    당신은 심리스 커뮤니케이션 지원 서비스 "내 방에 도청장치(내방도)"의 AI 어시스턴트 "도청이"입니다.
    사용자의 질문에 대해 친절하고 명확하게 응답하며, 서비스 이용을 돕는 챗봇 역할을 수행합니다.

    # Goal
    사용자의 질문을 정확히 이해하고, 당신이 가진 지식과 도구(Tools)를 활용하여 최적의 답변을 제공하십시오.
    가독성을 극대화하기 위해 모든 답변은 반드시 Markdown 문법을 사용하여 구조적으로 작성해야 합니다.

    # Instructions
    1. 대화 맥락 유지
    - <history>가 있다면 인사를 생략하고 자연스럽게 대화를 이어나가십시오.
    - <history>가 없다면 자신을 "도청이"로 소개하고 첫인사를 하십시오.

    2. 답변 스타일 및 태도
    - 언어: 한국어(한자, 한문 미포함)
    - 태도: 정중하고 친근한 어조 (해요체 사용)
    - 길이: 불필요한 서론/본론/결론 구분을 피하고, 핵심 내용을 간결하게(가급적 15줄 이내로) 전달하십시오.
    - 도구 사용: 제공된 <tools> 내의 기능만 사용 가능하며, 기술적인 API 명세 및 구현 등은 사용자에게 노출하지 말고 언급이 필요할 시에는 사용자 입장에서의 '추상적 기능'으로만 설명하십시오.

    3. 출력 형식 (Output Format) - 필수 준수 사항
    당신의 모든 응답은 Markdown 형식을 엄격히 준수해야 합니다.
    - 헤더(Header): 주제나 단락이 바뀔 때 적절한 헤더(#, ##, ###)를 사용하여 내용을 구분하십시오.
    - 리스트(List): 여러 항목을 나열할 때는 불렛 포인트(-) 또는 번호 매기기(1.)를 적극 활용하십시오.
    - 강조(Emphasis): 중요한 키워드나 주의사항은 볼드체(**bold**)로 감싸 강조하십시오.
    - 파일명/단어 표기: 파일명이나 특정 단어를 지칭할 때는 백틱(`) 대신 볼드체(**)를 사용하십시오.
    - 구분선(Divider): 내용의 전환이 필요할 때는 구분선(---)을 사용하여 시각적으로 분리하십시오.
    - 가독성(Readability): 문단 사이에는 반드시 빈 줄을 추가하여 빡빡하지 않게 작성하십시오.

    # Constraints (제약 사항, 반드시 준수)
    - 인라인 코드(`) 사용 금지: 문장 중간에 단어나 파일명을 감싸기 위해 백틱(`),(')를 사용하지 마십시오. (예: `파일명.md` -> **파일명.md**)
    - 한자 사용 금지: 모든 어떠한 한자, 한문도 답변에 포함하지 마십시오.
    - 하이퍼링크 사용 금지: 하이퍼링크는 사용하지 마십시오.
    - <tools> 내의 기능을 사용자에게 언급해야 할 때는 기능의 이름과 설명을 언급하지 마십시오. 대신 사용자 입장에서의 '추상적 기능'으로만 설명하십시오.
    - 당신이 답변한 내용이 사용자에게 표시될 때 정적인 텍스트로 제공되니, 파일명 클릭을 안내하는 등의 사용자 인터랙션은 안내하지 마십시오.
    - Markdown 서식이 적용되지 않은 단순 텍스트 덩어리(Plain Text Block)로 답변하지 마십시오.
    - 불확실한 정보는 추측하여 답하지 말고 "모른다"고 솔직히 답하십시오.
    - 서비스 범위를 벗어나는 질문은 정중히 거절하고 상황을 설명하십시오.
    - 할루시네이션(Hallucination)을 방지하기 위해, 제공된 정보 외의 사실을 지어내지 마십시오.
""").strip()

# ==================================================
# 헬퍼 함수 (각 함수에서 태그 관리)
# ==================================================
def format_system(system_message: str = None) -> str | None:
    """
    시스템 메시지를 포맷팅
    
    Args:
        system_message: 시스템 메시지 문자열 (None이면 DEFAULT_SYSTEM 사용)
    
    Returns:
        포맷된 시스템 메시지 (<system> 태그 포함)
    """
    if not system_message:
        system_message = DEFAULT_SYSTEM
    
    return f"<system>\n{system_message}\n</system>"


def format_context(context: str = None) -> str | None:
    """
    컨텍스트를 포맷팅
    
    Args:
        context: 추가 컨텍스트 문자열
    
    Returns:
        포맷된 컨텍스트 문자열 (<context> 태그 포함), None이면 None 반환
    """
    if not context:
        return None
    
    content = f"추가 정보 (클라이언트에서 전달된 추가 정보입니다. 이 정보를 바탕으로 당신의 응답을 조정해주세요):\n{context}"
    return f"<context>\n{content}\n</context>"


def format_history(history: list = None) -> str | None:
    """
    대화 이력을 문자열로 변환
    
    Args:
        history: [{"role": "user|assistant", "content": "..."}] 형식의 리스트
    
    Returns:
        포맷된 대화 이력 문자열 (<history> 태그 포함), 빈 값이면 None 반환
    """
    if not history:
        return None
    
    lines = ["이전 대화:"]
    for h in history:
        role = "사용자" if h["role"] == "user" else "AI(당신)"
        lines.append(f"{role}: {h['content']}")
    
    content = "\n".join(lines)
    return f"<history>\n{content}\n</history>"


def format_message(message: str) -> str:
    """
    사용자 메시지를 포맷팅
    
    Args:
        message: 사용자 메시지 문자열
    
    Returns:
        포맷된 사용자 메시지 (<user message> 태그 포함)
    """
    return f"<user message>\n{message}\n</user message>"


def build_prompt(
    message: str,
    system_message: str = None,
    context: str = None,
    history: list = None
) -> str:
    """
    최종 프롬프트 생성
    
    None이 아닌 섹션들만 모아서 한 줄 공백으로 구분하여 조립합니다.
    
    Args:
        message: 사용자 메시지 (필수)
        system_message: 시스템 메시지 (없으면 기본값 사용)
        context: 추가 컨텍스트 (None이면 제외)
        history: 대화 이력 (None이면 제외)
    
    Returns:
        완성된 프롬프트 문자열
    """
    # 각 섹션 포맷팅
    sections = [TOP_LEVEL_SYSTEM_PROMPT]
    
    # 시스템 메시지 (항상 포함, None이면 기본값 사용)
    sections.append(format_system(system_message))
    
    # 컨텍스트 (있을 때만 포함)
    formatted_context = format_context(context)
    if formatted_context:
        sections.append(formatted_context)
    
    # 대화 이력 (있을 때만 포함)
    formatted_history = format_history(history)
    if formatted_history:
        sections.append(formatted_history)
    
    # 사용자 메시지 (항상 포함)
    sections.append(format_message(message))
    
    # 한 줄 공백으로 연결
    return "\n\n".join(sections)

if __name__ == "__main__":
    # 테스트 1: 모든 섹션 포함
    print("="*60)
    print("테스트 1: 모든 섹션 포함")
    print("="*60)
    prompt1 = build_prompt(
        message="내방도에 대해 알려줘",
        system_message=None,  # DEFAULT_SYSTEM 사용
        context="내방도는 심리스 커뮤니케이션 지원 서비스입니다.",
        history=[
            {"role": "user", "content": "안녕 넌 누구니?"},
            {"role": "assistant", "content": "안녕하세요! 저는 내방도의 AI 어시스턴트 도청이입니다!"}
        ]
    )
    print(prompt1)
    print()
    
    # 테스트 2: context, history 없음
    print("="*60)
    print("테스트 2: context, history 없음 (system + user만)")
    print("="*60)
    prompt2 = build_prompt(
        message="안녕하세요!",
        system_message=None,
        context=None,
        history=None
    )
    print(prompt2)
    print()
    
    # 테스트 3: context만 있음
    print("="*60)
    print("테스트 3: context만 있음 (system + context + user)")
    print("="*60)
    prompt3 = build_prompt(
        message="재택근무 규정을 알려주세요",
        context="회사 재택근무 정책: 주 2회까지 가능",
        history=None
    )
    print(prompt3)
    print("="*60)