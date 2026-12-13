FROM python:3.11-slim AS sources
RUN apt-get update && apt-get install -y --no-install-recommends git ca-certificates && rm -rf /var/lib/apt/lists/*
WORKDIR /src
RUN set -eu; \
    for spec in 'donate-stars 8a8e189a18c06914c2c80ad39f745767b7294aa8 support' 'jpn-learn-tg-bot be117bd23edc4571c8ebf0074cea71a1238126f9 jpn' 'AI_bot 1d17db20babdbb3fa776eb27a4f4af4b824188d2 oyama'; do \
      set -- $spec; git init -q /tmp/repo; git -C /tmp/repo fetch -q --depth=1 "https://github.com/Luck1y1337/$1.git" "$2"; \
      test "$(git -C /tmp/repo rev-parse FETCH_HEAD)" = "$2"; mkdir "$3"; git -C /tmp/repo archive "$2" | tar -x -C "$3"; rm -rf /tmp/repo; \
    done; \
    sed -i 's/drop_pending_updates=True/drop_pending_updates=False/g' support/bot.py jpn/bot.py oyama/main.py
COPY patch_sources.py /tmp/patch_sources.py
RUN python /tmp/patch_sources.py
COPY chat_provider.py /src/oyama/ai/mistral_client.py
FROM python:3.11-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 MPLBACKEND=Agg OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
WORKDIR /opt/bots
COPY --from=sources /src/ .
RUN sed '/^pytest/d' oyama/requirements.txt >/tmp/oyama.txt && \
    python -m pip install --no-cache-dir -r /tmp/oyama.txt deep-translator 'APScheduler>=3.10,<4'
COPY launcher.py .
CMD ["python", "/opt/bots/launcher.py"]
