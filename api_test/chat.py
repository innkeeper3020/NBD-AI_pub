"""
Chat API 테스트 케이스

다양한 시나리오로 /api/chat 엔드포인트를 테스트합니다.
"""
import requests
import time
from pathlib import Path

import os, sys
os.chdir(os.path.dirname(os.path.abspath(__file__)))

BASE_DIR = Path(__file__).parent
PROJECT_ROOT_DIR = BASE_DIR.parent

GLOBAL_IMPORT_PATHS = [
    str(BASE_DIR), # docker container 기준 경로
    str(PROJECT_ROOT_DIR), # local 기준 경로
]
sys.path.extend(GLOBAL_IMPORT_PATHS)

from shared.model.api_models import ChatRequest

from dotenv import load_dotenv
load_dotenv()
API_BASE_URL = os.getenv("API_BASE_URL", "http://localhost:8001")
print(f"API_BASE_URL: {API_BASE_URL}")

def print_section(title):
    """섹션 구분을 위한 출력"""
    print("\n" + "="*60)
    print(f" {title}")
    print("="*60)


def test_basic_chat():
    """기본 채팅 테스트"""
    print_section("1. 기본 채팅 테스트")
    
    req = ChatRequest(message="안녕하세요! 간단히 인사해주세요.")
    
    start_time = time.time()
    resp = requests.post(
        f"{API_BASE_URL}/api/chat",
        json=req.model_dump()
    )
    elapsed_time = time.time() - start_time
    
    print(f"Status: {resp.status_code}")
    print(f"⏱️  응답 시간: {elapsed_time:.2f}초")
    data = resp.json()
    print(f"Response: {data['data'][:200]}...")  # 처음 200자만 출력
    
    assert resp.status_code == 200
    assert "data" in data
    print("✅ 기본 채팅 테스트 통과")


def test_system_message():
    """시스템 메시지 테스트"""
    print_section("2. 시스템 메시지 테스트")
    
    req = ChatRequest(
        message="파이썬의 리스트 컴프리헨션을 설명해주세요",
        system_message="당신은 파이썬 전문 강사입니다. 초보자도 이해할 수 있게 예제와 함께 설명해주세요."
    )
    
    start_time = time.time()
    resp = requests.post(
        f"{API_BASE_URL}/api/chat",
        json=req.model_dump()
    )
    elapsed_time = time.time() - start_time
    
    print(f"Status: {resp.status_code}")
    print(f"⏱️  응답 시간: {elapsed_time:.2f}초")
    data = resp.json()
    print(f"Response: {data['data'][:300]}...")
    
    assert resp.status_code == 200
    print("✅ 시스템 메시지 테스트 통과")


def test_with_history():
    """대화 이력 테스트"""
    print_section("3. 대화 이력 테스트")
    
    # 첫 번째 대화
    req1 = ChatRequest(message="파이썬이란 무엇인가요?")
    start_time = time.time()
    resp1 = requests.post(
        f"{API_BASE_URL}/api/chat",
        json=req1.model_dump()
    )
    elapsed_time1 = time.time() - start_time
    first_answer = resp1.json()["data"]
    print(f"첫 번째 질문: {req1.message}")
    print(f"⏱️  응답 시간: {elapsed_time1:.2f}초")
    print(f"첫 번째 응답: {first_answer[:150]}...\n")
    
    # 두 번째 대화 (이력 포함)
    req2 = ChatRequest(
        message="그럼 주요 특징은 무엇인가요?",
        history=[
            {"role": "user", "content": req1.message},
            {"role": "assistant", "content": first_answer}
        ]
    )
    start_time = time.time()
    resp2 = requests.post(
        f"{API_BASE_URL}/api/chat",
        json=req2.model_dump()
    )
    elapsed_time2 = time.time() - start_time
    second_answer = resp2.json()["data"]
    print(f"두 번째 질문: {req2.message}")
    print(f"⏱️  응답 시간: {elapsed_time2:.2f}초")
    print(f"두 번째 응답: {second_answer[:150]}...")
    
    assert resp1.status_code == 200
    assert resp2.status_code == 200
    print("✅ 대화 이력 테스트 통과")


