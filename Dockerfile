FROM python:3.12-slim-bookworm AS core
ENV OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
WORKDIR /srv
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app app
COPY scripts scripts
COPY migrations migrations
COPY alembic.ini .
RUN python -m scripts.assets

FROM core AS checks
COPY tests tests
COPY pytest.ini .
RUN python -m pytest -q --disable-warnings --tb=short && touch /passed

FROM core AS web
COPY --from=checks /passed /srv/tested
RUN useradd --create-home nexora && mkdir -p private && chown nexora private
USER nexora
EXPOSE 8000
CMD ["sh","-c","alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --no-access-log"]
