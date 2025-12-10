"""
일반 API 라우터
"""
from shared.model.api_models import CommonRequest
from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from shared.model.api_models import ChatRequest, FileRequest, MoveFileRequest, CommonResponse, DirectoryRequest
from shared.model.docs_tree import build_docs_tree, normalize_path
from shared.model.llm import get_llm
from shared.db_manager.redis_manager import redis_manager
from prompts.prompt_templates import DEFAULT_SYSTEM
from pathlib import Path
from datetime import datetime
from typing import Union
import shutil

# 벡터 DB 동기화
from utils.vector_helper import sync_file_delete, sync_file_move, sync_category_delete, sync_category_rename
from shared.llm_tools.tools import list_files, read_file, search_similar_documents, service_information, web_ui_usage_guide
from langchain_core.messages import HumanMessage, AIMessage, ToolMessage

router = APIRouter(prefix="/api", tags=["api"])

# ------------------------------------------------------------
# 유틸리티 함수
# ------------------------------------------------------------
def validate_path(file_path: Path, allowed_root: Union[Path, str] ='resource/docs', exist_check: bool = True, for_md_file: bool = True) -> Path:
    """
    파일 경로 검증 - 디렉토리 탈출/경로 위조 방지, md 파일 존재 여부 체크
    """
    allowed_root = Path(allowed_root).resolve()
    try:
        file_path_abs = file_path.resolve(strict=False)
    except Exception:
        raise HTTPException(status_code=400, detail="잘못된 파일 경로입니다.")

    if allowed_root not in file_path_abs.parents and allowed_root != file_path_abs:
        raise HTTPException(status_code=400, detail="잘못된 파일 경로입니다.")

    if exist_check and for_md_file and not(file_path.is_file() and file_path.suffix.lower() == ".md"):
        raise HTTPException(status_code=404, detail="md 파일을 찾을 수 없습니다.")

    if exist_check and not for_md_file and not(file_path.is_dir()):
        raise HTTPException(status_code=404, detail="디렉토리를 찾을 수 없습니다.")

    return file_path


# ------------------------------------------------------------
# 엔드포인트
# ------------------------------------------------------------
@router.get("/")
async def info():
    """
    API 정보 조회 - API의 기본 정보와 사용 가능한 엔드포인트 목록을 반환합니다.
    
    Returns:
        dict: API 메타데이터
            - api_name (str): API 이름
            - version (str): API 버전
            - purpose (str): API 목적
            - available_methods (list[str]): 사용 가능한 엔드포인트 목록
            - timestamp (str): 현재 시간 (ISO 8601 형식)
    
    Examples:
        # API 정보 조회
        resp = requests.get(f"{API_BASE_URL}/api/")
        print(resp.json()["api_name"])  # "NBD API"
        print(resp.json()["available_methods"])  # 사용 가능한 엔드포인트 리스트
    """
    return {
        "api_name": "NBD API",
        "version": "0.0.1",
        "purpose": "NBD API (development version)",
        "available_methods": [
            "GET[/api/docs_tree]",
            "GET[/api/file_content/{file_path}]",
            "POST[/api/is_file_updated]",
            "PUT[/api/move_file]",
            "DELETE[/api/delete_file]",
            "PUT[/api/modify_directory]",
            "DELETE[/api/remove_directory]",
            "POST[/api/chat]",
            "POST[/api/dev/llm_setting]",
        ],
        "timestamp": datetime.now().isoformat()
    }


