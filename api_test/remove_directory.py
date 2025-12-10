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

from shared.model.api_models import DirectoryRequest

from dotenv import load_dotenv
load_dotenv()
API_BASE_URL = os.getenv("API_BASE_URL", "http://localhost:8001")
print(f"API_BASE_URL: {API_BASE_URL}")

def ensure_test_directory(dir_path: str):
    """테스트 디렉토리가 존재하는지 확인하고 없으면 생성합니다."""
    full_path = PROJECT_ROOT_DIR / "api" / "resource" / dir_path
    full_path.mkdir(parents=True, exist_ok=True)
    print(f"✅ 테스트 디렉토리 준비 완료: {dir_path}")

def remove_test_directory(dir_path: str):
    """테스트 디렉토리를 삭제합니다."""
    full_path = PROJECT_ROOT_DIR / "api" / "resource" / dir_path
    if full_path.exists() and full_path.is_dir():
        import shutil
        shutil.rmtree(full_path)
        print(f"✅ 테스트 디렉토리 삭제 완료: {dir_path}")

def check_directory_exists(dir_path: str) -> bool:
    """디렉토리가 존재하는지 확인합니다."""
    full_path = PROJECT_ROOT_DIR / "api" / "resource" / dir_path
    return full_path.exists() and full_path.is_dir()

