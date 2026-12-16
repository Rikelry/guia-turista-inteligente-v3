# Uma imagem só: compila a SPA e a entrega junto com a API FastAPI.
FROM node:24-slim AS spa
WORKDIR /spa
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
# "/" = a SPA chama a API no mesmo domínio. O Client ID do Google é público.
ARG VITE_GOOGLE_CLIENT_ID=776335673676-dk7od4ljhh43bio4bppf94i8ou0u9v9i.apps.googleusercontent.com
ENV VITE_API_BASE_URL=/ VITE_GOOGLE_CLIENT_ID=$VITE_GOOGLE_CLIENT_ID
RUN npm run build

FROM python:3.13-slim
ENV PYTHONUNBUFFERED=1
WORKDIR /app
COPY backend/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/ ./
COPY --from=spa /spa/dist ./static/spa
RUN useradd --system guia && chown -R guia static/data
USER guia
EXPOSE 8000
# Um worker só: as sessões ficam na memória do processo.
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers"]
