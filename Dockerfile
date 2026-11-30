FROM python:3.13-slim

ENV PYTHONUNBUFFERED=1 \
    TZ=Asia/Shanghai

WORKDIR /app

COPY requirements.txt .
# 强制使用官方 PyPI：部分 NAS 的默认 pip 镜像缺少 charset-normalizer
RUN pip install --no-cache-dir --index-url https://pypi.org/simple --timeout 60 --retries 5 -r requirements.txt

COPY . .

EXPOSE 5000

CMD ["python", "app.py"]
