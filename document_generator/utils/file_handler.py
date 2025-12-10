"""
파일 처리 유틸리티
"""

import re
from pathlib import Path
from typing import List
from config import DOCS_DIR
from .logger import logger


def sanitize_filename(name: str) -> str:
    """파일명으로 사용 가능한 형태로 변환"""
    # 특수문자 제거
    name = re.sub(r'[\\/*?:"<>|]', '', name)
    # 공백을 언더스코어로
    name = name.replace(' ', '_')
    # 최대 길이 제한
    if len(name) > 100:
        name = name[:100]
    return name + '.md' if not name.endswith('.md') else name


def save_docs(filename: str, content: str):
    """
    마크다운 문서 저장
    
    Args:
        filename: 파일명 또는 경로 (예: "example.md" 또는 "category/example.md")
        content: 문서 내용
    """
    filepath = DOCS_DIR / filename
    # 상위 디렉토리가 없으면 생성
    filepath.parent.mkdir(parents=True, exist_ok=True)
    filepath.write_text(content, encoding='utf-8')
    logger.info(f"문서 저장: {filepath}")


def load_docs(filename: str) -> str:
    """
    마크다운 문서 로드
    
    Args:
        filename: 파일명 또는 경로 (예: "example.md" 또는 "category/example.md")
    """
    filepath = DOCS_DIR / filename
    if not filepath.exists():
        logger.warning(f"문서 없음: {filepath}")
        return ""
    return filepath.read_text(encoding='utf-8')


def list_existing_docs() -> List[str]:
    """기존 문서 목록 반환 (최상위만)"""
    if not DOCS_DIR.exists():
        return []
    return [f.name for f in DOCS_DIR.glob('*.md')]


def list_existing_categories() -> List[str]:
    """
    docs 폴더 내 기존 카테고리(폴더) 목록 반환
    
    Returns:
        카테고리 이름 리스트 (예: ["업무", "회의", "커스텀폴더"])
    """
    if not DOCS_DIR.exists():
        return []
    
    categories = []
    for item in DOCS_DIR.iterdir():
        if item.is_dir():
            categories.append(item.name)
    
    return sorted(categories)


def remove_insight_section(content: str) -> str:
    """문서에서 AI Insight 섹션 제거 (재생성 위해)"""
    # "## 🤖 AI Insight" 이후 내용 제거
    pattern = r'\n---\s*\n## 🤖 AI Insight.*$'
    cleaned = re.sub(pattern, '', content, flags=re.DOTALL)
    return cleaned.strip()


def get_docs_summary(filename: str, max_length: int = 200) -> str:
    """문서 요약 (처음 N자)"""
    content = load_docs(filename)
    if not content:
        return ""
    # 제목 제외하고 본문만
    lines = content.split('\n')
    body = '\n'.join(lines[2:]) if len(lines) > 2 else content
    return body[:max_length] + "..." if len(body) > max_length else body