def test_remove_directory_api():
    """
    /api/remove_directory 엔드포인트 테스트
    - 디렉토리 삭제
    - 중첩된 디렉토리 삭제
    - 존재하지 않는 디렉토리 삭제 시도
    - 멱등성 보장 (테스트 후 원상 복구)
    """
    
    test_dir_1 = "docs/test_remove_dir_1"
    test_dir_2 = "docs/test_remove_dir_2"
    nested_dir = "docs/test_remove_nested/level1/level2"
    invalid_dir = "docs/not_exist_remove_dir"
    url = f"{API_BASE_URL}/api/remove_directory"
    
    print("=" * 60)
    print("🔧 테스트 준비: 기존 테스트 디렉토리 정리")
    print("=" * 60)
    
    # 기존 테스트 디렉토리 정리 (시작 상태: 디렉토리 없음)
    test_dirs = [test_dir_1, test_dir_2, nested_dir]
    for dir_path in test_dirs:
        remove_test_directory(dir_path)
    
    print("✅ 테스트 시작 상태: 모든 테스트 디렉토리 없음\n")
    
    # 테스트 케이스 1: 기본 디렉토리 삭제
    print("=" * 60)
    print("테스트 1: 기본 디렉토리 삭제")
    print(f"  삭제 대상: {test_dir_1}")
    print("=" * 60)
    
    # 테스트용 디렉토리 생성
    ensure_test_directory(test_dir_1)
    
    # 삭제 전 디렉토리 존재 확인
    assert check_directory_exists(test_dir_1)
    print(f"✅ 삭제 전 디렉토리 존재 확인: {test_dir_1}")
    
    # 방법 1: 딕셔너리로 직접 전달
    remove_resp = requests.post(url, json={
        "dir_path": test_dir_1,
        "new_dir_path": None
    })
    
    print(f"[POST] {url}")
    print(f"[Request Body]: {{'dir_path': '{test_dir_1}', 'new_dir_path': None}}")
    print(f"[Status Code]: {remove_resp.status_code}")
    
    assert remove_resp.status_code == 200
    remove_data = remove_resp.json()
    print(f"[Response]:")
    print(f"  - status: {remove_data['status']}")
    print(f"  - data: {remove_data['data']}")
    if 'detail' in remove_data:
        print(f"  - detail: {remove_data['detail']}")
    
    # 디렉토리가 실제로 삭제되었는지 확인
    assert not check_directory_exists(test_dir_1)
    print(f"✅ 디렉토리 삭제 확인: {test_dir_1} 디렉토리 없음\n")
    
    # 2초 대기
    print("⏳ 2초 대기 중...")
    time.sleep(2)
    print()
    
    # 테스트 케이스 2: DirectoryRequest 모델 사용하여 삭제
    print("=" * 60)
    print("테스트 2: DirectoryRequest 모델 사용 (권장)")
    print(f"  삭제 대상: {test_dir_2}")
    print("=" * 60)
    
    # 테스트용 디렉토리 생성
    ensure_test_directory(test_dir_2)
    
    # 삭제 전 디렉토리 존재 확인
    assert check_directory_exists(test_dir_2)
    print(f"✅ 삭제 전 디렉토리 존재 확인: {test_dir_2}")
    
    # 방법 2: DirectoryRequest 모델 사용
    remove_request = DirectoryRequest(
        dir_path=test_dir_2,
        new_dir_path=None
    )
    
    remove_resp2 = requests.post(url, json=remove_request.model_dump())
    print(f"[POST] {url}")
    print(f"[Request Body]: {remove_request.model_dump()}")
    print(f"[Status Code]: {remove_resp2.status_code}")
    
    assert remove_resp2.status_code == 200
    remove_data2 = remove_resp2.json()
    print(f"[Response]:")
    print(f"  - status: {remove_data2['status']}")
    print(f"  - data: {remove_data2['data']}")
    if 'detail' in remove_data2:
        print(f"  - detail: {remove_data2['detail']}")
    
    # 디렉토리가 실제로 삭제되었는지 확인
    assert not check_directory_exists(test_dir_2)
    print(f"✅ 디렉토리 삭제 확인: {test_dir_2} 디렉토리 없음\n")
    
    # 2초 대기
    print("⏳ 2초 대기 중...")
    time.sleep(2)
    print()
    
    # 테스트 케이스 3: 중첩된 디렉토리 삭제
    print("=" * 60)
    print("테스트 3: 중첩된 디렉토리 삭제")
    print(f"  삭제 대상: {nested_dir}")
    print("=" * 60)
    
    # 테스트용 디렉토리 생성
    ensure_test_directory(nested_dir)
    
    # 삭제 전 디렉토리 존재 확인
    assert check_directory_exists(nested_dir)
    print(f"✅ 삭제 전 디렉토리 존재 확인: {nested_dir}")
    
    nested_remove_request = DirectoryRequest(
        dir_path=nested_dir,
        new_dir_path=None
    )
    
    nested_remove_resp = requests.post(url, json=nested_remove_request.model_dump())
    print(f"[POST] {url}")
    print(f"[Request Body]: {nested_remove_request.model_dump()}")
    print(f"[Status Code]: {nested_remove_resp.status_code}")
    
    assert nested_remove_resp.status_code == 200
    nested_remove_data = nested_remove_resp.json()
    print(f"[Response]:")
    print(f"  - status: {nested_remove_data['status']}")
    print(f"  - data: {nested_remove_data['data']}")
    if 'detail' in nested_remove_data:
        print(f"  - detail: {nested_remove_data['detail']}")
    
    # 디렉토리가 실제로 삭제되었는지 확인
    assert not check_directory_exists(nested_dir)
    print(f"✅ 중첩된 디렉토리 삭제 확인: {nested_dir} 디렉토리 없음\n")
    
    # 2초 대기
    print("⏳ 2초 대기 중...")
    time.sleep(2)
    print()
    
    # 테스트 케이스 4: 존재하지 않는 디렉토리 삭제 시도
    print("=" * 60)
    print("테스트 4: 존재하지 않는 디렉토리 삭제 시도")
    print(f"  삭제 대상: {invalid_dir}")
    print("=" * 60)
    
    invalid_remove_request = DirectoryRequest(
        dir_path=invalid_dir,
        new_dir_path=None
    )
    
    invalid_remove_resp = requests.post(url, json=invalid_remove_request.model_dump())
    print(f"[POST] {url}")
    print(f"[Request Body]: {invalid_remove_request.model_dump()}")
    print(f"[Status Code]: {invalid_remove_resp.status_code}")
    error_data = invalid_remove_resp.json()
    print(f"[Response]: {error_data}")
    if 'detail' in error_data:
        print(f"[Detail]: {error_data['detail']}")
    
    assert invalid_remove_resp.status_code == 404
    print(f"✅ 존재하지 않는 디렉토리 삭제 테스트 성공: 404 에러\n")
    
    # 최종 정리 - 멱등성 보장 (시작 상태로 복구: 디렉토리 없음)
    print("=" * 60)
    print("🔄 테스트 정리: 원상 복구 (멱등성 보장)")
    print("=" * 60)
    
    # 모든 테스트 디렉토리 삭제 (시작 상태로 복구)
    # 최상위 디렉토리만 삭제하면 하위 디렉토리도 함께 삭제됨
    all_test_dirs = [
        test_dir_1,
        test_dir_2,
        "docs/test_remove_nested",  # 최상위 디렉토리만 삭제 (하위 디렉토리 포함)
    ]
    
    # API를 사용하여 최상위 디렉토리 삭제
    for dir_path in all_test_dirs:
        if check_directory_exists(dir_path):
            remove_request = DirectoryRequest(
                dir_path=dir_path,
                new_dir_path=None
            )
            try:
                cleanup_resp = requests.post(url, json=remove_request.model_dump())
                if cleanup_resp.status_code == 200:
                    print(f"✅ API로 디렉토리 삭제: {dir_path}")
                else:
                    # API 실패 시 로컬 삭제
                    remove_test_directory(dir_path)
                    print(f"✅ 로컬로 디렉토리 삭제: {dir_path}")
            except Exception as e:
                # 예외 발생 시 로컬 삭제
                remove_test_directory(dir_path)
                print(f"✅ 로컬로 디렉토리 삭제: {dir_path} (에러: {e})")
    
    print("\n✅ 모든 테스트 디렉토리 정리 완료 - 테스트 전후 상태 동일 (디렉토리 없음)\n")
    
    print("=" * 60)
    print("🎉 모든 remove_directory API 테스트 완료!")
    print("=" * 60)
    print("""
실제 사용 예제:
    
# 방법 1: 딕셔너리로 직접 전달
resp = requests.post(f"{API_BASE_URL}/api/remove_directory", json={{
    "dir_path": "docs/old_folder",
    "new_dir_path": None
}})
deleted_path = resp.json()["data"]

# 방법 2: DirectoryRequest 모델 사용 (권장)
from shared.model.api_models import DirectoryRequest

request = DirectoryRequest(
    dir_path="docs/old_folder",
    new_dir_path=None
)
resp = requests.post(
    f"{API_BASE_URL}/api/remove_directory",
    json=request.model_dump()
)
deleted_path = resp.json()["data"]

# 여러 디렉토리 순차 삭제
dirs_to_remove = ["docs/temp1", "docs/temp2", "docs/temp3"]
for dir_path in dirs_to_remove:
    request = DirectoryRequest(dir_path=dir_path, new_dir_path=None)
    resp = requests.post(
        f"{API_BASE_URL}/api/remove_directory",
        json=request.model_dump()
    )
    print(f"삭제 완료: {{resp.json()['data']}}")
    """)

if __name__ == "__main__":
    test_remove_directory_api()

