"""
API 명세서: /api/docs_tree

---------------
엔드포인트
---------------
GET /api/docs_tree

---------------
설명
---------------
문서 디렉터리 트리 구조(폴더/파일 계층)를 조회합니다.
문서 폴더 내 최신 수정 기준(내림차순)으로 정렬됩니다.

---------------
Response (성공)
---------------
{
  "status": "success",
  "how_to_use": "deserialize_docs_tree(response.data) → DocDirectory | Attributes: [name, path, kind, modified_at, children[...]]",
  "data": { ...docs_tree_json... }
}

---------------
Docs Tree 구조
---------------
각 노드(=폴더 또는 파일)는 아래 속성을 가집니다.

공통 속성 (DocBase)
- name: str           # 파일/폴더 이름
- path: str           # 경로 (루트 상대경로, "/" 구분)
- kind: "file" | "directory"
- modified_at: str    # ISO-8601 포맷 마지막 수정시각

🟦 폴더(DocDirectory: kind="directory")
- children: list[DocDirectory | DocFile]

🟨 파일(DocFile: kind="file")
- kind: "file"

---------------
역직렬화 (파이썬 예시)
---------------
from shared.model.docs_tree import deserialize_docs_tree, DocDirectory
docs_tree = deserialize_docs_tree(response["data"])

---------------
트리 구조 순회 (예시)
---------------
def print_tree(node, indent=0):
    print("  " * indent, f"- {node.name} ({node.kind})")
    if hasattr(node, "children"):
        for child in node.children:
            print_tree(child, indent + 1)
print_tree(docs_tree)

---------------
주의
---------------
- 빈 폴더도 children=[]
- 파일의 children 속성 없음

"""


from datetime import datetime
from typing import Annotated, Literal, Any
from pathlib import Path
from pydantic import BaseModel, Field


def format_timestamp(timestamp: float) -> str:
    return datetime.fromtimestamp(timestamp).isoformat(timespec="seconds")


class DocBase(BaseModel):
    name: str
    path: str
    kind: Literal["file", "directory"]
    modified_at: str

    def __repr__(self) -> str:
        return self.model_dump_json(indent=2, ensure_ascii=False)


class DocFile(DocBase):
    kind: Literal["file"] = "file"


class DocDirectory(DocBase):
    kind: Literal["directory"] = "directory"
    children: list["DocTreeNode"] = Field(default_factory=list)

def normalize_path(target: Path, root_path: Path) -> str:
    base_prefix = str(root_path.parent).replace("\\", "/").rstrip("/")

    normalized = str(target).replace("\\", "/")
    if base_prefix and normalized.startswith(f"{base_prefix}/"):
        return normalized[len(base_prefix) + 1 :]
    return normalized

def build_docs_tree(root_path: Path) -> DocDirectory:
    def _walk(current: Path) -> DocDirectory:
        stat = current.stat()
        directory = DocDirectory(name=current.name, path=normalize_path(current, root_path), modified_at=format_timestamp(stat.st_mtime), children=[])

        entries = []
        for entry in current.iterdir():
            entry_stat = entry.stat()
            entries.append((entry, entry_stat))

        entries.sort(key=lambda item: item[1].st_mtime, reverse=True)

        for entry, entry_stat in entries:
            if entry.is_dir():
                directory.children.append(_walk(entry))
            else:
                directory.children.append(
                    DocFile(
                        name=entry.name,
                        path=normalize_path(entry, root_path),
                        modified_at=format_timestamp(entry_stat.st_mtime),
                    )
                )
        return directory

    return _walk(root_path)


def deserialize_docs_tree(payload: Any) -> DocDirectory:
    """
    직렬화된 문서 트리 데이터를 Pydantic 모델로 역직렬화합니다.

    `payload`는 dict 혹은 JSON 문자열 형태를 모두 지원합니다.
    """
    if isinstance(payload, str):
        return DocDirectory.model_validate_json(payload)
    return DocDirectory.model_validate(payload)


# pydantic discriminator
DocTreeNode = Annotated[DocFile | DocDirectory, Field(discriminator="kind")]