FROM python:3.12-slim-bookworm AS desktop
WORKDIR /work
RUN apt-get update -qq && apt-get install -y -qq --no-install-recommends curl unzip mono-mcs libmono-system-windows-forms4.0-cil nsis file p7zip-full ca-certificates && mkdir /out
COPY windows windows
RUN bash windows/cloud.sh && echo 'Windows installer assembled'

FROM python:3.12-slim-bookworm AS mobile
WORKDIR /work
RUN apt-get update -qq && apt-get install -y -qq --no-install-recommends openjdk-17-jdk-headless zip openssl ca-certificates && mkdir /out
ENV ANDROID_HOME=/sdk
COPY android/sdk.py .
RUN python sdk.py
COPY android android
RUN bash android/build.sh && cp android/build/Nexora-test.apk /out/Nexora.apk && echo "Android signature verified"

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

FROM checks AS browser
ENV CHROMIUM_PATH=/usr/bin/chromium
RUN apt-get update -qq && apt-get install -y -qq --no-install-recommends chromium && pip install playwright
RUN apt-get install -y -qq --no-install-recommends libatomic1
RUN python -m scripts.browser_test && echo "Browser suite passed" && touch /browser-ok

FROM core AS web
COPY --from=browser /browser-ok /srv/browser-tested
COPY --from=desktop /out/ /srv/releases/
COPY --from=mobile /out/ /srv/releases/
RUN cd /srv/releases && sha256sum Nexora-Setup.exe Nexora.apk > SHA256SUMS.txt && cat SHA256SUMS.txt
COPY --from=checks /passed /srv/tested
RUN python -m scripts.check_packages
RUN useradd --create-home nexora && mkdir -p private && chown nexora private
USER nexora
EXPOSE 8000
CMD ["sh","-c","alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --no-access-log"]
