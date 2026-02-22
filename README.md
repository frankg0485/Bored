# Bored Backend (Flask + Postgres + Qdrant)

Backend MVP for event ingestion + vector indexing + category-based semantic recommendations.

## Architecture Overview

**Bored** provides personalized event recommendations through category-based semantic search:

Users provide **text** (natural language description) and/or **tags** (explicit categories), which are combined to extract categories using Gemini. These categories are embedded into a **64-dimensional vector** using Gemini's embedding model (`gemini-embedding-001`) for semantic search.

Each event is indexed with a **single 64-dim category embedding** derived from its category tags, stored in Qdrant for efficient retrieval.

## Structure

- `backend/app.py`: Flask app factory and bootstrap
- `backend/pipeline/routes/*.py`: API endpoints (health, user, plan, recommend, search, friends, admin)
- `backend/db/models.py`: SQLAlchemy models (`Event`, `UserProfile`)
- `backend/services/plan_service.py`: `/plan` ranking logic with category-based search
- `backend/services/recommend_service.py`: `/recommend` single-decision logic
- `backend/services/vector_store.py`: Qdrant/In-memory wrapper for vector operations
- `backend/services/embedding_service.py`: Gemini API integration for category extraction and embeddings
- `backend/pipeline/embed.py`: Event category embedding generation + vector upsert
- `backend/pipeline/ingest.py`: Event ingestion + normalization + dedupe + enrichment

## Quick Start (Docker)

### 1. Setup

Copy env file and configure Gemini API key:

```bash
cp .env.example .env
# Add your GEMINI_API_KEY to .env
```

### 2. Start Services

```bash
docker compose up --build
```

This starts:
- Flask backend (port 8000)
- PostgreSQL database (port 5432)
- Qdrant vector database (port 6333)

### 3. Ingest Events

```bash
curl -X POST http://localhost:8000/admin/ingest \
  -H "Content-Type: application/json" \
  -d '{"source":"sample_data/events.json", "source_name":"sample", "build_index":true}'
```

The backend will automatically generate 64-dim category embeddings for all events using Gemini.

### 4. Try Category-Based Search

```bash
# Search with natural language text
curl -X POST http://localhost:8000/plan \
  -H "Content-Type: application/json" \
  -d '{"user_id":"demo", "text":"jazz concerts and art museums", "k":5}'

# Search with explicit tags
curl -X POST http://localhost:8000/plan \
  -H "Content-Type: application/json" \
  -d '{"user_id":"demo", "tags":["Music", "Arts & Entertainment"], "k":5}'

# Combine text and tags
curl -X POST http://localhost:8000/plan \
  -H "Content-Type: application/json" \
  -d '{"user_id":"demo", "text":"outdoor activities", "tags":["Sports"], "k":5}'
```

### 5. Open Interactive UI

Open `test_ui.html` in your browser for a visual interface to test all endpoints.

## API Endpoints

### `GET /health`

Health check endpoint.

```bash
curl http://localhost:8000/health
```

### `POST /admin/ingest`

Ingest events from a JSON file and optionally rebuild the vector index.

```bash
curl -X POST http://localhost:8000/admin/ingest \
  -H "Content-Type: application/json" \
  -d '{"source":"sample_data/events.json", "source_name":"sample", "build_index":true}'
```

### `POST /user/interests`

**Legacy endpoint** - currently a no-op placeholder kept for backward compatibility. User preferences are now managed via `text` and `tags` parameters in `/plan` and `/recommend` endpoints.

```bash
curl -X POST http://localhost:8000/user/interests \
  -H "Content-Type: application/json" \
  -d '{"user_id": "u1"}'
```

**Response:**
```json
{
  "user_id": "u1",
  "message": "This endpoint is currently a no-op"
}
```

### `POST /plan`

Generate a ranked list of personalized upcoming events using category-based semantic search.

**Parameters:**
- `user_id` (required): User identifier
- `text` (optional): Natural language description of interests
- `tags` (optional): List of explicit category names
- `k` (optional): Number of results to return (default: 10)
- `days_ahead` (optional): Number of days to look ahead
- `exclude_event_ids` (optional): List of event IDs to exclude

**Example with Text:**
```bash
curl -X POST http://localhost:8000/plan \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": "u1",
    "text": "jazz concerts and art galleries",
    "k": 5,
    "days_ahead": 7
  }'
```

**Example with Tags:**
```bash
curl -X POST http://localhost:8000/plan \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": "u1",
    "tags": ["Music", "Arts & Entertainment"],
    "k": 5
  }'
```

**Example with Text + Tags:**
```bash
curl -X POST http://localhost:8000/plan \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": "u1",
    "text": "outdoor activities",
    "tags": ["Sports", "Recreation"],
    "k": 5
  }'
```

