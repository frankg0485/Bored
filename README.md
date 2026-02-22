![alt text](logo.png)


A mobile app that helps you discover things to do based on your mood and preferences. Tell it what you're feeling or select categories, and get personalized event recommendations using semantic search powered by AI.

Checkout our demo here: https://www.youtube.com/watch?v=9zVihk8CJ5c

## Overview

**Bored** combines a React Native mobile frontend with a Flask backend powered by semantic search:

- **Frontend**: React Native + Expo app with solo and group discovery modes
- **Backend**: Flask API with PostgreSQL database and Qdrant vector search
- **AI-Powered**: Uses Google Gemini for category extraction and semantic embeddings
- **Group Features**: Create groups, share preferences, and find events together

Users can search by natural language ("jazz concerts and art galleries") or explicit tags. The system extracts categories, generates semantic embeddings, and returns the best matching events.

## Project Structure

```
frontend/bored/        # React Native mobile app (Expo)
backend/               # Flask API server
  pipeline/routes/     # API endpoints (plan, recommend, groups, admin)
  services/            # Business logic (search, embeddings, groups)
  db/                  # Database models
api/                   # Event data (JSON)
tests/                 # Backend test suite
```

## Quickstart

### Prerequisites

- Docker & Docker Compose (for backend)
- Node.js 18+ (for frontend)
- Google Gemini API key ([Get one here](https://aistudio.google.com/app/apikey))
- iOS Simulator (macOS) or Android emulator

### Backend Setup

1. **Configure environment**:
   ```bash
   cp .env.example .env
   # Edit .env and add your GEMINI_API_KEY
   ```

2. **Start services** (Flask, PostgreSQL, Qdrant):
   ```bash
   docker compose up --build
   ```
   Backend runs at `http://localhost:8000`

3. **Seed database** (initialize tables, ingest events, build vector index):
   ```bash
   docker compose exec backend python seed_db.py
   ```
   This will:
   - Drop and recreate all database tables
   - Ingest event data from `api/` directory
   - Build the vector search index with Gemini embeddings

4. **Verify it works**:
   ```bash
   curl -X POST http://localhost:8000/plan \
     -H "Content-Type: application/json" \
     -d '{"user_id":"demo", "text":"live music", "k":5}'
   ```

### Frontend Setup

1. **Navigate to frontend**:
   ```bash
   cd frontend/bored
   ```

2. **Install dependencies**:
   ```bash
   npm install
   ```

3. **Configure API endpoint** (optional):
   ```bash
   # Create .env.local to override defaults
   echo "EXPO_PUBLIC_API_BASE=http://localhost:8000" > .env.local
   ```

4. **Start Expo**:
   ```bash
   npx expo start
   ```

5. **Launch in simulator**:
   - Press `i` for iOS simulator
   - Press `a` for Android emulator
   - Scan QR code for physical device

### Testing the App

1. On the home screen, enter what you're looking for (e.g., "jazz concerts")
2. Select category tags or use the distance filter
3. Hold the "I'm Bored" button to get recommendations
4. Create/join groups to discover events with friends

### Development Tips

- **Reload app**: Press `r` in Expo terminal
- **Clear cache**: Press `Shift+R` in Expo terminal
- **Run multiple simulators**: Open Simulator.app twice, then press `i` in Expo
- **Test API endpoints**: Open `test_ui.html` in your browser

## Features

### Solo Discovery
- Natural language search ("jazz concerts and art galleries")
- Category-based filtering with explicit tags
- Location-based filtering with adjustable radius
- "I'm Bored" button for instant recommendations

### Group Discovery (TODO)
- Create/join groups with shareable codes
- Real-time lobby with member status
- Combined preference search across all group members
- Synchronized results for everyone

### Semantic Search
- AI-powered category extraction using Google Gemini
- 64-dimensional semantic embeddings for events
- Cosine similarity matching for relevant results
- Temporal boosting for upcoming events

## Key API Endpoints

### `POST /plan`
Get a ranked list of personalized events.

```bash
curl -X POST http://localhost:8000/plan \
  -H "Content-Type: application/json" \
  -d '{"user_id":"u1", "text":"jazz concerts", "k":5}'
```

**Parameters**: `user_id`, `text`, `tags`, `k`, `lat`, `lng`, `radius_km`

### `POST /recommend`
Get a single best-match event (the "I'm Bored" button).

```bash
curl -X POST http://localhost:8000/recommend \
  -H "Content-Type: application/json" \
  -d '{"user_id":"u1", "text":"live music", "lat":33.749, "lng":-84.388, "radius_km":10}'
```

### `POST /groups/create`
Create a new group lobby.

```bash
curl -X POST http://localhost:8000/groups/create \
  -H "Content-Type: application/json" \
  -d '{"user_id":"u1", "display_name":"Alice", "text":"outdoor activities", "tags":["Sports"]}'
```

### `POST /groups/join`
Join an existing group.

```bash
curl -X POST http://localhost:8000/groups/join \
  -H "Content-Type: application/json" \
  -d '{"code":"ABC123", "user_id":"u2", "display_name":"Bob"}'
```

Full API documentation available at `http://localhost:8000` when the server is running.

## Technical Details

### How Semantic Search Works

1. User provides **text** (natural language) and/or **tags** (explicit categories)
2. Gemini extracts categories from the text
3. Combined categories are embedded into a 64-dimensional vector
4. Qdrant vector search finds events with similar category embeddings
5. Results ranked by cosine similarity + temporal boosting

### Event Data Model

Events stored in PostgreSQL with:
- Basic info: `title`, `description`, `start_local`, `end_local`
- Location: `lat`, `lng` (for geo-filtering)
- Categories: List of tags (e.g., `["Music", "Nightlife", "Arts & Entertainment"]`)

Events indexed in Qdrant with:
- 64-dimensional category embedding (Gemini)
- Metadata for filtering (time, location, categories)

### Configuration

Key environment variables (see `.env.example`):

```bash
# Required
GEMINI_API_KEY=your_api_key_here

# Backend
DATABASE_URL=postgresql+psycopg://bored:bored@postgres:5432/bored
VECTOR_DB_PROVIDER=qdrant
QDRANT_URL=http://qdrant:6333

# Frontend (optional, defaults to localhost:8000)
EXPO_PUBLIC_API_BASE=http://localhost:8000
```

### Testing

```bash
# Backend tests (uses SQLite + in-memory vector store)
pytest -v

# Run specific tests
pytest tests/test_plan.py -v
pytest tests/test_groups.py -v
```

### Interactive API Testing

Open `test_ui.html` in your browser for a visual interface to test all endpoints.

## Contributing

This project was built for a hackathon. Feel free to fork and extend!