# FedShield bank node: runs inside a member bank. Reads the bank's extract, writes alerts; sends only masked summaries.
FROM python:3.11-slim-bookworm
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir --retries 10 --timeout 120 -r requirements.txt
COPY fedshield/ fedshield/
COPY contracts/ contracts/
ENV FEDSHIELD_ENV=production
# the network model is mounted or shipped by the operator: /app/work/models/node_model.pkl
VOLUME ["/data", "/app/work"]
USER 1000
ENTRYPOINT ["python", "-m", "fedshield.node"]
CMD ["--help"]
