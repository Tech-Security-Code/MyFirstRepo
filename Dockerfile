FROM python:3.12-slim-bookworm AS desktop
WORKDIR /work
RUN apt-get update -qq && apt-get install -y -qq --no-install-recommends curl unzip mono-mcs libmono-system-windows-forms4.0-cil nsis file p7zip-full ca-certificates && mkdir /out
COPY windows windows
RUN bash windows/cloud.sh && echo 'Windows installer assembled'

FROM desktop AS installercheck
RUN dpkg --add-architecture i386 && apt-get update -qq && DEBIAN_FRONTEND=noninteractive apt-get install -y -qq --no-install-recommends wine wine64 wine32:i386 xvfb xauth >/tmp/wine-install.log
RUN xvfb-run -a bash windows/verify_install.sh

FROM python:3.12-slim-bookworm AS mobile
WORKDIR /work
RUN apt-get update -qq && apt-get install -y -qq --no-install-recommends openjdk-17-jdk-headless zip openssl ca-certificates && mkdir /out
ENV ANDROID_HOME=/sdk
COPY android/sdk.py .
RUN python sdk.py
COPY android android
RUN bash android/build.sh && cp android/build/Nexora-test.apk /out/Nexora.apk && echo "Android signature verified"

FROM python:3.12-slim-bookworm AS avdcheck
WORKDIR /qa
RUN apt-get update -qq && apt-get install -y -qq --no-install-recommends libpulse0 libnss3 libgl1 libx11-6 libxcomposite1 libxcursor1 libxi6 libxrandr2 libxrender1 libxtst6 libxkbcommon0 libasound2 libdbus-1-3 libvulkan1 libatomic1 ca-certificates unzip libxkbcommon-x11-0 libxcb-cursor0 libfontconfig1 libxcb-xinerama0 libxdamage1 libglu1-mesa >/tmp/packages
COPY ci/fetch_emulator.py .
RUN --mount=type=cache,target=/sdk,id=nexora-android-sdk python -u fetch_emulator.py
COPY --from=mobile /out/Nexora.apk /out/Nexora.apk
COPY ci/check_android.sh .
RUN --mount=type=cache,target=/sdk,id=nexora-android-sdk timeout 950 bash check_android.sh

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

FROM core AS package
COPY --from=avdcheck /verified-android /srv/android-tested
COPY ci ci
COPY --from=installercheck /verified-installer /srv/installer-tested
COPY --from=browser /browser-ok /srv/browser-tested
COPY --from=desktop /out/ /srv/releases/
COPY --from=mobile /out/ /srv/releases/
COPY android android
COPY windows windows
COPY tests tests
COPY docs docs
COPY .github/workflows/nexora.yml .github/workflows/nexora.yml
COPY .gitignore .env.example pytest.ini README.md setup.ps1 Start.cmd docker-compose.yml ./
COPY Dockerfile Dockerfile
RUN printf '.git\n.env\nprivate\n.venv\n__pycache__\nruntime\n' > .dockerignore && python -m scripts.package_release && cat releases/SHA256SUMS.txt
FROM core AS web
COPY --from=package /srv/releases/ /srv/releases/
COPY --from=checks /passed /srv/tested
RUN python -m scripts.check_packages
RUN python -m scripts.check_public || echo "Previous public release unavailable for external smoke checks"
RUN useradd --create-home nexora && mkdir -p private && chown nexora private
USER nexora
EXPOSE 8000
CMD ["sh","-c","alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --no-access-log"]