@router.get("/docs_tree")
async def get_docs_tree() -> CommonResponse:
    """
    문서 디렉터리 트리 조회 - docs 디렉터리의 전체 구조를 트리 형태로 반환합니다.
    
    최신 수정 기준(내림차순)으로 정렬된 docs 디렉터리 트리 구조를 반환합니다.
    각 노드는 파일 또는 디렉터리 정보를 포함하며, 재귀적으로 자식 노드들을 포함합니다.
    
    Returns:
        CommonResponse:
            - data (dict): 문서 트리 구조
              각 노드는 다음 속성을 포함:
              * name (str): 파일/디렉터리 이름
              * path (str): 상대 경로
              * kind (str): "file" 또는 "directory"
              * modified_at (float): 수정 시간 (Unix timestamp)
              * children (list, 디렉터리인 경우): 하위 노드 리스트
    
    Examples:
        # 문서 트리 조회
        resp = requests.get(f"{API_BASE_URL}/api/docs_tree")
        data = resp.json()
        
        # deserialize하여 DocDirectory 객체로 변환
        from shared.model.docs_tree import deserialize_docs_tree
        doc_tree = deserialize_docs_tree(data["data"])
        
        # 트리 순회
        print(doc_tree.name)  # 루트 디렉터리 이름
        for child in doc_tree.children:
            print(f"{child.name} ({child.kind})")
    """
    docs_tree = build_docs_tree(Path("resource/docs"))
    response = CommonResponse(
        status="success",
        how_to_use="deserialize_docs_tree(response.data) → DocDirectory | Attributes: [name, path, kind, modified_at, children[...]]",
        data=docs_tree.model_dump()
    )
    return response


@router.get("/file_content/{file_path:path}")
async def get_file_content(file_path: Path) -> CommonResponse:
    """
    파일 내용 조회 - 지정한 마크다운 파일의 내용을 반환합니다.
    
    주어진 경로의 마크다운(.md) 파일의 전체 텍스트 내용을 UTF-8 인코딩으로 읽어 반환합니다.
    파일 경로는 docs 디렉터리 내부로 제한되며, 디렉터리 탈출 시도는 차단됩니다.
    
    Path Parameters:
        - file_path (str, 필수): 읽을 파일의 상대 경로
          형식: "docs/.../xxx.md"
          예시: "docs/example.md", "docs/투자/투자전략.md"
    
    Returns:
        CommonResponse:
            - data (str): 마크다운 파일의 원본 텍스트 (raw markdown)
            - ancillary (dict): 추가 정보
              * modified_at (float): 파일 수정 시간 (Unix timestamp)
    
    Raises:
        - 400: 잘못된 파일 경로 (디렉터리 탈출 시도)
        - 404: 파일을 찾을 수 없거나 .md 파일이 아님
        - 500: 파일 읽기 실패 (권한, 인코딩 오류 등)
    
    Examples:
        # 파일 내용 조회
        file_path = "docs/example.md"
        resp = requests.get(f"{API_BASE_URL}/api/file_content/{file_path}")
        data = resp.json()
        
        content = data["data"]  # 마크다운 원본 텍스트
        modified_at = data["ancillary"]["modified_at"]  # 수정 시간
        
        # 나중에 파일 업데이트 확인 시 사용
        # modified_at 값을 저장해두고 is_file_updated API로 확인
    """
    print(f"file_path: {file_path}")
    target_path = validate_path(Path('resource') / Path(file_path))

    try:
        # 파일 내용 읽기 (UTF-8)
        with open(target_path, "r", encoding="utf-8") as f:
            content = f.read()
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"파일 읽기 실패: {e}")

    return CommonResponse(
        status="success",
        how_to_use="response.data → 요청한 md 파일의 텍스트(raw 마크다운) | response.ancillary.modified_at → 파일 수정 시간",
        data=content,
        ancillary={
            "modified_at": target_path.stat().st_mtime
        }
    )


