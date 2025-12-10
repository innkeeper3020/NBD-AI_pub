import requests
import time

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

from shared.model.api_models import MoveFileRequest

from dotenv import load_dotenv
load_dotenv()
API_BASE_URL = os.getenv("API_BASE_URL", "http://localhost:8001")
print(f"API_BASE_URL: {API_BASE_URL}")

def test_move_file_api():
    """
    /api/move_file 엔드포인트 테스트
    - 파일 이동
    - 파일 복구
    - 파일 이름 변경과 이동
    - 멱등성 보장 (테스트 후 원상 복구)
    """
    
    test_file = "docs/test.md"
    moved_dir = "docs/moved/test.md"
    renamed_file = "docs/moved/moved_test.md"
    url = f"{API_BASE_URL}/api/move_file"
    
    print("=" * 60)
    print("🔧 테스트 준비: 파일 상태 확인")
    print("=" * 60)
    
    # 테스트 파일이 원래 위치에 있는지 확인
    content_url = f"{API_BASE_URL}/api/file_content/{test_file}"
    test_resp = requests.get(content_url)
    
    if test_resp.status_code != 200:
        print(f"❌ 테스트 파일 {test_file}이 존재하지 않습니다.")
        print(f"   테스트를 실행하기 전에 {test_file} 파일을 생성해주세요.")
        return
    
    print(f"✅ 테스트 파일 확인: {test_file}")
    print()
    
    # 테스트 케이스 1: 파일을 다른 디렉터리로 이동
    print("=" * 60)
    print("테스트 1: 파일을 다른 디렉터리로 이동")
    print(f"  {test_file} → {moved_dir}")
    print("=" * 60)
    
    move_request_1 = MoveFileRequest(
        file_path=test_file,
        dst_file_path=moved_dir
    )
    
    resp1 = requests.put(url, json=move_request_1.model_dump())
    print(f"[PUT] {url}")
    print(f"[Request Body]: {move_request_1.model_dump()}")
    print(f"[Status Code]: {resp1.status_code}")
    
    assert resp1.status_code == 200
    data1 = resp1.json()
    print(f"[Response]:")
    print(f"  - status: {data1['status']}")
    print(f"  - data: {data1['data']}")
    if 'detail' in data1:
        print(f"  - detail: {data1['detail']}")
    
    # 이동된 파일이 실제로 존재하는지 확인
    moved_resp = requests.get(f"{API_BASE_URL}/api/file_content/{moved_dir}")
    assert moved_resp.status_code == 200
    print(f"✅ 파일 이동 성공: {moved_dir} 파일 존재 확인")
    
    # 원본 파일이 없어졌는지 확인
    original_resp = requests.get(f"{API_BASE_URL}/api/file_content/{test_file}")
    assert original_resp.status_code == 404
    print(f"✅ 원본 파일 삭제 확인: {test_file} 파일 없음\n")
    
    # 5초 대기
    print("⏳ 5초 대기 중...")
    time.sleep(5)
    print()
    
    # 테스트 케이스 2: 파일을 다시 원래 위치로 이동
    print("=" * 60)
    print("테스트 2: 파일을 원래 위치로 복구")
    print(f"  {moved_dir} → {test_file}")
    print("=" * 60)
    
    move_request_2 = MoveFileRequest(
        file_path=moved_dir,
        dst_file_path=test_file
    )
    
    resp2 = requests.put(url, json=move_request_2.model_dump())
    print(f"[PUT] {url}")
    print(f"[Request Body]: {move_request_2.model_dump()}")
    print(f"[Status Code]: {resp2.status_code}")
    
    assert resp2.status_code == 200
    data2 = resp2.json()
    print(f"[Response]:")
    print(f"  - status: {data2['status']}")
    print(f"  - data: {data2['data']}")
    if 'detail' in data2:
        print(f"  - detail: {data2['detail']}")
    
    # 원본 위치에 파일이 복구되었는지 확인
    restored_resp = requests.get(f"{API_BASE_URL}/api/file_content/{test_file}")
    assert restored_resp.status_code == 200
    print(f"✅ 파일 복구 성공: {test_file} 파일 존재 확인")
    
    # 이동된 위치의 파일이 없어졌는지 확인
    moved_check_resp = requests.get(f"{API_BASE_URL}/api/file_content/{moved_dir}")
    assert moved_check_resp.status_code == 404
    print(f"✅ 이동된 파일 삭제 확인: {moved_dir} 파일 없음\n")
    
    # 5초 대기
    print("⏳ 5초 대기 중...")
    time.sleep(5)
    print()
    
    # 테스트 케이스 3: 파일을 이동하면서 이름도 변경
    print("=" * 60)
    print("테스트 3: 파일 이동 + 이름 변경")
    print(f"  {test_file} → {renamed_file}")
    print("=" * 60)
    
    move_request_3 = MoveFileRequest(
        file_path=test_file,
        dst_file_path=renamed_file
    )
    
    resp3 = requests.put(url, json=move_request_3.model_dump())
    print(f"[PUT] {url}")
    print(f"[Request Body]: {move_request_3.model_dump()}")
    print(f"[Status Code]: {resp3.status_code}")
    
    assert resp3.status_code == 200
    data3 = resp3.json()
    print(f"[Response]:")
    print(f"  - status: {data3['status']}")
    print(f"  - data: {data3['data']}")
    if 'detail' in data3:
        print(f"  - detail: {data3['detail']}")
    
    # 새 이름의 파일이 존재하는지 확인
    renamed_resp = requests.get(f"{API_BASE_URL}/api/file_content/{renamed_file}")
    assert renamed_resp.status_code == 200
    print(f"✅ 파일 이동 및 이름 변경 성공: {renamed_file} 파일 존재 확인")
    
    # 원본 파일이 없어졌는지 확인
    original_check_resp = requests.get(f"{API_BASE_URL}/api/file_content/{test_file}")
    assert original_check_resp.status_code == 404
    print(f"✅ 원본 파일 삭제 확인: {test_file} 파일 없음\n")
    
    # 5초 대기
    print("⏳ 5초 대기 중...")
    time.sleep(5)
    print()
    
    # 테스트 케이스 4: 원래 위치와 이름으로 복구
    print("=" * 60)
    print("테스트 4: 원래 위치 및 이름으로 복구")
    print(f"  {renamed_file} → {test_file}")
    print("=" * 60)
    
    move_request_4 = MoveFileRequest(
        file_path=renamed_file,
        dst_file_path=test_file
    )
    
    resp4 = requests.put(url, json=move_request_4.model_dump())
    print(f"[PUT] {url}")
    print(f"[Request Body]: {move_request_4.model_dump()}")
    print(f"[Status Code]: {resp4.status_code}")
    
    assert resp4.status_code == 200
    data4 = resp4.json()
    print(f"[Response]:")
    print(f"  - status: {data4['status']}")
    print(f"  - data: {data4['data']}")
    if 'detail' in data4:
        print(f"  - detail: {data4['detail']}")
    
    # 원본 위치와 이름으로 복구되었는지 확인
    final_resp = requests.get(f"{API_BASE_URL}/api/file_content/{test_file}")
    assert final_resp.status_code == 200
    print(f"✅ 원상 복구 성공: {test_file} 파일 존재 확인")
    
    # 변경된 이름의 파일이 없어졌는지 확인
    renamed_check_resp = requests.get(f"{API_BASE_URL}/api/file_content/{renamed_file}")
    assert renamed_check_resp.status_code == 404
    print(f"✅ 변경된 파일 삭제 확인: {renamed_file} 파일 없음\n")
    
    # 최종 상태 확인
    print("=" * 60)
    print("🔍 최종 상태 확인")
    print("=" * 60)
    
    final_check = requests.get(f"{API_BASE_URL}/api/file_content/{test_file}")
    assert final_check.status_code == 200
    print(f"✅ 테스트 완료 후 파일 상태: {test_file} 파일 정상 존재")
    print(f"   → 멱등성 보장: 테스트 전후 파일 위치 동일\n")
    
    print("=" * 60)
    print("🎉 모든 move_file API 테스트 완료!")
    print("=" * 60)
    print("""
실제 사용 예제:
    
# 방법 1: 딕셔너리로 직접 전달
resp = requests.put(f"{API_BASE_URL}/api/move_file", json={{
    "file_path": "docs/example.md",
    "dst_file_path": "docs/archive/example.md"
}})

# 방법 2: MoveFileRequest 모델 사용 (권장)
from shared.model.api_models import MoveFileRequest

request = MoveFileRequest(
    file_path="docs/example.md",
    dst_file_path="docs/archive/example.md"
)
resp = requests.put(f"{API_BASE_URL}/api/move_file", json=request.model_dump())
new_path = resp.json()["data"]
    """)

if __name__ == "__main__":
    test_move_file_api()


