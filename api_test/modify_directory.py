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

def test_modify_directory_api():
    """
    /api/modify_directory 엔드포인트 테스트
    - 디렉토리 생성
    - 디렉토리 이름 변경
    - 중첩된 디렉토리 생성
    - 에러 케이스 테스트
    - 멱등성 보장 (테스트 후 원상 복구)
    """
    
    test_dir_1 = "docs/test_dir_create"
    test_dir_2 = "docs/test_dir_rename"
    test_dir_renamed = "docs/test_dir_renamed"
    nested_dir = "docs/test_nested/level1/level2"
    invalid_dir = "docs/not_exist_dir"
    url = f"{API_BASE_URL}/api/modify_directory"
    
    print("=" * 60)
    print("🔧 테스트 준비: 기존 테스트 디렉토리 정리")
    print("=" * 60)
    
    # 기존 테스트 디렉토리 정리
    test_dirs = [test_dir_1, test_dir_2, test_dir_renamed, nested_dir]
    for dir_path in test_dirs:
        remove_test_directory(dir_path)
    print()
    
    # 테스트 케이스 1: 디렉토리 생성
    print("=" * 60)
    print("테스트 1: 디렉토리 생성")
    print(f"  생성 대상: {test_dir_1}")
    print("=" * 60)
    
    # 디렉토리가 존재하지 않는지 확인
    assert not check_directory_exists(test_dir_1), f"테스트 전 {test_dir_1}가 이미 존재합니다."
    print(f"✅ 생성 전 디렉토리 없음 확인: {test_dir_1}")
    
    # 방법 1: 딕셔너리로 직접 전달
    create_resp = requests.post(url, json={
        "dir_path": None,
        "new_dir_path": test_dir_1
    })
    
    print(f"[POST] {url}")
    print(f"[Request Body]: {{'dir_path': None, 'new_dir_path': '{test_dir_1}'}}")
    print(f"[Status Code]: {create_resp.status_code}")
    
    assert create_resp.status_code == 200
    data1 = create_resp.json()
    print(f"[Response]:")
    print(f"  - status: {data1['status']}")
    print(f"  - data: {data1['data']}")
    if 'detail' in data1:
        print(f"  - detail: {data1['detail']}")
    
    # 디렉토리가 실제로 생성되었는지 확인
    assert check_directory_exists(test_dir_1)
    print(f"✅ 디렉토리 생성 확인: {test_dir_1} 디렉토리 존재\n")
    
    # 2초 대기
    print("⏳ 2초 대기 중...")
    time.sleep(2)
    print()
    
    # 테스트 케이스 2: DirectoryRequest 모델 사용하여 디렉토리 생성
    print("=" * 60)
    print("테스트 2: DirectoryRequest 모델 사용 (권장)")
    print(f"  생성 대상: {test_dir_2}")
    print("=" * 60)
    
    # 디렉토리가 존재하지 않는지 확인
    assert not check_directory_exists(test_dir_2)
    print(f"✅ 생성 전 디렉토리 없음 확인: {test_dir_2}")
    
    # 방법 2: DirectoryRequest 모델 사용
    create_request = DirectoryRequest(
        dir_path=None,
        new_dir_path=test_dir_2
    )
    
    create_resp2 = requests.post(url, json=create_request.model_dump())
    print(f"[POST] {url}")
    print(f"[Request Body]: {create_request.model_dump()}")
    print(f"[Status Code]: {create_resp2.status_code}")
    
    assert create_resp2.status_code == 200
    data2 = create_resp2.json()
    print(f"[Response]:")
    print(f"  - status: {data2['status']}")
    print(f"  - data: {data2['data']}")
    if 'detail' in data2:
        print(f"  - detail: {data2['detail']}")
    
    # 디렉토리가 실제로 생성되었는지 확인
    assert check_directory_exists(test_dir_2)
    print(f"✅ 디렉토리 생성 확인: {test_dir_2} 디렉토리 존재\n")
    
    # 2초 대기
    print("⏳ 2초 대기 중...")
    time.sleep(2)
    print()
    
    # 테스트 케이스 3: 디렉토리 이름 변경
    print("=" * 60)
    print("테스트 3: 디렉토리 이름 변경")
    print(f"  {test_dir_2} → {test_dir_renamed}")
    print("=" * 60)
    
    # 원본 디렉토리가 존재하는지 확인
    assert check_directory_exists(test_dir_2)
    print(f"✅ 변경 전 디렉토리 존재 확인: {test_dir_2}")
    
    # 변경될 디렉토리가 존재하지 않는지 확인
    assert not check_directory_exists(test_dir_renamed)
    print(f"✅ 변경 후 디렉토리 없음 확인: {test_dir_renamed}")
    
    rename_request = DirectoryRequest(
        dir_path=test_dir_2,
        new_dir_path=test_dir_renamed
    )
    
    rename_resp = requests.post(url, json=rename_request.model_dump())
    print(f"[POST] {url}")
    print(f"[Request Body]: {rename_request.model_dump()}")
    print(f"[Status Code]: {rename_resp.status_code}")
    
    assert rename_resp.status_code == 200
    data3 = rename_resp.json()
    print(f"[Response]:")
    print(f"  - status: {data3['status']}")
    print(f"  - data: {data3['data']}")
    if 'detail' in data3:
        print(f"  - detail: {data3['detail']}")
    
    # 변경된 디렉토리가 존재하는지 확인
    assert check_directory_exists(test_dir_renamed)
    print(f"✅ 디렉토리 이름 변경 확인: {test_dir_renamed} 디렉토리 존재")
    
    # 원본 디렉토리가 없어졌는지 확인
    assert not check_directory_exists(test_dir_2)
    print(f"✅ 원본 디렉토리 삭제 확인: {test_dir_2} 디렉토리 없음\n")
    
    # 2초 대기
    print("⏳ 2초 대기 중...")
    time.sleep(2)
    print()
    
    # 테스트 케이스 4: 중첩된 디렉토리 생성
    print("=" * 60)
    print("테스트 4: 중첩된 디렉토리 생성")
    print(f"  생성 대상: {nested_dir}")
    print("=" * 60)
    
    # 중첩된 디렉토리가 존재하지 않는지 확인
    assert not check_directory_exists(nested_dir)
    print(f"✅ 생성 전 디렉토리 없음 확인: {nested_dir}")
    
    nested_request = DirectoryRequest(
        dir_path=None,
        new_dir_path=nested_dir
    )
    
    nested_resp = requests.post(url, json=nested_request.model_dump())
    print(f"[POST] {url}")
    print(f"[Request Body]: {nested_request.model_dump()}")
    print(f"[Status Code]: {nested_resp.status_code}")
    
    assert nested_resp.status_code == 200
    data4 = nested_resp.json()
    print(f"[Response]:")
    print(f"  - status: {data4['status']}")
    print(f"  - data: {data4['data']}")
    if 'detail' in data4:
        print(f"  - detail: {data4['detail']}")
    
    # 중첩된 디렉토리가 실제로 생성되었는지 확인
    assert check_directory_exists(nested_dir)
    print(f"✅ 중첩된 디렉토리 생성 확인: {nested_dir} 디렉토리 존재\n")
    
    # 2초 대기
    print("⏳ 2초 대기 중...")
    time.sleep(2)
    print()
    
    # 테스트 케이스 5: 존재하지 않는 디렉토리 이름 변경 시도
    print("=" * 60)
    print("테스트 5: 존재하지 않는 디렉토리 이름 변경 시도")
    print(f"  변경 대상: {invalid_dir} → {test_dir_renamed}")
    print("=" * 60)
    
    invalid_rename_request = DirectoryRequest(
        dir_path=invalid_dir,
        new_dir_path=test_dir_renamed
    )
    
    invalid_rename_resp = requests.post(url, json=invalid_rename_request.model_dump())
    print(f"[POST] {url}")
    print(f"[Request Body]: {invalid_rename_request.model_dump()}")
    print(f"[Status Code]: {invalid_rename_resp.status_code}")
    error_data = invalid_rename_resp.json()
    print(f"[Response]: {error_data}")
    if 'detail' in error_data:
        print(f"[Detail]: {error_data['detail']}")
    
    assert invalid_rename_resp.status_code == 404
    print(f"✅ 존재하지 않는 디렉토리 테스트 성공: 404 에러\n")
    
    # 테스트 케이스 6: 이미 존재하는 디렉토리명으로 변경 시도
    print("=" * 60)
    print("테스트 6: 이미 존재하는 디렉토리명으로 변경 시도")
    print(f"  {test_dir_1} → {test_dir_renamed} (이미 존재)")
    print("=" * 60)
    
    duplicate_rename_request = DirectoryRequest(
        dir_path=test_dir_1,
        new_dir_path=test_dir_renamed
    )
    
    duplicate_rename_resp = requests.post(url, json=duplicate_rename_request.model_dump())
    print(f"[POST] {url}")
    print(f"[Request Body]: {duplicate_rename_request.model_dump()}")
    print(f"[Status Code]: {duplicate_rename_resp.status_code}")
    error_data = duplicate_rename_resp.json()
    print(f"[Response]: {error_data}")
    if 'detail' in error_data:
        print(f"[Detail]: {error_data['detail']}")
    
    assert duplicate_rename_resp.status_code == 400
    print(f"✅ 중복 디렉토리명 테스트 성공: 400 에러\n")
    
    # 테스트 케이스 7: 잘못된 요청 (파라미터 누락)
    print("=" * 60)
    print("테스트 7: 잘못된 요청 (파라미터 누락)")
    print("=" * 60)
    
    invalid_request = DirectoryRequest(
        dir_path=None,
        new_dir_path=None
    )
    
    invalid_resp = requests.post(url, json=invalid_request.model_dump())
    print(f"[POST] {url}")
    print(f"[Request Body]: {invalid_request.model_dump()}")
    print(f"[Status Code]: {invalid_resp.status_code}")
    error_data = invalid_resp.json()
    print(f"[Response]: {error_data}")
    if 'detail' in error_data:
        print(f"[Detail]: {error_data['detail']}")
    
    assert invalid_resp.status_code == 400
    print(f"✅ 잘못된 요청 테스트 성공: 400 에러\n")
    
    # 테스트 케이스 8: 원상 복구 (멱등성 보장)
    print("=" * 60)
    print("테스트 8: 원상 복구 (멱등성 보장)")
    print("=" * 60)
    
    # 변경된 디렉토리를 원래 이름으로 복구
    restore_request = DirectoryRequest(
        dir_path=test_dir_renamed,
        new_dir_path=test_dir_2
    )
    
    restore_resp = requests.post(url, json=restore_request.model_dump())
    print(f"[POST] {url}")
    print(f"[Request Body]: {restore_request.model_dump()}")
    print(f"[Status Code]: {restore_resp.status_code}")
    
    assert restore_resp.status_code == 200
    restore_data = restore_resp.json()
    print(f"[Response]:")
    print(f"  - status: {restore_data['status']}")
    print(f"  - data: {restore_data['data']}")
    if 'detail' in restore_data:
        print(f"  - detail: {restore_data['detail']}")
    print(f"✅ 디렉토리 복구 성공: {test_dir_renamed} → {test_dir_2}")
    
    # 복구 확인
    assert check_directory_exists(test_dir_2)
    assert not check_directory_exists(test_dir_renamed)
    print(f"✅ 복구 확인: {test_dir_2} 디렉토리 존재, {test_dir_renamed} 디렉토리 없음\n")
    
    # 최종 정리 - 멱등성 보장
    print("=" * 60)
    print("🔄 테스트 정리: 원상 복구 (멱등성 보장)")
    print("=" * 60)
    
    # 생성한 디렉토리들 정리
    cleanup_dirs = [test_dir_1, test_dir_2, test_dir_renamed, nested_dir]
    for dir_path in cleanup_dirs:
        if check_directory_exists(dir_path):
            remove_test_directory(dir_path)
    
    print("\n✅ 모든 테스트 디렉토리 정리 완료 - 테스트 전후 상태 동일\n")
    
    print("=" * 60)
    print("🎉 모든 modify_directory API 테스트 완료!")
    print("=" * 60)
    print("""
실제 사용 예제:
    
# 방법 1: 딕셔너리로 직접 전달

# 디렉토리 생성
resp = requests.post(f"{API_BASE_URL}/api/modify_directory", json={{
    "current_path": None,
    "new_name": "docs/new_folder"
}})
created_path = resp.json()["data"]

# 디렉토리 이름 변경
resp = requests.post(f"{API_BASE_URL}/api/modify_directory", json={{
    "current_path": "docs/old_folder",
    "new_name": "docs/new_folder"
}})
renamed_path = resp.json()["data"]

# 방법 2: DirectoryRequest 모델 사용 (권장)
from shared.model.api_models import DirectoryRequest

# 디렉토리 생성
request = DirectoryRequest(
    current_path=None,
    new_name="docs/new_folder"
)
resp = requests.post(
    f"{API_BASE_URL}/api/modify_directory",
    json=request.model_dump()
)
created_path = resp.json()["data"]

# 디렉토리 이름 변경
request = DirectoryRequest(
    current_path="docs/old_folder",
    new_name="docs/new_folder"
)
resp = requests.post(
    f"{API_BASE_URL}/api/modify_directory",
    json=request.model_dump()
)
renamed_path = resp.json()["data"]

# 중첩된 디렉토리 생성
request = DirectoryRequest(
    current_path=None,
    new_name="docs/투자/새폴더"
)
resp = requests.post(
    f"{API_BASE_URL}/api/modify_directory",
    json=request.model_dump()
)
# 부모 디렉토리가 없으면 자동 생성됨
    """)

if __name__ == "__main__":
    test_modify_directory_api()