@router.post("/is_file_updated")
async def is_file_updated(request: FileRequest) -> CommonResponse:
    """
    파일 업데이트 확인 - 클라이언트가 가진 파일이 최신 버전인지 확인합니다.
    
    클라이언트가 보유한 파일의 수정 시간과 서버의 실제 파일 수정 시간을 비교하여
    파일 업데이트 여부를 확인합니다. 캐싱된 파일의 유효성을 검증하는 데 유용합니다.
    
    Request Body:
        - file_path (str, 필수): 확인할 파일의 상대 경로
          예시: "docs/example.md"
        - modified_at (float, 필수): 클라이언트가 보유한 파일의 수정 시간
          Unix timestamp 형식 (예: 1699999999.123456)
    
    Returns:
        CommonResponse:
            - data (bool): 파일 업데이트 여부
              * True: 서버 파일이 더 최신 → 클라이언트는 파일을 다시 가져와야 함
              * False: 클라이언트 파일이 최신 → 업데이트 불필요
            - ancillary (dict): 추가 정보
              * client_modified_at (float): 클라이언트가 제공한 수정 시간
              * server_modified_at (float): 서버의 실제 수정 시간
    
    Raises:
        - 404: 파일을 찾을 수 없음
    
    Examples:
        # 1. 파일 내용 조회 시 modified_at 저장
        resp = requests.get(f"{API_BASE_URL}/api/file_content/docs/example.md")
        data = resp.json()
        content = data["data"]
        modified_at = data["ancillary"]["modified_at"]
        
        # 2-1. 방법 1: 딕셔너리로 직접 전달
        check_resp = requests.post(f"{API_BASE_URL}/api/is_file_updated", json={
            "file_path": "docs/example.md",
            "modified_at": modified_at
        })
        
        # 2-2. 방법 2: FileRequest 모델 사용 (권장)
        from shared.model.api_models import FileRequest
        
        request = FileRequest(
            file_path="docs/example.md",
            modified_at=modified_at
        )
        check_resp = requests.post(
            f"{API_BASE_URL}/api/is_file_updated",
            json=request.model_dump()
        )
        
        # 3. 업데이트 여부에 따라 처리
        if check_resp.json()["data"]:
            # 파일이 업데이트됨 → 새로운 내용 가져오기
            new_content = requests.get(
                f"{API_BASE_URL}/api/file_content/docs/example.md"
            )
            # 캐시 갱신
        else:
            # 파일이 최신 상태 → 캐시된 내용 사용
            pass
    """
    print(f"request: {request}")
    file_path = request.file_path
    modified_at = request.modified_at
    
    # 파일 경로 검증
    target_path = validate_path(Path('resource') / Path(file_path))
    server_modified_at = target_path.stat().st_mtime
    is_updated = modified_at < server_modified_at
    
    return CommonResponse(
        status="success",
        how_to_use="response.data → 파일 업데이트 여부 (True: 업데이트됨, False: 최신 상태)",
        data=is_updated,
        ancillary={
            "client_modified_at": modified_at,
            "server_modified_at": server_modified_at
        }
    )


@router.put("/move_file")
async def move_file(request: MoveFileRequest) -> CommonResponse:
    """
    파일 이동 - 지정한 파일을 새로운 경로로 이동합니다.
    
    주어진 파일 경로의 마크다운 파일을 새로운 경로로 이동시킵니다.
    파일 경로는 docs 디렉터리 내부로 제한되며, 디렉터리 탈출 시도는 차단됩니다.
    대상 경로에 동일한 이름의 파일이 있을 경우 덮어씁니다.
    
    Request Body:
        - file_path (str, 필수): 이동할 파일의 상대 경로
          예시: "docs/example.md", "docs/투자/투자전략.md"
        - dst_file_path (str, 필수): 이동할 목적지 파일의 상대 경로
          예시: "docs/new/example.md", "docs/투자/새전략.md"
    
    Returns:
        CommonResponse:
            - data (str): 이동된 파일의 상대 경로
              예시: "docs/moved/test.md"
    
    Raises:
        - 400: 잘못된 파일 경로 (디렉터리 탈출 시도)
        - 404: 원본 파일을 찾을 수 없거나 .md 파일이 아님
        - 500: 파일 이동 실패 (권한, 디스크 공간 부족 등)
    
    Examples:
        # 방법 1: 딕셔너리로 직접 전달
        resp = requests.put(f"{API_BASE_URL}/api/move_file", json={
            "file_path": "docs/example.md",
            "dst_file_path": "docs/archive/example.md"
        })
        new_path = resp.json()["data"]
        
        # 방법 2: MoveFileRequest 모델 사용 (권장)
        from shared.model.api_models import MoveFileRequest
        
        request = MoveFileRequest(
            file_path="docs/example.md",
            dst_file_path="docs/archive/example.md"
        )
        resp = requests.put(
            f"{API_BASE_URL}/api/move_file",
            json=request.model_dump()
        )
        new_path = resp.json()["data"]
        
        # 파일 이름 변경
        request = MoveFileRequest(
            file_path="docs/old_name.md",
            dst_file_path="docs/new_name.md"
        )
        resp = requests.put(f"{API_BASE_URL}/api/move_file", json=request.model_dump())
        
        # 다른 디렉터리로 이동하면서 이름 변경
        request = MoveFileRequest(
            file_path="docs/투자/투자전략.md",
            dst_file_path="docs/전략/새로운투자전략.md"
        )
        resp = requests.put(f"{API_BASE_URL}/api/move_file", json=request.model_dump())
    """
    print(f"request: {request}")
    file_path = validate_path(Path('resource') / request.file_path)
    dst_file_path = validate_path(Path('resource') / request.dst_file_path, exist_check=False)
    print(f"{file_path} -> {dst_file_path}")

    dst_file_path.parent.mkdir(parents=True, exist_ok=True)
    file_path.replace(dst_file_path)

    normalized_path = normalize_path(dst_file_path, Path('resource/docs'))
    
    # 벡터 DB 동기화
    old_normalized = normalize_path(file_path, Path('resource/docs'))
    sync_file_move(old_normalized, normalized_path)
    
    return CommonResponse(
        status="success",
        how_to_use="response.data → 파일 이동 경로",
        data=normalized_path
    )