**Pretty Print with jq:**
```bash
curl -s -X POST http://localhost:8000/plan \
  -H "Content-Type: application/json" \
  -d '{"user_id":"u1","text":"live music","k":3}' \
| jq '.results | to_entries | map({
    rank: (.key+1),
    event_id: .value.event_id,
    title: .value.event.title,
    score: .value.score,
    why: .value.why,
    categories: .value.event.categories
  })'
```

### `POST /recommend`

The "I'm Bored" button—returns exactly one best-match event using category-based semantic search.

**Parameters:**
- `user_id` (required): User identifier
- `text` (optional): Natural language description of interests
- `tags` (optional): List of explicit category names
- `lat`, `lng` (optional): User's current location for geo-filtering
- `radius_km` (optional): Search radius in kilometers
- `exclude_event_ids` (optional): List of event IDs to exclude

**Example with Text:**
```bash
curl -X POST http://localhost:8000/recommend \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": "u1",
    "text": "rooftop bars with live music",
    "lat": 33.749,
    "lng": -84.388,
    "radius_km": 10
  }'
```

**Example with Tags:**
```bash
curl -X POST http://localhost:8000/recommend \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": "u1",
    "tags": ["Nightlife", "Music"],
    "lat": 33.749,
    "lng": -84.388,
    "radius_km": 10
  }'
```

## Event Data Model

Each event in the system has the following structure:

### Database Fields (`Event` model)
- `id`: Unique event identifier
- `title`: Event name
- `description`: Event description
- `start_local`: ISO timestamp of event start (local timezone)
- `end_local`: ISO timestamp of event end (local timezone)
- `lat`: Latitude coordinate
- `lng`: Longitude coordinate
- `categories`: List of category tags (e.g., `["Music", "Nightlife", "Arts & Entertainment"]`)

### Vector Store Payload
The following fields are indexed in Qdrant for filtering:
- `event_id`: Event identifier
- `start_time_epoch`: Unix timestamp for temporal filtering
- `lat`, `lng`: Coordinates for geo-radius filtering
- `categories`: Category tags for tag-based filtering

### Event Embedding
Each event is indexed with a **single 64-dim category vector** in Qdrant:

- **Category embedding (64-dim)**
  - Gemini embedding of the event's `categories` field
  - Generated using `gemini_embedding()` with model `gemini-embedding-001`
  - Used for semantic category matching
  - Falls back to deterministic SHA-256 embedding if Gemini unavailable

## Category-Based Search

**How It Works:**

1. User provides **text** (natural language description) and/or **tags** (explicit category names)
2. System uses Gemini to extract categories from the text
3. Categories from text and explicit tags are combined
4. System generates 64-dim Gemini embedding from the combined categories
5. Search queries Qdrant using cosine similarity on the category vectors
6. Returns events with the best semantic category matches

**Example Flow:**
```bash
# Search with text
curl -X POST http://localhost:8000/plan \
  -d '{"user_id":"u1", "text":"jazz concerts and art galleries", "k":5}'

# Search with tags
curl -X POST http://localhost:8000/plan \
  -d '{"user_id":"u1", "tags":["Music", "Arts & Entertainment"], "k":5}'

# Search with both
curl -X POST http://localhost:8000/plan \
  -d '{"user_id":"u1", "text":"outdoor activities", "tags":["Sports"], "k":5}'
```

## Configuration

Key environment variables in `.env`:

```bash
# Database
DATABASE_URL=postgresql+psycopg://bored:bored@postgres:5432/bored

# Vector Store
VECTOR_DB_PROVIDER=qdrant  # or "inmemory" for testing
QDRANT_URL=http://qdrant:6333
QDRANT_COLLECTION=events
EMBEDDING_DIM=768          # Category embedding dimension (768, 1536, or 3072 supported)
EMBEDDING_BATCH_SIZE=100   # Batch size for embeddings

# Gemini API
GEMINI_API_KEY=your_api_key_here
GEMINI_MODEL=gemini-2.5-flash                   # For categorization
GEMINI_EMBEDDING_MODEL=gemini-embedding-001     # For embeddings

# Recommendation Settings
DEFAULT_CANDIDATE_K=100    # Number of candidates to retrieve from vector search
DEFAULT_PLAN_K=10          # Default number of results to return in /plan
SOON_BOOST_HOURS=72.0      # Boost score for events starting within this window
```

## Testing

Run all tests:
```bash
pytest -v
```

Run specific test files:
```bash
pytest tests/test_plan.py -v
pytest tests/test_recommend.py -v
pytest tests/test_embed.py -v
```

Tests use SQLite + in-memory vector store for fast execution without external dependencies.

## Interactive UI

Open `test_ui.html` in a browser for an interactive API testing interface with all endpoints.



docker compose exec backend python seed_db.py