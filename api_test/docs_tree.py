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

# FastAPI 서버가 실행되고 있는 주소
from dotenv import load_dotenv
load_dotenv()
API_BASE_URL = os.getenv("API_BASE_URL", "http://localhost:8001")
print(f"API_BASE_URL: {API_BASE_URL}")

def test_api_docs():
    # /api/docs 엔드포인트에 요청
    response = requests.get(f"{API_BASE_URL}/api/docs_tree")
    print("[/api/docs_tree] status code:", response.status_code)
    print()
    assert response.status_code == 200

    data = response.json()
    print("API response:", data)

    # 역직렬화 함수 가져오기
    from shared.model.docs_tree import deserialize_docs_tree, DocDirectory

    # response["data"] 필드에 문서 트리 데이터가 있음
    docs_tree = deserialize_docs_tree(data["data"])
    print()
    print("Deserialized docs_tree (type):", type(docs_tree))

    # 예시: docs_tree 구조 출력
    def print_tree(node, indent=0):
        spacer = "  " * indent
        print(f"{spacer}- {node.name} ({node.kind}, modified_at={node.modified_at})")
        if hasattr(node, "children"):
            for child in node.children:
                print_tree(child, indent + 1)

    print_tree(docs_tree)

if __name__ == "__main__":
    test_api_docs()
