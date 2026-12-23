# ---- builder: install Python deps (needs pip + headers for native extensions) ----
FROM cgr.dev/chainguard/python:latest-dev AS builder

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir --user -r requirements.txt

# ---- runtime: Chainguard's minimal, continuously-rebuilt image (near-zero known CVEs) ----
FROM cgr.dev/chainguard/python:latest

WORKDIR /app

# Chainguard images run as "nonroot" by default in both stages, so the
# copied packages keep correct ownership without a separate chown step.
COPY --from=builder /home/nonroot/.local /home/nonroot/.local
COPY . .

ENV PATH=/home/nonroot/.local/bin:$PATH

EXPOSE 8000

ENTRYPOINT ["python", "-m", "uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