@router.delete("/delete_file")
async def delete_file(request: FileRequest) -> CommonResponse:
    """
    파일 삭제 - 지정한 파일을 삭제합니다.
    
    주어진 파일 경로의 마크다운 파일을 영구적으로 삭제합니다.
    파일 경로는 docs 디렉터리 내부로 제한되며, 디렉터리 탈출 시도는 차단됩니다.
    삭제된 파일은 복구할 수 없으므로 주의가 필요합니다.
    
    Request Body:
        - file_path (str, 필수): 삭제할 파일의 상대 경로
          예시: "docs/example.md", "docs/temp/test.md"
    
    Returns:
        CommonResponse:
            - data (str): 삭제된 파일의 상대 경로
              예시: "docs/example.md"
    
    Raises:
        - 400: 잘못된 파일 경로 (디렉터리 탈출 시도)
        - 404: 파일을 찾을 수 없거나 .md 파일이 아님
        - 500: 파일 삭제 실패 (권한 부족 등)
    
    Examples:
        # 방법 1: 딕셔너리로 직접 전달
        resp = requests.delete(f"{API_BASE_URL}/api/delete_file", json={
            "file_path": "docs/temp.md"
        })
        deleted_path = resp.json()["data"]
        
        # 방법 2: FileRequest 모델 사용 (권장)
        from shared.model.api_models import FileRequest
        
        request = FileRequest(
            file_path="docs/temp.md",
            modified_at=0  # 삭제 시에는 사용되지 않지만 필수 필드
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
            print(f"삭제 완료: {resp.json()['data']}")
    """
    print(f"request: {request}")
    file_path = validate_path(Path('resource') / request.file_path)
    normalized_path = normalize_path(file_path, Path('resource/docs'))
    
    # 파일 삭제
    file_path.unlink()
    
    # 벡터 DB 동기화
    sync_file_delete(normalized_path)
    
    return CommonResponse(
        status="success",
        how_to_use="response.data → 파일 삭제 경로",
        data=normalized_path
    )


