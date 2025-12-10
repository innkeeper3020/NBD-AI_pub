# 벡터 DB 동기화 가이드

API와 document_generator가 공유하는 벡터 DB를 자동으로 동기화하는 시스템입니다.

## 📁 디렉토리 구조

```
resource/  # API와 document_generator가 공유 (Docker 볼륨)
├── docs/           # 마크다운 문서
│   ├── uncategorized/  # 미분류 문서
│   ├── 배송문의/       # 카테고리별 폴더
│   └── 제품문의/
├── chroma_db/      # 벡터 데이터베이스
└── logs/           # 로그 파일
```

---

## 🔄 동기화 시나리오

### 1. **문서 생성/수정** (`document_generator`)

```python
# document_generator/agents/write.py

from tools import update_vector_db

# 문서 저장 후 벡터 DB 갱신
update_vector_db(
    doc_name="배송_지연.md",
    category="배송문의",
    content=docs_contents,
    subject="배송 지연 문의"
)
```

**내부 동작:**
1. 기존 벡터 삭제 (`doc_path` 기준)
2. 문서를 500자 청크로 분할
3. 각 청크를 임베딩하여 ChromaDB에 저장
4. 메타데이터 포함:
   - `doc_path`: "docs/배송문의/배송_지연.md"
   - `doc_name`: "배송_지연.md"
   - `category`: "배송문의"
   - `subject`: "배송 지연 문의"
   - `updated_at`: ISO 8601 timestamp

---

### 2. **파일 이동** (`API`)

```python
# api/routers/api.py

from utils.vector_helper import sync_file_move

# PUT /api/move_file
# docs/old.md → docs/new_folder/new.md

file_path.replace(dst_file_path)  # 파일 시스템 이동
sync_file_move(old_normalized, normalized_path)  # 벡터 DB 동기화
```

**내부 동작:**
1. 기존 경로의 모든 청크 조회
2. 청크 삭제
3. 새 경로로 메타데이터 업데이트하여 재추가
   - `doc_path`, `doc_name`, `category` 자동 갱신

---

### 3. **파일 삭제** (`API`)

```python
# api/routers/api.py

from utils.vector_helper import sync_file_delete

# DELETE /api/delete_file
# docs/temp.md 삭제

file_path.unlink()  # 파일 시스템 삭제
sync_file_delete(normalized_path)  # 벡터 DB 동기화
```

**내부 동작:**
1. 해당 문서의 모든 청크 조회 (`doc_path` 기준)
2. 모든 청크 삭제

---

### 4. **폴더 삭제** (`API`)

```python
# api/routers/api.py

from utils.vector_helper import sync_category_delete

# DELETE /api/remove_directory
# docs/temp_folder/ 삭제

shutil.rmtree(directory_path)  # 폴더 삭제
sync_category_delete(category)  # 벡터 DB 동기화
```

**내부 동작:**
1. 해당 카테고리의 모든 청크 조회 (`category` 기준)
2. 모든 청크 삭제

---

## 🛠️ 사용 방법

### document_generator에서

```python
from tools import update_vector_db

# 문서 갱신
update_vector_db(
    doc_name="example.md",
    category="my_category",
    content="문서 내용...",
    subject="주제"
)
```

### API에서

```python
from utils.vector_helper import (
    sync_file_delete,
    sync_file_move,
    sync_category_delete,
    sync_file_content
)

# 파일 삭제
sync_file_delete("docs/example.md")

# 파일 이동
sync_file_move("docs/old.md", "docs/new.md")

# 폴더 삭제
sync_category_delete("my_category")

# 파일 내용 갱신 (향후 파일 편집 API 추가 시)
sync_file_content("docs/example.md", content, "주제")
```

---

## 🔧 내부 구조

### `shared/utils/vector_sync.py`

핵심 동기화 클래스:

```python
class VectorDBSync:
    def update_document(doc_path, content, subject, category)
    def delete_document(doc_path)
    def move_document(old_path, new_path)
    def update_category(doc_path, new_category)
    def delete_category(category)
    def get_document_info(doc_path) → dict
```

