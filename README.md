# NBD-AI

대화 기반 지식 관리 및 문서 생성 시스템

## 📋 목차

- [개요](#개요)
- [주요 기능](#주요-기능)
- [시스템 아키텍처](#시스템-아키텍처)
- [프로젝트 구조](#프로젝트-구조)
- [기술 스택](#기술-스택)
- [시작하기](#시작하기)
- [환경 설정](#환경-설정)
- [서비스별 상세 설명](#서비스별-상세-설명)
- [API 문서](#api-문서)
- [개발 가이드](#개발-가이드)

## 🎯 개요

NBD-AI는 음성 대화를 자동으로 수집, 분석, 분류하여 주제별 문서로 자동 정리하는 AI 기반 지식 관리 시스템입니다. 

**핵심 워크플로우:**
1. **음성 대화 수집** → STT 변환 및 화자 분리
2. **대화 가치 판단** → LLM 기반 자동 필터링
3. **문서 자동 생성** → 주제별 문서 생성/업데이트
4. **벡터 DB 구축** → RAG 기반 검색 및 채팅 지원
5. **웹 UI 제공** → 문서 관리 및 AI 채팅

## ✨ 주요 기능

### 1. 대화 수집 및 처리
- **STT (Speech-to-Text)**: Return Zero API를 통한 음성 인식 및 화자 분리
- **가치 판단**: Gemini LLM을 활용한 대화 내용 자동 평가
- **Redis 큐**: 비동기 작업 처리 및 대화 저장

### 2. 문서 자동 생성
- **주제 추출**: LLM 기반 대화 주제 자동 분류
- **문서 생성/편집**: 신규 문서 생성 또는 기존 문서 자동 업데이트
- **AI 인사이트**: 자동으로 인사이트 생성 및 추가
- **맥락 유지**: 이전 대화 맥락을 활용한 연속성 보장

### 3. 벡터 검색 및 RAG
- **ChromaDB**: 문서 벡터 임베딩 및 저장
- **유사 문서 검색**: 키워드 기반 벡터 검색으로 관련 문서 자동 탐색
- **RAG 채팅**: 문서 기반 AI 채팅 지원

### 4. 웹 인터페이스
- **문서 관리**: 파일/디렉터리 생성, 수정, 삭제, 이동
- **실시간 동기화**: 문서 트리 자동 갱신
- **AI 채팅**: 문서 기반 질의응답

## 🏗️ 시스템 아키텍처

```
┌─────────────────┐
│  Dialog Source  │ (음성 파일)
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│ Dialog Extractor│ (STT + 가치 판단)
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│   Redis Queue   │ (대화 저장)
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│Document Generator│ (LangGraph 파이프라인)
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│  ChromaDB + Docs│ (벡터 DB + 마크다운)
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│  Web Service    │ (UI + 채팅)
└─────────────────┘
         │
         ▼
┌─────────────────┐
│   API Service   │ (REST API)
└─────────────────┘
```

### 서비스 구성

- **api**: FastAPI 기반 REST API 서비스
- **document-generator**: LangGraph 기반 문서 생성 파이프라인
- **dialog-extractor**: 음성 파일 처리 및 대화 가치 판단
- **web-service**: Reflex 기반 웹 UI
- **redis**: 대화 큐 및 맥락 저장소
- **ollama**: 로컬 LLM 서버 (선택사항)

## 📁 프로젝트 구조

```
NBD-AI/
├── api/                      # API 서비스
│   ├── main.py              # FastAPI 애플리케이션
│   ├── routers/             # API 라우터
│   │   ├── api.py          # 일반 API 엔드포인트
│   │   └── dev.py          # 개발용 엔드포인트
│   ├── prompts/             # 프롬프트 템플릿
│   └── utils/               # 유틸리티
│
├── document_generator/       # 문서 생성 서비스
│   ├── main.py              # 메인 실행 파일
│   ├── pipeline.py          # LangGraph 파이프라인
│   ├── models.py            # State 모델
│   ├── agents/              # 에이전트들
│   │   ├── dialog_analyzer.py    # 대화 분석
│   │   ├── subject_router.py     # 주제 라우팅
│   │   ├── new_subject.py        # 신규 문서 생성
│   │   ├── append_subject.py     # 기존 문서 편집
│   │   ├── ai_insight.py         # 인사이트 생성
│   │   └── write.py              # 저장 및 벡터 갱신
│   └── utils/               # 유틸리티
│
├── dialog_extractor/         # 대화 추출 서비스
│   ├── dialog_extractor.py   # LangGraph 워크플로우
│   ├── worker_jobs.py       # Redis Queue 작업
│   └── wav_getter.py        # 음성 파일 수집
│
├── web_service/             # 웹 서비스
│   ├── project/             # Reflex 프로젝트
│   │   └── webui/          # UI 컴포넌트
│   │       ├── pages.py    # 페이지 정의
│   │       ├── components.py # 컴포넌트
│   │       └── state.py     # 상태 관리
│   └── rxconfig.py          # Reflex 설정
│
├── shared/                   # 공유 모듈
│   ├── model/               # 데이터 모델
│   │   ├── llm.py          # LLM 인터페이스
│   │   ├── api_models.py   # API 모델
│   │   └── docs_tree.py    # 문서 트리 모델
│   ├── db_manager/          # DB 관리
│   │   └── redis_manager.py # Redis 관리자
│   ├── utils/              # 유틸리티
│   │   └── vector_sync.py  # 벡터 DB 동기화
│   └── config.py           # 공유 설정
│
├── docker-compose.yml        # Docker Compose 설정
└── README.md                # 이 파일
```

## 🛠️ 기술 스택

### 백엔드
- **Python 3.12+**: 메인 프로그래밍 언어
- **FastAPI**: REST API 프레임워크
- **LangGraph**: 멀티 에이전트 워크플로우 관리
- **LangChain**: LLM 통합 프레임워크
- **ChromaDB**: 벡터 데이터베이스
- **Redis**: 큐 및 캐시 저장소

### LLM 지원
- **Ollama**: 로컬 LLM (기본값)
- **OpenAI**: GPT-4, GPT-3.5
- **Google Gemini**: Gemini 2.0 Flash, 2.5 Pro
- **Anthropic Claude**: Claude 3.5 Sonnet

### 프론트엔드
- **Reflex**: Python 기반 웹 프레임워크

### 인프라
- **Docker**: 컨테이너화
- **Docker Compose**: 멀티 컨테이너 오케스트레이션

## 🚀 시작하기

### 사전 요구사항

- Docker & Docker Compose
- Python 3.12+ (로컬 개발 시)
- NVIDIA GPU (Ollama 사용 시, 선택사항)
- Redis (또는 Docker로 실행)

### 빠른 시작

1. **저장소 클론**
```bash
git clone <repository-url>
cd NBD-AI
```

2. **환경 변수 설정**
```bash
cp .env.example .env
# .env 파일 편집 (필요한 API 키 등 설정)
```

3. **Docker Compose로 실행**
```bash
docker-compose up -d
```

4. **서비스 접속**
- Web UI: `http://localhost:3000` (또는 설정된 포트)
- API Docs: `http://localhost:8000/api/docs`
- API: `http://localhost:8000/api`

### 로컬 개발 환경

각 서비스는 독립적으로 실행 가능합니다:

```bash
# API 서비스
cd api
uv sync
uv run main.py

# Document Generator
cd document_generator
uv sync
uv run main.py

# Web Service
cd web_service
pip install -r requirements.txt
reflex run
```

## ⚙️ 환경 설정

### 필수 환경 변수

`.env` 파일에 다음 변수들을 설정하세요:

```bash
# LLM 설정
LLM_PROVIDER=ollama                    # ollama, openai, gemini, anthropic
LLM_MODEL=qwen3:14b                    # 모델명
LLM_BASE_URL=http://ollama:11434       # Ollama 서버 URL
LLM_TEMPERATURE=0.6

# 임베딩 설정
EMBEDDING_PROVIDER=ollama
EMBEDDING_MODEL=bona/bge-m3-korean:latest
EMBEDDING_BASE_URL=http://ollama:11434

# Redis 설정
REDIS_HOST=redis
REDIS_PORT=6379

# 벡터 DB 설정
CHUNK_SIZE=200
CHUNK_OVERLAP=20
SIMILARITY_THRESHOLD=0.5

# API 키 (필요 시)
OPENAI_API_KEY=your_openai_key
GEMINI_API_KEY=your_gemini_key
ANTHROPIC_API_KEY=your_anthropic_key

# LangSmith (선택사항)
LANGCHAIN_TRACING_V2=true
LANGCHAIN_API_KEY=your_langsmith_key
LANGCHAIN_PROJECT=document-generator

# 기타
LOG_LEVEL=INFO
POLLING_INTERVAL_SECONDS=5
```

### Ollama 모델 준비

Ollama를 사용하는 경우 필요한 모델을 다운로드하세요:

```bash
# LLM 모델
ollama pull qwen3:14b

# 임베딩 모델
ollama pull bona/bge-m3-korean:latest
```

## 📚 서비스별 상세 설명

### 1. API Service (`api/`)

FastAPI 기반 REST API 서비스로 문서 관리 및 채팅 기능을 제공합니다.

**주요 엔드포인트:**
- `GET /api/docs_tree`: 문서 트리 구조 조회
- `GET /api/file_content/{file_path}`: 파일 내용 조회
- `POST /api/is_file_updated`: 파일 업데이트 확인
- `PUT /api/move_file`: 파일 이동
- `DELETE /api/delete_file`: 파일 삭제
- `PUT /api/modify_directory`: 디렉터리 생성/이름 변경
- `DELETE /api/remove_directory`: 디렉터리 삭제
- `POST /api/chat`: AI 채팅 (RAG 지원)
- `GET /api/criteria`: 대화 수집 기준 조회
- `PUT /api/criteria`: 대화 수집 기준 설정

**특징:**
- 벡터 DB 자동 동기화 (파일 이동/삭제 시)
- Tool 기반 RAG 채팅
- 스트리밍 응답 지원

### 2. Document Generator (`document_generator/`)

LangGraph 기반 멀티 에이전트 시스템으로 대화를 주제별 문서로 자동 변환합니다.

**파이프라인 흐름:**
```
dialog_analyzer (키워드 추출 + 벡터 검색)
    ↓
context_switcher (맥락 전환 판단)
    ↓
subject_router (주제 추출 및 라우팅)
    ↓
┌───────────────┬───────────────┐
│  new_subject  │  append_...   │
│  (새 문서)    │  (기존 문서)  │
└───────────────┴───────────────┘
    ↓
ai_insight (인사이트 생성)
    ↓
final_reviewer (최종 검토)
    ↓
write (저장 및 벡터 갱신)
```

**주요 기능:**
- 키워드 기반 벡터 검색으로 관련 문서 자동 탐색
- 이전 대화 맥락 유지 (연속 대화 처리)
- 자동 카테고리 분류
- AI 인사이트 자동 생성

**실행 방식:**
- Redis 큐에서 대화를 폴링 (기본 5초 간격)
- 작업 완료 후 다음 작업 처리 (작업 건너뛰기 없음)

### 3. Dialog Extractor (`dialog_extractor/`)

음성 파일을 처리하고 대화의 가치를 판단하는 서비스입니다.

**워크플로우:**
```
transcribe_audio_node (STT + 화자 분리)
    ↓
judge_conversation_node (LLM 기반 가치 판단)
    ↓
┌───────────────┬───────────────┐
│  process_and_│  end_process  │
│  save (저장)  │  (종료)      │
└───────────────┴───────────────┘
```

**주요 기능:**
- Return Zero API를 통한 STT 및 화자 분리
- Gemini LLM 기반 대화 가치 판단
- Redis Queue를 통한 비동기 저장
- 가치 없는 대화 자동 삭제

### 4. Web Service (`web_service/`)

Reflex 기반 웹 인터페이스로 문서 관리 및 AI 채팅을 제공합니다.

**주요 기능:**
- 문서 트리 뷰 (실시간 동기화)
- 마크다운 뷰어
- 파일/디렉터리 관리 (생성, 수정, 삭제, 이동)
- AI 채팅 (문서 기반 RAG)
- 대화 수집 기준 설정

## 📖 API 문서

### 문서 관리 API

#### 문서 트리 조회
```bash
GET /api/docs_tree
```

#### 파일 내용 조회
```bash
GET /api/file_content/{file_path}
# 예: GET /api/file_content/docs/example.md
```

#### 파일 이동
```bash
PUT /api/move_file
Body: {
  "file_path": "docs/old.md",
  "dst_file_path": "docs/new.md"
}
```

#### 파일 삭제
```bash
DELETE /api/delete_file
Body: {
  "file_path": "docs/example.md"
}
```

### 채팅 API

#### AI 채팅
```bash
POST /api/chat
Body: {
  "message": "질문 내용",
  "history": [...],  # 선택사항
  "system_message": "...",  # 선택사항
  "context": "...",  # 선택사항
  "stream": false  # 선택사항
}
```

### 대화 수집 기준 API

#### 기준 조회
```bash
GET /api/criteria
```

#### 기준 설정
```bash
PUT /api/criteria
Body: {
  "data": "심도 깊은 학술적 대화"
}
```

자세한 API 문서는 `http://localhost:8000/api/docs`에서 확인할 수 있습니다.

## 🔧 개발 가이드

### 프로젝트 구조 이해

1. **공유 모듈 (`shared/`)**: 모든 서비스가 공유하는 모듈
   - `model/`: 데이터 모델 및 LLM 인터페이스
   - `db_manager/`: Redis 관리
   - `utils/`: 유틸리티 함수

2. **서비스 독립성**: 각 서비스는 독립적으로 실행 가능
   - Docker Compose로 통합 실행
   - 로컬에서 개별 실행 가능

3. **데이터 흐름**:
   - Dialog Extractor → Redis Queue → Document Generator → ChromaDB + Docs
   - API/Web Service → ChromaDB + Docs (읽기/쓰기)

### 벡터 DB 동기화

파일 이동/삭제 시 벡터 DB가 자동으로 동기화됩니다:
- `sync_file_move()`: 파일 이동 시
- `sync_file_delete()`: 파일 삭제 시
- `sync_category_rename()`: 디렉터리 이름 변경 시
- `sync_category_delete()`: 디렉터리 삭제 시

### LLM 변경

환경 변수로 LLM 제공자를 변경할 수 있습니다:

```bash
# Ollama (기본값)
LLM_PROVIDER=ollama
LLM_MODEL=qwen3:14b

# OpenAI
LLM_PROVIDER=openai
LLM_MODEL=gpt-4
OPENAI_API_KEY=your_key

# Gemini
LLM_PROVIDER=gemini
LLM_MODEL=gemini-2.5-pro
GEMINI_API_KEY=your_key
```

### LangSmith 추적

LangGraph 파이프라인을 LangSmith에서 추적하려면:

```bash
LANGCHAIN_TRACING_V2=true
LANGCHAIN_API_KEY=your_langsmith_key
LANGCHAIN_PROJECT=document-generator
```

LangSmith 대시보드: https://smith.langchain.com