@router.put("/modify_directory")
async def modify_directory(request: DirectoryRequest) -> CommonResponse:
    """
    디렉토리 생성 또는 이름 변경 - 지정한 디렉토리를 생성하거나 이름을 변경합니다.
    
    두 가지 작업을 지원합니다:
    1. 디렉토리 생성: `current_path`가 없고 `new_name`만 제공되면 새 디렉토리 생성
    2. 이름 변경: `current_path`와 `new_name`이 모두 제공되면 기존 디렉토리 이름 변경
    
    디렉토리 경로는 docs 디렉터리 내부로 제한되며, 디렉터리 탈출 시도는 차단됩니다.
    이름 변경 시 동일한 이름의 디렉터리가 이미 존재하면 에러가 발생합니다.
    
    Request Body:
        - current_path (str, 선택): 기존 디렉토리의 상대 경로 (이름 변경 시 필수)
          예시: "docs/old_folder", "docs/투자/기존폴더"
        - new_name (str, 선택): 새 디렉토리 이름 또는 변경할 이름
          예시: "new_folder", "새폴더", "docs/투자/새폴더"
    
    동작 방식:
        - current_path가 None이고 new_name이 있으면 → 디렉토리 생성
        - current_path와 new_name이 모두 있으면 → 디렉토리 이름 변경
        - 그 외의 경우 → 400 에러
    
    Returns:
        CommonResponse:
            - data (str): 생성되거나 변경된 디렉토리의 상대 경로
              예시: "docs/new_folder", "docs/투자/새폴더"
    
    Raises:
        - 400: 잘못된 요청 (필수 파라미터 누락 또는 잘못된 조합)
        - 400: 이미 동일한 이름의 디렉터리가 존재함 (이름 변경 시)
        - 400: 잘못된 디렉토리 경로 (디렉터리 탈출 시도)
        - 404: 변경할 디렉토리를 찾을 수 없음
        - 500: 디렉토리 생성/변경 실패 (권한 부족, 디스크 공간 부족 등)
    
    Examples:
        # 방법 1: 딕셔너리로 직접 전달
        
        # 1-1. 디렉토리 생성
        resp = requests.post(f"{API_BASE_URL}/api/modify_directory", json={
            "current_path": None,
            "new_name": "docs/new_folder"
        })
        created_path = resp.json()["data"]  # "docs/new_folder"
        
        # 1-2. 디렉토리 이름 변경
        resp = requests.post(f"{API_BASE_URL}/api/modify_directory", json={
            "current_path": "docs/old_folder",
            "new_name": "docs/new_folder"
        })
        renamed_path = resp.json()["data"]  # "docs/new_folder"
        
        # 방법 2: DirectoryRequest 모델 사용 (권장)
        from shared.model.api_models import DirectoryRequest
        
        # 2-1. 디렉토리 생성
        request = DirectoryRequest(
            current_path=None,
            new_name="docs/new_folder"
        )
        resp = requests.post(
            f"{API_BASE_URL}/api/modify_directory",
            json=request.model_dump()
        )
        created_path = resp.json()["data"]
        
        # 2-2. 디렉토리 이름 변경
        request = DirectoryRequest(
            current_path="docs/old_folder",
            new_name="docs/new_folder"
        )
        resp = requests.post(
            f"{API_BASE_URL}/api/modify_directory",
            json=request.model_dump()
        )
        renamed_path = resp.json()["data"]
        
        # 2-3. 중첩된 디렉토리 생성
        request = DirectoryRequest(
            current_path=None,
            new_name="docs/투자/새폴더"
        )
        resp = requests.post(
            f"{API_BASE_URL}/api/modify_directory",
            json=request.model_dump()
        )
        # 부모 디렉토리가 없으면 자동 생성됨
        
        # 2-4. 중첩된 디렉토리 이름 변경
        request = DirectoryRequest(
            current_path="docs/투자/기존폴더",
            new_name="docs/투자/새폴더"
        )
        resp = requests.post(
            f"{API_BASE_URL}/api/modify_directory",
            json=request.model_dump()
        )
    """
    print(f"request: {request}")

    # 디렉토리 생성
    if request.dir_path is None and request.new_dir_path is not None:
        new_path = validate_path(Path('resource') / request.new_dir_path, exist_check=False, for_md_file=False)
        new_path.mkdir(parents=True, exist_ok=True)
        normalized_path = normalize_path(new_path, Path('resource/docs'))
        return CommonResponse(
            status="success",
            how_to_use="response.data → 생성된 디렉토리 경로",
            data=normalized_path
        )
    
    # 디렉토리 이름 변경
    elif request.dir_path is not None and request.new_dir_path is not None:
        current_path = validate_path(Path('resource') / request.dir_path, for_md_file=False)
        new_path = validate_path(Path('resource') / request.new_dir_path, exist_check=False, for_md_file=False)
        if new_path.exists():
            raise HTTPException(status_code=400, detail="이미 동일한 디렉토리명이 존재합니다.")
        
        # 카테고리 추출
        old_normalized = normalize_path(current_path, Path('resource/docs'))
        new_normalized = normalize_path(new_path, Path('resource/docs'))
        
        old_category = old_normalized[5:] if old_normalized.startswith('docs/') else old_normalized
        new_category = new_normalized[5:] if new_normalized.startswith('docs/') else new_normalized
        
        # 디렉토리 이름 변경
        current_path.rename(new_path)
        
        # 벡터 DB 동기화 (하위 폴더 모두 변경)
        sync_category_rename(old_category, new_category)
        
        return CommonResponse(
            status="success",
            how_to_use="response.data → 변경된 디렉토리 경로",
            data=new_normalized
        )
    
    else:
        raise HTTPException(status_code=400, detail="잘못된 요청입니다.")