### `document_generator/tools.py`

```python
vector_sync = get_vector_sync(
    chroma_dir=CHROMA_DIR,
    embedding_model=embedding
)

def update_vector_db(doc_name, category, content, subject):
    doc_path = f"docs/{category}/{doc_name}"
    vector_sync.update_document(...)
```

### `api/utils/vector_helper.py`

```python
def init_vector_sync():  # API 시작 시 초기화
def get_vector_sync() → VectorDBSync
def sync_file_delete(file_path)
def sync_file_move(old_path, new_path)
def sync_category_delete(category)
def sync_file_content(file_path, content, subject)
```

---

## 📊 메타데이터 구조

ChromaDB에 저장되는 각 청크의 메타데이터:

```python
{
    "doc_path": "docs/배송문의/배송_지연.md",  # 전체 경로
    "doc_name": "배송_지연.md",                # 파일명
    "category": "배송문의",                    # 카테고리/폴더
    "subject": "배송 지연 문의",               # 주제
    "updated_at": "2025-01-24T10:30:00"       # 수정 시간
}
```

**검색 시 활용:**
- `doc_path` 기준: 특정 문서의 모든 청크 조회
- `category` 기준: 특정 카테고리의 모든 청크 조회
- `subject` 기준: 주제별 필터링

---

## 🚨 에러 처리

### 동기화 실패 시

```python
try:
    sync_file_delete("docs/example.md")
except Exception as e:
    logger.error(f"벡터 DB 동기화 실패: {e}")
    # 파일 시스템 작업은 성공했으므로 계속 진행
    # 벡터 DB 불일치는 나중에 재동기화 가능
```

**원칙:**
- 파일 시스템 작업이 우선
- 벡터 DB 동기화 실패해도 파일 작업은 성공으로 간주
- 로그에 에러 기록
- 주기적인 전체 재동기화로 불일치 해소 가능

---

## 🔄 향후 개선사항

1. **재동기화 스크립트**
   ```bash
   python scripts/resync_vectors.py
   # resource/docs/ 스캔 → 벡터 DB와 비교 → 불일치 해소
   ```

2. **증분 동기화**
   - 파일 수정 시간 비교
   - 변경된 문서만 재임베딩

3. **동기화 상태 모니터링**
   - 동기화 통계 API
   - 불일치 문서 목록 조회

4. **카테고리 자동 분류**
   - LLM 기반 카테고리 결정
   - `subject_router`에서 카테고리 자동 할당

---

## 💡 베스트 프랙티스

### 1. 파일 작업 후 즉시 동기화

```python
# ✅ 좋은 예
file_path.unlink()
sync_file_delete(file_path)

# ❌ 나쁜 예
files = [...]
for f in files:
    f.unlink()
# 동기화는 나중에... (불일치 발생 가능)
```

### 2. 에러 처리

```python
# ✅ 좋은 예
try:
    sync_file_delete(file_path)
except Exception as e:
    logger.error(f"동기화 실패: {e}")
    # 계속 진행

# ❌ 나쁜 예  
sync_file_delete(file_path)  # 예외 발생 시 전체 중단
```

### 3. 경로 정규화

```python
# ✅ 좋은 예
normalized_path = normalize_path(file_path, Path('resource/docs'))
sync_file_delete(normalized_path)  # "docs/example.md" 형식

# ❌ 나쁜 예
sync_file_delete(str(file_path))  # 절대 경로나 비정규화 경로
```

---

## 📝 체크리스트

새로운 파일 작업 API 추가 시:

- [ ] 파일 시스템 작업 구현
- [ ] `vector_helper`에서 적절한 함수 호출
- [ ] 에러 처리 추가
- [ ] 로그 기록
- [ ] 경로 정규화 확인
- [ ] 테스트 작성

---

**이제 API와 document_generator가 벡터 DB를 자동으로 동기화합니다!** 🎉

