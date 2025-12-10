# project_root> docker build -t nbd-web-service:latest -f web_service/Dockerfile .
FROM python:3.12.12-trixie

# 타임존 설정 (호스트 시간 동기화)
ENV TZ=Asia/Seoul
RUN ln -snf /usr/share/zoneinfo/$TZ /etc/localtime && echo $TZ > /etc/timezone

WORKDIR /app

COPY web_service/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 애플리케이션 코드 복사
COPY web_service/assets ./assets
COPY web_service/project ./project
COPY web_service/rxconfig.py .

# Reflex 앱 실행 (백엔드 모드)
CMD ["reflex", "run", "--backend-only"]

# 프론트엔드는 cloudflare page에 배포되어 있음
# reflex export --frontend-only => frontend.zip 생성

# frontend.zip 파일 내 index.html 파일 수정

# Built with Reflex 뱃지 지우기. 아래를 header에 추가
# <style>
#   a.css-1qwptgo {
#     display: none !important;
#   }
#   a.css-tww8i9 {
#     display: none !important;
#   }
# </style>

# frontend.zip을 cloudflare page에 업로드