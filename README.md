# Bored Backend (Flask + Postgres + Qdrant)

Backend MVP for event ingestion + vector indexing + recommendation planning.

## Structure

- `backend/app.py`: Flask app factory and bootstrap
- `backend/routes/*.py`: API endpoints
- `backend/db/models.py`: SQLAlchemy models (`events`, `user_profiles`, `feedback`)
- `backend/services/plan_service.py`: `/plan` ranking logic
- `backend/services/vector_store.py`: Qdrant/In-memory wrapper
- `backend/pipeline/ingest.py`: ingestion + normalization + dedupe + enrichment
- `backend/pipeline/embed.py`: event embedding + vector upsert
- `ingest_events.py`: CLI ingestion
- `build_index.py`: CLI index builder

## Quick Start (Docker)

1. Copy env file:

```bash
cp .env.example .env
```

2. Run services:

```bash
docker compose up --build
```

3. Ingest sample data:

```bash
curl -X POST http://localhost:8000/admin/ingest \
  -H "Content-Type: application/json" \
  -d '{"source":"sample_data/events.json", "source_name":"sample", "build_index":true}'
```

## CLI Commands

```bash
python ingest_events.py --source sample_data/events.json --source-name sample --build-index
python build_index.py --upcoming-only
```

## API Endpoints

### `GET /health`

if the service is up and running, should return 200 OK 

```bash
curl http://localhost:8000/health
```

### `POST /admin/ingest`

ingest sample json file. This data is alreayd formatted in a certain way.

```bash
curl -X POST http://localhost:8000/admin/ingest \
  -H "Content-Type: application/json" \
  -d '{"source":"sample_data/events.json", "build_index":true}'
```

### `POST /user/interests`

stores users interests as vector for later retrieval and filtering in `/plan` endpoint

```bash
curl -X POST http://localhost:8000/user/interests \
  -H "Content-Type: application/json" \
  -d '{"user_id":"u1","text":"I like jazz concerts and galleries","tags":["music","art"]}'
```

### `POST /plan`

generates top k recommendations for a user given their interests and constraints (time, budget, etc)

```bash
curl -X POST http://localhost:8000/plan \
  -H "Content-Type: application/json" \
  -d '{"user_id":"u1","k":5,"days_ahead":3650,"budget_max":80}'
```


working command
```bash
curl -s -X POST http://localhost:8000/plan \
  -H "Content-Type: application/json" \
  -d '{"user_id":"u1","k":3,"days_ahead":3650}' \
| jq '.results | to_entries | map({rank:(.key+1), event_id:.value.event_id, title:.value.event.title, score:.value.score, why:.value.why, tags:.value.event.tags})'
```

### `POST /feedback`

stores user feedback on recommended events for future ranking improvements. Feedback can be "like", "save" , or "ignore".

save/like r just for the user's information at the moment

like 

```bash
curl -X POST http://localhost:8000/feedback \
  -H "Content-Type: application/json" \
  -d '{"user_id":"u1","event_id":1,"action":"ignore"}'
```

## MVP Contract Fields

Vector payload fields used for filtering:

- `event_id`
- `start_time_epoch`
- `price_min`
- `price_max`
- `tags`
- `lat`
- `lng`

## Testing

```bash
pytest -q
```

Tests run against SQLite + in-memory vector store and smoke each endpoint.
