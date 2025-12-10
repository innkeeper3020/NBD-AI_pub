# project_root> docker build -t nbd-dialog_extractor:latest -f dialog_extractor/Dockerfile .
FROM python:3.11.14-slim

ENV PYTHONUNBUFFERED=1

# 타임존 설정 (호스트 시간 동기화)
RUN apt-get update && apt-get install -y --no-install-recommends tzdata && rm -rf /var/lib/apt/lists/*
ENV TZ=Asia/Seoul
RUN ln -snf /usr/share/zoneinfo/$TZ /etc/localtime && echo $TZ > /etc/timezone

WORKDIR /app
COPY dialog_extractor/requirements.txt ./
RUN pip install -r requirements.txt

# 애플리케이션 코드 복사
COPY dialog_extractor/dialog_extractor.py .
COPY dialog_extractor/return_zero.py .
COPY dialog_extractor/wav_getter.py .
COPY dialog_extractor/worker_jobs.py .
COPY shared/db_manager/redis_manager.py .

CMD ["python", "wav_getter.py"]
