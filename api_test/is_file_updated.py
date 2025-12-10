import requests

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

from shared.model.api_models import FileRequest
from dotenv import load_dotenv
load_dotenv()
API_BASE_URL = os.getenv("API_BASE_URL", "http://localhost:8001")
print(f"API_BASE_URL: {API_BASE_URL}")

def test_is_file_updated_api():
    """
    /api/is_file_updated 엔드포인트 테스트
    - 파일이 업데이트된 경우 (클라이언트가 오래된 파일 보유)
    - 파일이 최신인 경우 (클라이언트가 최신 파일 보유)
    - 존재하지 않는 파일
    """
    
    # 준비: 먼저 파일 내용을 가져와서 실제 modified_at 값을 얻음
    test_file = "docs/겨울 방학 강릉 여행 계획 최종 정리.md"
    content_url = f"{API_BASE_URL}/api/file_content/{test_file}"
    content_resp = requests.get(content_url)
    
    assert content_resp.status_code == 200
    actual_modified_at = content_resp.json()["ancillary"]["modified_at"]
    print(f"테스트 파일: {test_file}")
    print(f"서버의 실제 modified_at: {actual_modified_at}\n")
    
    # 테스트 케이스 1: 클라이언트가 오래된 파일을 가지고 있는 경우
    print("=" * 60)
    print("테스트 1: 클라이언트가 오래된 파일을 보유 (서버가 더 최신)")
    print("=" * 60)
    
    old_modified_at = actual_modified_at - 1000  # 1000초 전
    file_request_old = FileRequest(
        file_path=test_file,
        modified_at=old_modified_at
    )
    
    url = f"{API_BASE_URL}/api/is_file_updated"
    resp = requests.post(url, json=file_request_old.model_dump())
    print(f"[POST] {url}")
    print(f"[Request Body]: {file_request_old.model_dump()}")
    print(f"[Status Code]: {resp.status_code}")
    
    assert resp.status_code == 200
    data = resp.json()
    print(f"[Response]:")
    print(f"  - data (업데이트 필요 여부): {data['data']}")
    print(f"  - client_modified_at: {data['ancillary']['client_modified_at']}")
    print(f"  - server_modified_at: {data['ancillary']['server_modified_at']}")
    if 'detail' in data:
        print(f"  - detail: {data['detail']}")
    
    assert data["data"] == True, "서버 파일이 더 최신이므로 True를 반환해야 함"
    print("✅ 오래된 파일 테스트 성공: True (업데이트 필요)\n")
    
    # 테스트 케이스 2: 클라이언트가 최신 파일을 가지고 있는 경우
    print("=" * 60)
    print("테스트 2: 클라이언트가 최신 파일을 보유 (업데이트 불필요)")
    print("=" * 60)
    
    file_request_latest = FileRequest(
        file_path=test_file,
        modified_at=actual_modified_at  # 서버와 동일한 시간
    )
    
    resp2 = requests.post(url, json=file_request_latest.model_dump())
    print(f"[POST] {url}")
    print(f"[Request Body]: {file_request_latest.model_dump()}")
    print(f"[Status Code]: {resp2.status_code}")
    
    assert resp2.status_code == 200
    data2 = resp2.json()
    print(f"[Response]:")
    print(f"  - data (업데이트 필요 여부): {data2['data']}")
    print(f"  - client_modified_at: {data2['ancillary']['client_modified_at']}")
    print(f"  - server_modified_at: {data2['ancillary']['server_modified_at']}")
    if 'detail' in data2:
        print(f"  - detail: {data2['detail']}")
    
    assert data2["data"] == False, "클라이언트가 최신이므로 False를 반환해야 함"
    print("✅ 최신 파일 테스트 성공: False (업데이트 불필요)\n")
    
    # 테스트 케이스 3: 클라이언트가 더 최신 파일을 가지고 있는 경우 (미래 시간)
    print("=" * 60)
    print("테스트 3: 클라이언트가 더 최신 파일을 보유 (미래 시간)")
    print("=" * 60)
    
    future_modified_at = actual_modified_at + 1000  # 1000초 후
    file_request_future = FileRequest(
        file_path=test_file,
        modified_at=future_modified_at
    )
    
    resp3 = requests.post(url, json=file_request_future.model_dump())
    print(f"[POST] {url}")
    print(f"[Request Body]: {file_request_future.model_dump()}")
    print(f"[Status Code]: {resp3.status_code}")
    
    assert resp3.status_code == 200
    data3 = resp3.json()
    print(f"[Response]:")
    print(f"  - data (업데이트 필요 여부): {data3['data']}")
    print(f"  - client_modified_at: {data3['ancillary']['client_modified_at']}")
    print(f"  - server_modified_at: {data3['ancillary']['server_modified_at']}")
    if 'detail' in data3:
        print(f"  - detail: {data3['detail']}")
    
    assert data3["data"] == False, "클라이언트가 더 최신이므로 False를 반환해야 함"
    print("✅ 미래 시간 테스트 성공: False (업데이트 불필요)\n")
    
    # 테스트 케이스 4: 존재하지 않는 파일
    print("=" * 60)
    print("테스트 4: 존재하지 않는 파일")
    print("=" * 60)
    
    invalid_file = "docs/not_exist_file.md"
    file_request_invalid = FileRequest(
        file_path=invalid_file,
        modified_at=actual_modified_at
    )
    
    resp4 = requests.post(url, json=file_request_invalid.model_dump())
    print(f"[POST] {url}")
    print(f"[Request Body]: {file_request_invalid.model_dump()}")
    print(f"[Status Code]: {resp4.status_code}")
    error_data = resp4.json()
    print(f"[Response]: {error_data}")
    if 'detail' in error_data:
        print(f"[Detail]: {error_data['detail']}")
    
    assert resp4.status_code == 404, "존재하지 않는 파일은 404를 반환해야 함"
    print("✅ 존재하지 않는 파일 테스트 성공: 404 에러\n")
    
    # 실제 사용 시나리오 예제
    print("=" * 60)
    print("실제 사용 시나리오 예제")
    print("=" * 60)
    print("""
# 1단계: 파일 내용 가져오기
content_resp = requests.get(f"{API_BASE_URL}/api/file_content/docs/example.md")
content = content_resp.json()["data"]
modified_at = content_resp.json()["ancillary"]["modified_at"]

# 2단계: 로컬에 저장 (content, modified_at)
# ... 시간이 지남 ...

# 3단계: 파일 업데이트 확인
check_resp = requests.post(f"{API_BASE_URL}/api/is_file_updated", json={{
    "file_path": "docs/example.md",
    "modified_at": modified_at
}})

if check_resp.json()["data"]:
    # 파일이 업데이트됨 -> 새로 가져오기
    new_content_resp = requests.get(f"{API_BASE_URL}/api/file_content/docs/example.md")
    new_content = new_content_resp.json()["data"]
    new_modified_at = new_content_resp.json()["ancillary"]["modified_at"]
    # 로컬 업데이트
else:
    # 파일이 최신 상태 -> 기존 것 사용
    pass
    """)
    
    print("=" * 60)
    print("🎉 모든 is_file_updated API 테스트 완료!")
    print("=" * 60)

if __name__ == "__main__":
    test_is_file_updated_api()

