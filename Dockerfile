FROM python:3.12-slim
WORKDIR /app
COPY relay.py .
USER 65534
CMD ["python", "relay.py"]
