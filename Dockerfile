# 역할: React 빌드와 FastAPI를 한 이미지에 묶는다. 수업 외 추가. 입력은 소스, 출력은 8000번 HTTP 서비스다.
FROM node:24-bookworm-slim AS web
WORKDIR /build
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.14-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PNJ_DB_PATH=/app/data/pnj.sqlite3
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt \
    && groupadd --system pnj && useradd --system --gid pnj pnj \
    && mkdir -p /app/data && chown pnj:pnj /app/data
COPY backend/ ./backend/
COPY --from=web /build/src/211_travel_friends.json ./frontend/src/211_travel_friends.json
COPY --from=web /build/src/180_place_photos.json ./frontend/src/180_place_photos.json
COPY --from=web /build/dist/ ./frontend/dist/
USER pnj
EXPOSE 8000
CMD ["uvicorn", "backend._004_main:app", "--host", "0.0.0.0", "--port", "8000"]
