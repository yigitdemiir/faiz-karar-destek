# Faiz Karar Destek: API, panel ve veri hattı için tek imaj.
# Hangi programın çalışacağını docker-compose.yml'deki "command" belirler (varsayılan: API).

FROM python:3.13-slim

# .pyc yazma, çıktıyı tamponlama (loglar anında görünsün)
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    HF_HOME=/app/.hf

WORKDIR /app

# Konteyner root olarak çalışmasın.
RUN useradd --create-home --uid 1000 uygulama && chown uygulama /app

# 1) Bağımlılıklar: kod değişince yeniden kurulmasın diye koddan önce.
#    torch önce CPU sürümüyle: varsayılan sürüm GPU kütüphaneleriyle birkaç GB.
COPY requirements.txt .
RUN pip install torch --index-url https://download.pytorch.org/whl/cpu \
 && pip install -r requirements.txt

USER uygulama

# 2) Embedding modelini imajın içine indir (~450 MB): konteyner açılışta internete çıkmasın.
#    Model adı src/rag.py'deki MODEL_ADI ile aynı olmalı; test bunu kontrol ediyor.
RUN python -c "from sentence_transformers import SentenceTransformer as S; S('intfloat/multilingual-e5-small')"
ENV HF_HUB_OFFLINE=1

# 3) Kod
COPY --chown=uygulama src/ src/
COPY --chown=uygulama panel/ panel/
COPY --chown=uygulama sql/ sql/
COPY --chown=uygulama .streamlit/ .streamlit/
RUN mkdir -p data logs

EXPOSE 8000
CMD ["uvicorn", "src.api:app", "--host", "0.0.0.0", "--port", "8000"]
