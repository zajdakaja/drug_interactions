FROM python:3.9-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    build-essential \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Download spacy model
RUN python -m spacy download en_core_web_sm

COPY . .

# Install the app package in editable mode
RUN pip install -e .

ARG SERVICE=app
ENV SERVICE_NAME=$SERVICE

EXPOSE 8000
EXPOSE 8501

CMD if [ "$SERVICE_NAME" = "streamlit" ]; then \
      streamlit run streamlit_app.py --server.address 0.0.0.0; \
    else \
      uvicorn app.main:app --host 0.0.0.0 --port 8000; \
    fi
