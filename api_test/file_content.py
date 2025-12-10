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

from dotenv import load_dotenv
load_dotenv()
API_BASE_URL = os.getenv("API_BASE_URL", "http://localhost:8001")
print(f"API_BASE_URL: {API_BASE_URL}")

def test_file_content_api():
    """
    /api/file-content 엔드포인트 테스트
    - 정상 응답
    - 잘못된 경로(디렉터리 탈출) 및 없는 파일 대응 테스트
    """
    # 정상 케이스: 존재하는 md 파일의 상대경로
    valid_file_relpath = "docs/겨울 방학 강릉 여행 계획 최종 정리.md"

    url = f"{API_BASE_URL}/api/file-content/{valid_file_relpath}"
    resp = requests.get(url)
    print(f"[GET] {url}")
    print("[status code]:", resp.status_code)
    # print("[response]:", resp.json())
    assert resp.status_code == 200
    assert resp.json()["status"] == "success"
    print("\n파일 내용 일부:")
    print(resp.json()["data"][:100], "...")

    # 경로 위조 시도: ../ 탈출
    bad_path = "/resource/key/secret.txt"
    url = f"{API_BASE_URL}/api/file-content/{bad_path}"
    resp2 = requests.get(url)
    print(f"\n[GET] {url} (디렉터리 탈출 시도) - params:", {"file_path": bad_path})
    print("[status code]:", resp2.status_code)
    print("[response]:", resp2.json())
    assert resp2.status_code == 400

    # 존재하지 않는 파일
    no_file = "docs/not_exist_file.md"
    url = f"{API_BASE_URL}/api/file-content/{no_file}"
    resp3 = requests.get(url)
    print(f"\n[GET] {url} (존재하지 않는 파일) - params:", {"file_path": no_file})
    print("[status code]:", resp3.status_code)
    print("[response]:", resp3.json())
    assert resp3.status_code == 404

if __name__ == "__main__":
    test_file_content_api()
