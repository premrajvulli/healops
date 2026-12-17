# Only the standard-library simulation ships in this small image.
FROM python:3.12-slim
WORKDIR /lab
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY engine.py demo.py ./
USER 10001:10001
CMD ["python","demo.py"]