@router.delete("/remove_directory")
async def remove_directory(request: DirectoryRequest) -> CommonResponse:
    """
    디렉토리 삭제 - 지정한 디렉토리를 삭제합니다.
    
    주어진 디렉토리 경로의 디렉토리를 영구적으로 삭제합니다.
    디렉토리 경로는 docs 디렉터리 내부로 제한되며, 디렉터리 탈출 시도는 차단됩니다.
    """
    print(f"request: {request}")
    directory_path = validate_path(Path('resource') / request.dir_path, for_md_file=False)
    normalized_path = normalize_path(directory_path, Path('resource/docs'))
    
    # 카테고리 추출 (중첩 폴더 지원)
    # 예: "category" 또는 "category/subcategory"
    # "docs"가 포함된 경우 제거
    if normalized_path.startswith('docs/'):
        category = normalized_path[5:]  # "docs/" 제거
    else:
        category = normalized_path
    
    # 디렉토리 삭제
    shutil.rmtree(directory_path)
    
    # 벡터 DB 동기화 (하위 폴더 모두 삭제)
    sync_category_delete(category)
    
    return CommonResponse(
        status="success",
        how_to_use="response.data → 삭제된 디렉토리 경로",
        data=normalized_path
    )

AVAILABLE_TOOLS = [list_files, read_file, search_similar_documents, service_information, web_ui_usage_guide]

