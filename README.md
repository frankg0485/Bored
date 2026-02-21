# Bored Backend (Flask + Postgres + Qdrant)

Backend MVP for event ingestion + vector indexing + two-mode recommendation (fuzzy & specific).

## Architecture Overview

**Bored** provides personalized event recommendations through two distinct search modes:

- **Fuzzy Mode**: Vibe-based matching using an 11-dimensional preference space for indecisive users seeking serendipitous recommendations
- **Specific Mode**: Category-based semantic search using 64-dimensional embeddings for users who know what they want

Each event is indexed with **two embeddings**:
1. **Vibe vector (11-dim)**: Derived from event vibes for fuzzy search
2. **Category vector (64-dim)**: Gemini embedding from event categories for specific search

Both vectors are stored in a single Qdrant collection with named vectors for efficient retrieval.

## Structure

- `backend/app.py`: Flask app factory and bootstrap
- `backend/pipeline/routes/*.py`: API endpoints (health, user, plan, recommend, feedback, group, admin)
- `backend/db/models.py`: SQLAlchemy models (`Event`, `UserProfile`, `Feedback`)
- `backend/services/plan_service.py`: `/plan` ranking logic with dual-mode search
- `backend/services/recommend_service.py`: `/recommend` single-decision logic
- `backend/services/vector_service.py`: 11-dim vibe vector operations (cosine similarity, nudging, centroids)
- `backend/services/vector_store.py`: Qdrant/In-memory wrapper with named vector support
- `backend/services/embedding_service.py`: Gemini API integration for category embeddings
- `backend/pipeline/embed.py`: Event dual-embedding generation + vector upsert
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

The backend will automatically generate both vibe (11-dim) and category (64-dim) embeddings for all events.

### 4. Try Fuzzy Search

```bash
# Set vibe preferences
curl -X POST http://localhost:8000/user/interests \
  -H "Content-Type: application/json" \
  -d '{"user_id":"demo", "vibe_weights":{"Nightlife":0.9, "Food & Drink":0.7, "Social":0.6}}'

# Get recommendations
curl -X POST http://localhost:8000/plan \
  -H "Content-Type: application/json" \
  -d '{"user_id":"demo", "mode":"fuzzy", "k":5, "days_ahead":7}'
```

### 5. Try Specific Search

```bash
# No setup needed - just query with text
curl -X POST http://localhost:8000/plan \
  -H "Content-Type: application/json" \
  -d '{"user_id":"demo", "mode":"specific", "text":"jazz concerts and art museums", "k":5}'
```

### 6. Open Interactive UI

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

Set or update a user's **vibe preferences** for fuzzy search mode. This endpoint ONLY updates vibe_weights—text-based queries should use the `specific` mode in `/plan` or `/recommend`.

**Available Vibes:** `Active & Outdoors`, `Chill & Study`, `Culture`, `Food & Drink`, `Fun & Games`, `Health`, `Nightlife`, `Professional`, `Shopping`, `Social`, `Travel`

```bash
curl -X POST http://localhost:8000/user/interests \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": "u1",
    "vibe_weights": {
      "Nightlife": 0.9,
      "Food & Drink": 0.6,
      "Social": 0.5
    }
  }'
```

**Response:**
```json
{
  "user_id": "u1",
  "vibe_weights": {"Nightlife": 0.9, "Food & Drink": 0.6, "Social": 0.5},
  "top_vibes": ["Nightlife", "Food & Drink", "Social"],
  "saved_event_ids": [],
  "ignored_event_ids": []
}
```

### `POST /plan`

Generate a ranked list of personalized upcoming events using either **fuzzy** or **specific** search mode.

**Mode Parameter (Required):**
- `"fuzzy"`: Uses stored vibe_weights for vibe-based matching (11-dim). Requires user to have set vibe preferences via `/user/interests`.
- `"specific"`: Uses text input to extract categories and generate semantic embeddings (64-dim). Requires `text` parameter.

