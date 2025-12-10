import requests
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

from shared.model.api_models import FileRequest

from dotenv import load_dotenv
load_dotenv()
API_BASE_URL = os.getenv("API_BASE_URL", "http://localhost:8001")
print(f"API_BASE_URL: {API_BASE_URL}")

def ensure_test_file(file_path: str, content: str = "테스트 파일입니다."):
    """테스트 파일이 존재하는지 확인하고 없으면 생성합니다."""
    full_path = PROJECT_ROOT_DIR / "api" / "resource" / file_path
    full_path.parent.mkdir(parents=True, exist_ok=True)
    full_path.write_text(content, encoding="utf-8")
    print(f"✅ 테스트 파일 준비 완료: {file_path}")

def test_delete_file_api():
    """
    /api/delete_file 엔드포인트 테스트
    - 파일 삭제
    - 존재하지 않는 파일 삭제
    - 멱등성 보장 (테스트 후 원상 복구)
    """
    
    test_file_1 = "docs/test_delete_1.md"
    test_file_2 = "docs/test_delete_2.md"
    invalid_file = "docs/not_exist_delete_test.md"
    url = f"{API_BASE_URL}/api/delete_file"
    
    print("=" * 60)
    print("🔧 테스트 준비: 테스트용 파일 생성")
    print("=" * 60)
    
    # 테스트용 파일 생성
    ensure_test_file(test_file_1, "삭제 테스트 파일 1")
    ensure_test_file(test_file_2, "삭제 테스트 파일 2")
    print()
    
    # 테스트 케이스 1: 기본 파일 삭제
    print("=" * 60)
    print("테스트 1: 기본 파일 삭제")
    print(f"  삭제 대상: {test_file_1}")
    print("=" * 60)
    
    # 파일 존재 확인
    check_resp = requests.get(f"{API_BASE_URL}/api/file_content/{test_file_1}")
    assert check_resp.status_code == 200
    print(f"✅ 삭제 전 파일 존재 확인: {test_file_1}")
    
    # 방법 1: 딕셔너리로 직접 전달
    delete_resp = requests.delete(url, json={
        "file_path": test_file_1,
        "modified_at": 0  # 삭제 시 사용되지 않지만 필수 필드
    })
    
    print(f"[DELETE] {url}")
    print(f"[Request Body]: {{'file_path': '{test_file_1}', 'modified_at': 0}}")
    print(f"[Status Code]: {delete_resp.status_code}")
    
    assert delete_resp.status_code == 200
    data = delete_resp.json()
    print(f"[Response]:")
    print(f"  - status: {data['status']}")
    print(f"  - data: {data['data']}")
    if 'detail' in data:
        print(f"  - detail: {data['detail']}")
    
    # 파일이 실제로 삭제되었는지 확인
    check_deleted = requests.get(f"{API_BASE_URL}/api/file_content/{test_file_1}")
    assert check_deleted.status_code == 404
    print(f"✅ 파일 삭제 확인: {test_file_1} 파일 없음\n")
    
    # 테스트 케이스 2: FileRequest 모델 사용하여 삭제
    print("=" * 60)
    print("테스트 2: FileRequest 모델 사용 (권장)")
    print(f"  삭제 대상: {test_file_2}")
    print("=" * 60)
    
    # 파일 존재 확인
    check_resp2 = requests.get(f"{API_BASE_URL}/api/file_content/{test_file_2}")
    assert check_resp2.status_code == 200
    print(f"✅ 삭제 전 파일 존재 확인: {test_file_2}")
    
    # 방법 2: FileRequest 모델 사용
    delete_request = FileRequest(
        file_path=test_file_2,
        modified_at=0  # 삭제 시에는 사용되지 않음
    )
    
    delete_resp2 = requests.delete(url, json=delete_request.model_dump())
    print(f"[DELETE] {url}")
    print(f"[Request Body]: {delete_request.model_dump()}")
    print(f"[Status Code]: {delete_resp2.status_code}")
    
    assert delete_resp2.status_code == 200
    data2 = delete_resp2.json()
    print(f"[Response]:")
    print(f"  - status: {data2['status']}")
    print(f"  - data: {data2['data']}")
    if 'detail' in data2:
        print(f"  - detail: {data2['detail']}")
    
    # 파일이 실제로 삭제되었는지 확인
    check_deleted2 = requests.get(f"{API_BASE_URL}/api/file_content/{test_file_2}")
    assert check_deleted2.status_code == 404
    print(f"✅ 파일 삭제 확인: {test_file_2} 파일 없음\n")
    
    # 테스트 케이스 3: 존재하지 않는 파일 삭제 시도
    print("=" * 60)
    print("테스트 3: 존재하지 않는 파일 삭제 시도")
    print(f"  삭제 대상: {invalid_file}")
    print("=" * 60)
    
    delete_request_invalid = FileRequest(
        file_path=invalid_file,
        modified_at=0
    )
    
    delete_resp3 = requests.delete(url, json=delete_request_invalid.model_dump())
    print(f"[DELETE] {url}")
    print(f"[Request Body]: {delete_request_invalid.model_dump()}")
    print(f"[Status Code]: {delete_resp3.status_code}")
    error_data = delete_resp3.json()
    print(f"[Response]: {error_data}")
    if 'detail' in error_data:
        print(f"[Detail]: {error_data['detail']}")
    
    assert delete_resp3.status_code == 404
    print(f"✅ 존재하지 않는 파일 테스트 성공: 404 에러\n")
    
    # 테스트 케이스 4: 여러 파일 순차 삭제
    print("=" * 60)
    print("테스트 4: 여러 파일 순차 삭제")
    print("=" * 60)
    
    # 여러 테스트 파일 생성
    test_files_batch = [
        "docs/batch_delete_1.md",
        "docs/batch_delete_2.md",
        "docs/batch_delete_3.md"
    ]
    
    print("📝 테스트 파일들 생성 중...")
    for file_path in test_files_batch:
        ensure_test_file(file_path, f"배치 삭제 테스트: {file_path}")
    print()
    
    # 순차적으로 삭제
    print("🗑️  파일 삭제 시작...")
    for file_path in test_files_batch:
        delete_req = FileRequest(file_path=file_path, modified_at=0)
        resp = requests.delete(url, json=delete_req.model_dump())
        
        assert resp.status_code == 200
        print(f"  ✅ 삭제 완료: {resp.json()['data']}")
    
    # 모두 삭제되었는지 확인
    print("\n🔍 삭제 확인 중...")
    for file_path in test_files_batch:
        check = requests.get(f"{API_BASE_URL}/api/file_content/{file_path}")
        assert check.status_code == 404
        print(f"  ✅ 삭제 확인: {file_path} 파일 없음")
    
    print("\n✅ 여러 파일 순차 삭제 테스트 성공\n")
    
    # 최종 정리 - 멱등성 보장
    print("=" * 60)
    print("🔄 테스트 정리: 원상 복구 (멱등성 보장)")
    print("=" * 60)
    
    # 삭제한 파일들을 다시 생성하여 원상 복구
    all_deleted_files = [test_file_1, test_file_2] + test_files_batch
    for file_path in all_deleted_files:
        ensure_test_file(file_path, "복구된 테스트 파일")
    
    print("\n✅ 모든 테스트 파일 복구 완료 - 테스트 전후 상태 동일\n")
    
    print("=" * 60)
    print("🎉 모든 delete_file API 테스트 완료!")
    print("=" * 60)
    print("""
실제 사용 예제:

# 방법 1: 딕셔너리로 직접 전달
resp = requests.delete(f"{API_BASE_URL}/api/delete_file", json={{
    "file_path": "docs/temp.md",
    "modified_at": 0
}})

# 방법 2: FileRequest 모델 사용 (권장)
from shared.model.api_models import FileRequest

request = FileRequest(
    file_path="docs/temp.md",
    modified_at=0  # 삭제 시에는 사용되지 않음
)
resp = requests.delete(
    f"{API_BASE_URL}/api/delete_file",
    json=request.model_dump()
)
deleted_path = resp.json()["data"]

# 여러 파일 삭제
files_to_delete = ["docs/temp1.md", "docs/temp2.md", "docs/temp3.md"]
for file_path in files_to_delete:
    request = FileRequest(file_path=file_path, modified_at=0)
    resp = requests.delete(
        f"{API_BASE_URL}/api/delete_file",
        json=request.model_dump()
    )
    print(f"삭제 완료: {{resp.json()['data']}}")
    """)

if __name__ == "__main__":
    test_delete_file_api()


