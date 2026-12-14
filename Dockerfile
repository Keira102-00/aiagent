FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app \
    MCP_SERVER_COMMAND=python \
    MCP_SERVER_ARGS=-m,financial_data_mcp.server \
    RAG_PERSIST_DIRECTORY=/app/data/chroma \
    KNOWLEDGE_ALLOWED_DIRECTORY=/app/knowledge_documents

WORKDIR /app
COPY requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt
COPY backend ./backend
COPY financial_data_mcp ./financial_data_mcp
COPY frontend ./frontend
COPY evaluation ./evaluation

RUN mkdir -p /app/data/chroma /app/knowledge_documents \
    && useradd --create-home --uid 10001 appuser \
    && chown -R appuser:appuser /app
USER appuser

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=3)"

CMD ["uvicorn", "backend.app.main:app", "--host", "0.0.0.0", "--port", "8000"]
