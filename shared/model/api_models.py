from pydantic import BaseModel
from typing import Any
from datetime import datetime
from pydantic import Field

# ------------------------------------------------------------
# Request/Response 모델정의
# ------------------------------------------------------------
class CommonRequest(BaseModel):
    data: Any
    timestamp: str = Field(default_factory=lambda: datetime.now().isoformat())
    ancillary: dict[str, Any] = {}

class FileRequest(BaseModel):
    file_path: str
    modified_at: float
    timestamp: str = Field(default_factory=lambda: datetime.now().isoformat())
    ancillary: dict[str, Any] = {}

class DirectoryRequest(BaseModel):
    dir_path: str | None = None
    new_dir_path: str | None = None
    timestamp: str = Field(default_factory=lambda: datetime.now().isoformat())
    ancillary: dict[str, Any] = {}

class MoveFileRequest(BaseModel):
    file_path: str
    dst_file_path: str
    timestamp: str = Field(default_factory=lambda: datetime.now().isoformat())
    ancillary: dict[str, Any] = {}

class ChatRequest(BaseModel):
    """
    Chat API 요청 모델
    
    필수:
        message: 사용자 메시지
    
    대화 관리:
        history: 대화 이력 [{"role": "user", "content": "..."}, {"role": "assistant", "content": "..."}]
        system_message: 시스템 프롬프트 (역할/성격/지시사항)
    
    컨텍스트:
        context: 클라이언트에서 제공하는 추가 정보 (현재 화면, 사용자 상태, 관련 데이터 등)
    
    응답 형식:
        stream: 스트리밍 여부
    
    참고:
        LLM 모델 설정(temperature, model 등)은 /api/dev/llm_setting 엔드포인트를 통해 설정합니다.
    """
    # 필수
    message: str
    
    # 대화 관리
    history: list[dict[str, str]] = []
    system_message: str | None = None
    
    # 컨텍스트
    context: str | None = None
    
    # 응답 형식
    stream: bool = False
    
    # 메타데이터
    timestamp: str = Field(default_factory=lambda: datetime.now().isoformat())
    ancillary: dict[str, Any] = {}

class CommonResponse(BaseModel):
    status: str
    how_to_use: str
    timestamp: str = Field(default_factory=lambda: datetime.now().isoformat())
    data: Any
    ancillary: dict[str, Any] = {}