def test_with_context():
    """컨텍스트 추가 테스트 (클라이언트 컨텍스트)"""
    print_section("4. 컨텍스트 테스트 (클라이언트 정보)")
    
    context = """
현재 작업 상태:
- 화면: 문서 편집 중
- 파일명: company_policy.md
- 선택된 텍스트: "재택근무 정책"
- 커서 위치: 15줄
- 마지막 수정: 5분 전
"""
    
    req = ChatRequest(
        message="이 문서에서 재택근무 관련 내용을 어떻게 정리하면 좋을까요?",
        context=context,
        system_message="당신은 문서 편집 도우미입니다. 사용자의 작업 상황을 고려하여 조언해주세요."
    )
    
    start_time = time.time()
    resp = requests.post(
        f"{API_BASE_URL}/api/chat",
        json=req.model_dump()
    )
    elapsed_time = time.time() - start_time
    
    print(f"Status: {resp.status_code}")
    print(f"⏱️  응답 시간: {elapsed_time:.2f}초")
    data = resp.json()
    print(f"질문: {req.message}")
    print(f"컨텍스트: {context.strip()}")
    print(f"Response: {data['data'][:200]}...")
    
    assert resp.status_code == 200
    print("✅ 컨텍스트 테스트 통과")


def test_streaming():
    """스트리밍 응답 테스트"""
    print_section("5. 스트리밍 응답 테스트")
    
    req = ChatRequest(
        message="파이썬에 대해 3문장으로 설명해주세요",
        stream=True
    )
    
    print(f"질문: {req.message}")
    print("스트리밍 응답: ", end="", flush=True)
    
    start_time = time.time()
    resp = requests.post(
        f"{API_BASE_URL}/api/chat",
        json=req.model_dump(),
        stream=True
    )
    
    assert resp.status_code == 200
    
    # 스트리밍 데이터 수신
    received_chunks = 0
    for chunk in resp.iter_content(chunk_size=None, decode_unicode=True):
        if chunk:
            print(chunk, end="", flush=True)
            received_chunks += 1
    
    elapsed_time = time.time() - start_time
    print(f"\n\n⏱️  응답 시간: {elapsed_time:.2f}초")
    print(f"수신한 청크 수: {received_chunks}")
    assert received_chunks > 0
    print("✅ 스트리밍 테스트 통과")


def test_dict_format():
    """딕셔너리 직접 전달 테스트"""
    print_section("6. 딕셔너리 형식 테스트")
    
    start_time = time.time()
    resp = requests.post(
        f"{API_BASE_URL}/api/chat",
        json={
            "message": "안녕하세요!"
        }
    )
    elapsed_time = time.time() - start_time
    
    print(f"Status: {resp.status_code}")
    print(f"⏱️  응답 시간: {elapsed_time:.2f}초")
    data = resp.json()
    print(f"Response: {data['data'][:100]}...")
    
    assert resp.status_code == 200
    print("✅ 딕셔너리 형식 테스트 통과")


def test_complex_scenario():
    """복합 시나리오 테스트"""
    print_section("7. 복합 시나리오 테스트")
    
    req = ChatRequest(
        message="이 코드를 개선할 방법을 알려주세요",
        system_message="당신은 시니어 파이썬 개발자입니다. 코드 리뷰를 해주세요.",
        context="""
현재 편집 중인 파일:
- 파일명: calculator.py
- 라인: 5-9
- 선택된 코드:
```python
def calc(a, b):
    return a + b

result = calc(1, 2)
print(result)
```
- 프로젝트: 계산기 앱 개발 중
""",
        history=[
            {"role": "user", "content": "파이썬 코드 리뷰를 부탁합니다"},
            {"role": "assistant", "content": "네, 코드를 보여주시면 리뷰해드리겠습니다."}
        ]
    )
    
    start_time = time.time()
    resp = requests.post(
        f"{API_BASE_URL}/api/chat",
        json=req.model_dump()
    )
    elapsed_time = time.time() - start_time
    
    print(f"Status: {resp.status_code}")
    print(f"⏱️  응답 시간: {elapsed_time:.2f}초")
    data = resp.json()
    print(f"Response: {data['data'][:300]}...")
    
    assert resp.status_code == 200
    print("✅ 복합 시나리오 테스트 통과")


def main():
    """모든 테스트 실행"""
    print("\n" + "🚀 Chat API 테스트 시작".center(60, "="))
    
    tests = [
        test_basic_chat,
        test_system_message,
        test_with_history,
        test_with_context,
        test_streaming,
        test_dict_format,
        test_complex_scenario,
    ]
    
    passed = 0
    failed = 0
    
    for test in tests:
        try:
            test()
            passed += 1
            time.sleep(1)  # API 부하 방지
        except Exception as e:
            print(f"❌ 테스트 실패: {e}")
            failed += 1
    
    print("\n" + "="*60)
    print(f"테스트 결과: {passed} 통과, {failed} 실패")
    print("="*60)
    
    if failed == 0:
        print("🎉 모든 테스트 통과!")
    else:
        print(f"⚠️  {failed}개 테스트 실패")


if __name__ == "__main__":
    main()
