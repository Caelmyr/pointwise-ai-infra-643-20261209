FROM python:3.11-slim
WORKDIR /opt/lookout
COPY requirements.txt ./
COPY lookout ./lookout
COPY tests ./tests
COPY examples ./examples
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
ENTRYPOINT ["python", "-m", "lookout"]
CMD ["session"]
