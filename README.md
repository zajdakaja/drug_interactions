# Drug Interaction Analysis Application - Phase 2

## 1. Application Overview and Features

### 1.1 General Description

This application is designed to analyze drug interactions using various technologies:

- **Data Retrieval:** Fetching data from external sources (e.g., FDA API).
- **Data Storage:** Processing and saving data into databases (PostgreSQL, MongoDB) with connection pooling.
- **Recommendation Generation:** Utilizing GPT models (e.g., GPT-4) to provide recommendations.
- **Vector Search:** Implementing vector-based search (Qdrant).
- **Interactive Interface:** Streamlit-based user interface and FastAPI-powered REST API.
- **Testing:** Pytest suite with 70%+ coverage.
- **Containerization:** Docker and Docker Compose support.

### 1.2 Project Structure

- `app/`: Core application package.
  - `main.py`: Main FastAPI file defining endpoints and lifespan.
  - `config.py`: Configuration and environment variable management.
  - `data_fetch.py`: Fetches drug data from external APIs.
  - `data_store.py`: Handles data storage/retrieval in PostgreSQL and MongoDB with pooling.
  - `llm_integration.py`: Integrates OpenAI GPT for generating recommendations.
  - `nlp_process.py`: Text processing using SpaCy, Regex, and BeautifulSoup.
  - `vector_search.py`: Vector search with Qdrant and SentenceTransformers.
- `tests/`: Pytest test suite.
- `streamlit_app.py`: Interactive Streamlit application.
- `Dockerfile`: Application container definition.
- `docker-compose.yml`: Multi-container orchestration.

---

## 2. Step-by-Step: Running the Application

### 2.1 Using Docker Compose (Recommended)

1. Ensure you have Docker and Docker Compose installed.
2. Create a `.env` file from `.env.example` and set your `OPENAI_API_KEY`.
3. Run the application:

   ```bash
   docker-compose up --build
   ```

4. Access:
   - FastAPI: `http://localhost:8000`
   - Swagger UI: `http://localhost:8000/docs`
   - Streamlit UI: `http://localhost:8501`

### 2.2 Local Development Setup

1. Create a virtual environment (Python 3.9+):
   ```bash
   python -m venv .venv
   source .venv/bin/activate  # or .venv\Scripts\activate on Windows
   ```
2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   pip install -e .
   python -m spacy download en_core_web_sm
   ```
3. Ensure PostgreSQL, MongoDB, and Qdrant are running locally.
4. Set up environment variables in `.env`.
5. Run tests:
   ```bash
   pytest --cov=app
   ```
6. Start the server:
   ```bash
   uvicorn app.main:app --reload
   ```

---

## 3. Phase 2 Improvements

- **Connection Pooling:**
  - PostgreSQL: SQLAlchemy with `QueuePool`, `pool_size=5`, `max_overflow=10`.
  - MongoDB: `maxPoolSize=10` in connection URI/options.
- **Organized Structure:** Moved all core logic to `app/` package and tests to `tests/`.
- **Testing:** Comprehensive test suite using `pytest` and `pytest-cov`, reaching over 70% coverage.
- **Lifespan Management:** Proper startup and shutdown handling for database connections.
- **Configuration:** Environment variables managed via Pydantic `BaseSettings`.
