FROM python:3.12-slim

WORKDIR /app

# Dependências primeiro: essa camada fica em cache enquanto o requirements.txt não mudar
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY main.py .

# Roda como usuário comum, não como root
RUN useradd --create-home appuser
USER appuser

EXPOSE 8000

# Sem curl na imagem: o próprio Python consulta o /health
HEALTHCHECK --interval=30s --timeout=5s --start-period=5s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health')"

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