@router.post("/chat")
async def chat(request: ChatRequest):
    """
    채팅 API - LLM을 사용하여 사용자 메시지에 응답합니다.
    
    LangChain 기반의 유연한 프롬프트 템플릿을 사용하며, 대화 이력과 추가 컨텍스트를 지원합니다.
    LLM 설정(모델, temperature 등)은 /api/dev/llm_setting 엔드포인트에서 변경 가능합니다.
    
    Request Body (ChatRequest):
        message (str, 필수):
            - 사용자의 질문 또는 메시지
        
        history (list[dict], 선택):
            - 이전 대화 이력, 각 항목은 다음 형식:
              {"role": "user", "content": "사용자 메시지"}
              {"role": "assistant", "content": "AI 응답"}
            - 대화의 맥락을 유지하려면 이전 메시지들을 포함
        
        system_message (str, 선택):
            - AI의 역할, 성격, 응답 스타일을 정의
            - 예: "당신은 파이썬 전문가입니다. 코드와 함께 설명해주세요."
            - 없으면 기본 시스템 메시지 사용
        
        context (str, 선택):
            - 클라이언트에서 추가로 제공하는 컨텍스트 정보
            - 예: 현재 화면 정보, 사용자 상태, 관련 데이터 등
            - AI가 상황을 이해하고 더 적절한 응답을 하는데 사용
        
        stream (bool, 선택):
            - True: 실시간 스트리밍 응답 (응답이 생성되는 대로 전달)
            - False: 전체 응답을 한 번에 반환 (기본값)
    
    Returns:
        stream=False:
            CommonResponse - JSON 응답
                status (str): "success"
                data (str): LLM의 전체 응답 텍스트
        
        stream=True:
            StreamingResponse - text/plain 스트림
                응답이 생성되는 대로 청크 단위로 전달
    
    Examples:
        # 기본 사용
        import requests
        from shared.model.api_models import ChatRequest
        
        req = ChatRequest(message="파이썬이란 무엇인가요?")
        resp = requests.post(f"{API_URL}/api/chat", json=req.model_dump())
        print(resp.json()["data"])
        
        # 시스템 메시지로 역할 지정
        req = ChatRequest(
            message="리스트 컴프리헨션을 설명해주세요",
            system_message="당신은 파이썬 전문 강사입니다. 초보자도 이해할 수 있게 예제와 함께 설명해주세요."
        )
        resp = requests.post(f"{API_URL}/api/chat", json=req.model_dump())
        
        # 대화 이력 유지
        req = ChatRequest(
            message="그럼 딕셔너리 컴프리헨션은?",
            history=[
                {"role": "user", "content": "리스트 컴프리헨션을 설명해주세요"},
                {"role": "assistant", "content": "[x for x in range(10)]과 같은 형태로..."}
            ]
        )
        resp = requests.post(f"{API_URL}/api/chat", json=req.model_dump())
        
        # 컨텍스트와 함께 질문
        req = ChatRequest(
            message="이 상황에서 어떻게 해야 할까요?",
            context="현재 화면: 문서 편집 중\n선택된 텍스트: '재택근무 정책'\n파일명: company_policy.md",
            system_message="당신은 문서 편집 도우미입니다. 사용자의 작업을 돕는 조언을 제공하세요."
        )
        resp = requests.post(f"{API_URL}/api/chat", json=req.model_dump())
        
        # 스트리밍 응답
        req = ChatRequest(
            message="긴 이야기를 들려주세요",
            stream=True
        )
        resp = requests.post(
            f"{API_URL}/api/chat",
            json=req.model_dump(),
            stream=True
        )
        
        # 스트리밍 데이터 실시간 출력
        for chunk in resp.iter_content(chunk_size=None, decode_unicode=True):
            print(chunk, end='', flush=True)
        
        # 딕셔너리로 간단하게 호출
        resp = requests.post(f"{API_URL}/api/chat", json={
            "message": "안녕하세요!"
        })
    """
    # print(f"[Chat] stream: {request.stream} | message: {request.message[:50]}... ")
    
    try:
        # 1. LLM 가져오기
        llm = get_llm()
        
        # 2. Tools가 있으면 바인딩
        if AVAILABLE_TOOLS:
            llm_with_tools = llm.bind_tools(AVAILABLE_TOOLS)
        else:
            llm_with_tools = llm
        
        # 3. 메시지 구성 (LangChain Message 객체로 변환)
        messages = []
        
        # 시스템 메시지
        if request.system_message:
            messages.append(("system", request.system_message))
        else:
            messages.append(("system", DEFAULT_SYSTEM))
            
        # 히스토리
        if request.history:
            for msg in request.history:
                if msg.get("role") == "user":
                    messages.append(("human", msg.get("content")))
                elif msg.get("role") == "assistant":
                    messages.append(("ai", msg.get("content")))
        
        # 컨텍스트 추가 (마지막 사용자 메시지 앞에)
        final_message = request.message
        if request.context:
            final_message = f"Client Context(필요시 참고, 시스템에서 자동 제공됨):\n{request.context}\n\nUser Message:\n{request.message}"
            
        messages.append(("human", final_message))

        print(f"message: {request.message}")
        
        # 4. LLM 호출 및 Tool Execution Loop
        if request.stream:
            def streamer():
                for chunk in llm_with_tools.stream(messages):
                    if hasattr(chunk, 'content') and chunk.content:
                        yield chunk.content
                    elif isinstance(chunk, str):
                        yield chunk
            
            return StreamingResponse(streamer(), media_type="text/plain")
        
        else:
            # 일반 응답 (Tool Execution Loop 구현)
            response = llm_with_tools.invoke(messages)
            
            # Tool calls 처리
            while hasattr(response, 'tool_calls') and response.tool_calls:
                print(f"Tool calls detected: {len(response.tool_calls)}")
                
                # AI 메시지(Tool call 포함)를 히스토리에 추가
                messages.append(response)
                
                for tool_call in response.tool_calls:
                    tool_name = tool_call['name']
                    tool_args = tool_call['args']
                    print(f"Executing tool: {tool_name} with args: {tool_args}")
                    
                    # Tool 실행
                    tool_result = None
                    for tool in AVAILABLE_TOOLS:
                        if tool.name == tool_name:
                            try:
                                tool_result = tool.invoke(tool_args)
                            except Exception as e:
                                tool_result = f"Error executing tool: {e}"
                            break
                    
                    if tool_result is None:
                        tool_result = f"Tool {tool_name} not found."
                        
                    print(f"Tool result: {str(tool_result)[:100]}...")
                    
                    # Tool 결과를 히스토리에 추가
                    messages.append(ToolMessage(
                        tool_call_id=tool_call['id'],
                        content=str(tool_result),
                        name=tool_name
                    ))
                
                # LLM 재호출 (Tool 결과 포함)
                response = llm_with_tools.invoke(messages)
            
            # 최종 응답 텍스트 추출
            if hasattr(response, 'content'):
                content = response.content
                # content가 리스트인 경우 (structured output)
                if isinstance(content, list):
                    # 각 항목에서 'text' 필드만 추출
                    text_parts = []
                    for item in content:
                        if isinstance(item, dict) and 'text' in item:
                            text_parts.append(item['text'])
                        elif isinstance(item, str):
                            text_parts.append(item)
                    answer = ''.join(text_parts)
                else:
                    # content가 문자열인 경우
                    answer = content
            else:
                answer = str(response)

            print(f"answer: {answer[:100]}...")
            return CommonResponse(
                status="success",
                how_to_use="response.data → LLM 응답 텍스트",
                data=answer
            )
    
    except Exception as e:
        print(f"[Chat Error] {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"LLM 응답 생성 실패: {str(e)}"
        )

