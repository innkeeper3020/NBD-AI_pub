# project_root> docker build -t nbd-api:latest -f api/Dockerfile .
FROM ghcr.io/astral-sh/uv:python3.12-trixie

COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

# 타임존 설정 (호스트 시간 동기화)
ENV TZ=Asia/Seoul
RUN ln -snf /usr/share/zoneinfo/$TZ /etc/localtime && echo $TZ > /etc/timezone

WORKDIR /app

COPY api/pyproject.toml ./
COPY api/uv.lock ./
RUN uv sync --no-install-project
RUN rm -f pyproject.toml uv.lock


# 애플리케이션 코드 복사
COPY api/main.py .
COPY api/routers/ ./routers/
COPY api/prompts/ ./prompts/
COPY api/utils/ ./utils/
COPY shared/ ./shared

# uv로 앱 실행
CMD ["uv", "run", "main.py"]