**Fuzzy Mode Example:**
```bash
curl -X POST http://localhost:8000/plan \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": "u1",
    "mode": "fuzzy",
    "k": 5,
    "days_ahead": 7
  }'
```

**Specific Mode Example:**
```bash
curl -X POST http://localhost:8000/plan \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": "u1",
    "mode": "specific",
    "text": "jazz concerts and art galleries",
    "k": 5,
    "days_ahead": 7
  }'
```

**Pretty Print with jq:**
```bash
curl -s -X POST http://localhost:8000/plan \
  -H "Content-Type: application/json" \
  -d '{"user_id":"u1","mode":"fuzzy","k":3,"days_ahead":7}' \
| jq '.results | to_entries | map({
    rank: (.key+1),
    event_id: .value.event_id,
    title: .value.event.title,
    score: .value.score,
    why: .value.why,
    vibes: .value.event.vibes,
    categories: .value.event.categories
  })'
```

### `POST /recommend`

The "I'm Bored" button—returns exactly one best-match event using fuzzy or specific search.

**Fuzzy Mode Example:**
```bash
curl -X POST http://localhost:8000/recommend \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": "u1",
    "mode": "fuzzy",
    "lat": 33.749,
    "lng": -84.388,
    "radius_km": 10
  }'
```

**Specific Mode Example:**
```bash
curl -X POST http://localhost:8000/recommend \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": "u1",
    "mode": "specific",
    "text": "rooftop bars with live music",
    "lat": 33.749,
    "lng": -84.388,
    "radius_km": 10
  }'
```

### `POST /group/decide`

Find one event that best satisfies a group, computed as the centroid of all members' vibe vectors.

```bash
curl -X POST http://localhost:8000/group/decide \
  -H "Content-Type: application/json" \
  -d '{
    "user_ids": ["u1", "u2", "u3"],
    "lat": 33.749,
    "lng": -84.388,
    "radius_km": 10
  }'
```

### `POST /feedback`

Record user feedback on recommended events. Actions: `save`, `like`, or `ignore`.

```bash
curl -X POST http://localhost:8000/feedback \
  -H "Content-Type: application/json" \
  -d '{"user_id":"u1", "event_id":1, "action":"like"}'
```

### `POST /feedback/veto`

Hard-skip an event. The user's vibe weights are nudged away from the event's vibes, and the event is permanently excluded from future results.

```bash
curl -X POST http://localhost:8000/feedback/veto \
  -H "Content-Type: application/json" \
  -d '{"user_id":"u1", "event_id":1, "alpha":0.20}'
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
- `categories`: List of Foursquare-style category tags (e.g., `["Music Venue", "Bar"]`)
- `vibes`: List of vibe tags from 11-dim vibe space (e.g., `["Nightlife", "Social"]`)
- `parent_category`: Top-level category grouping

### Vector Store Payload
The following fields are indexed in Qdrant for filtering:
- `event_id`: Event identifier
- `start_time_epoch`: Unix timestamp for temporal filtering
- `lat`, `lng`: Coordinates for geo-radius filtering
- `categories`: Category tags for tag-based filtering
- `vibes`: Vibe tags for vibe-based explanations
- `parent_category`: High-level category grouping

### Dual Embeddings
Each event is indexed with two named vectors in Qdrant:

1. **`vibe` vector (11-dim)**
   - Derived from the event's `vibes` field
   - Generated using `VectorService.event_vector()`
   - Used for fuzzy search mode

2. **`category` vector (64-dim)**
   - Gemini embedding of the event's `categories` field
   - Generated using `gemini_embedding()` with model `gemini-embedding-001`
   - Used for specific search mode
   - Falls back to deterministic SHA-256 embedding if Gemini unavailable

## Two-Mode Search Architecture

### Fuzzy Mode (Vibe-Based Search)

**Use Case:** Indecisive users who want serendipitous, mood-based recommendations

**How It Works:**
1. User sets vibe preferences via `/user/interests` (e.g., `{"Nightlife": 0.9, "Social": 0.6}`)
2. System converts preferences to an 11-dim vibe vector using `VectorService.user_vector()`
3. Search queries the `vibe` named vector in Qdrant (11-dim cosine similarity)
4. Returns events that match the user's vibe profile

**Example Flow:**
```bash
# 1. Set vibe preferences
curl -X POST http://localhost:8000/user/interests \
  -d '{"user_id":"u1", "vibe_weights":{"Nightlife":0.9, "Food & Drink":0.6}}'