@router.get("/criteria")
async def get_criteria() -> CommonResponse:
    """
    대화 수집 기준 조회 - 현재 설정된 대화 수집 기준을 조회합니다.
    
    Document Generator가 대화를 처리할 때 참고하는 기준(맥락)을 반환합니다.
    이 기준은 대화가 어떤 상황/목적으로 수집되었는지를 나타냅니다.
    
    Returns:
        CommonResponse:
            - data (str): 현재 설정된 criteria 값
    
    Examples:
        # Criteria 조회
        resp = requests.get(f"{API_BASE_URL}/api/criteria")
        current_criteria = resp.json()["data"]
        print(f"현재 기준: {current_criteria}")
    """
    criteria = redis_manager.criteria
    return CommonResponse(
        status="success",
        how_to_use="response.data → criteria",
        data=criteria
    )

@router.put("/criteria")
async def set_criteria(request: CommonRequest) -> CommonResponse:
    """
    대화 수집 기준 설정 - 대화 수집 기준을 변경합니다.
    
    Document Generator가 대화를 처리할 때 참고할 기준(맥락)을 설정합니다.
    예: "심도 깊은 학술적 대화", "일상 대화", "업무 미팅" 등
    
    Request Body:
        - data (str, 필수): 설정할 criteria 값
    
    Returns:
        CommonResponse:
            - data (str): 설정된 새로운 criteria 값
            - how_to_use: 변경 전후 값 표시
    
    Examples:
        # Criteria 변경
        from shared.model.api_models import CommonRequest
        
        request = CommonRequest(data="AI 연구 세미나")
        resp = requests.put(
            f"{API_BASE_URL}/api/criteria",
            json=request.model_dump()
        )
        print(resp.json()["how_to_use"])  # 변경 전후 확인
        print(f"새 기준: {resp.json()['data']}")
    """
    before = redis_manager.criteria
    after = redis_manager.criteria = request.data
    return CommonResponse(
        status="success",
        how_to_use=f"criteria가 설정되었습니다. (이전: {before}, 현재: {after})",
        data=after
    )