# 2. Get fuzzy recommendations
curl -X POST http://localhost:8000/plan \
  -d '{"user_id":"u1", "mode":"fuzzy", "k":5}'
```

### Specific Mode (Category-Based Search)

**Use Case:** Users who know exactly what they want (e.g., "jazz concerts")

**How It Works:**
1. User provides text describing their interest (e.g., "jazz concerts and art galleries")
2. System extracts categories using Gemini categorization
3. System generates 64-dim Gemini embedding from the categories
4. Search queries the `category` named vector in Qdrant (64-dim cosine similarity)
5. Returns events with precise semantic category matches

**Example Flow:**
```bash
# No setup needed - just query with text
curl -X POST http://localhost:8000/plan \
  -d '{"user_id":"u1", "mode":"specific", "text":"jazz concerts and art galleries", "k":5}'
```

### Comparison

| Aspect | Fuzzy Mode | Specific Mode |
|--------|------------|---------------|
| **Setup Required** | Yes (set vibe_weights first) | No |
| **Input** | No text needed | Requires text |
| **Vector Used** | `vibe` (11-dim) | `category` (64-dim) |
| **Search Type** | Mood/vibe matching | Semantic category matching |
| **Best For** | "What should I do?" | "Find me X" |
| **User Type** | Indecisive, exploratory | Decisive, specific intent |

## The 11-Dimensional Vibe Space

Vibes represent high-level activity moods/themes that events can be tagged with:

1. **Active & Outdoors** — hiking, sports, outdoor adventures
2. **Chill & Study** — libraries, cafés, coworking spaces
3. **Culture** — museums, theater, art galleries
4. **Food & Drink** — restaurants, bars, food festivals
5. **Fun & Games** — arcades, escape rooms, bowling
6. **Health** — yoga, gyms, wellness activities
7. **Nightlife** — clubs, late-night bars, concerts
8. **Professional** — networking events, conferences
9. **Shopping** — markets, retail, boutiques
10. **Social** — meetups, parties, social gatherings
11. **Travel** — tours, sightseeing, travel experiences

Users set their vibe preferences via `/user/interests` with weights 0.0–1.0 per vibe. These preferences are stored as an 11-dimensional vector and used for fuzzy search mode.

## Configuration

Key environment variables in `.env`:

```bash
# Database
DATABASE_URL=postgresql+psycopg://bored:bored@postgres:5432/bored

# Vector Store
VECTOR_DB_PROVIDER=qdrant  # or "inmemory" for testing
QDRANT_URL=http://qdrant:6333
QDRANT_COLLECTION=events
VIBE_DIM=11                # Vibe vector dimension
CATEGORY_DIM=64            # Category embedding dimension

# Gemini API
GEMINI_API_KEY=your_api_key_here
GEMINI_MODEL=gemini-2.5-flash                    # For categorization
GEMINI_CATEGORY_EMBEDDING_MODEL=gemini-embedding-001  # For embeddings
EMBEDDING_BATCH_SIZE=100                        # Batch size for embeddings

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
pytest tests/test_vector_service.py -v
```

Tests use SQLite + in-memory vector store for fast execution without external dependencies.

## Interactive UI

Open `test_ui.html` in a browser for an interactive API testing interface with all endpoints.
