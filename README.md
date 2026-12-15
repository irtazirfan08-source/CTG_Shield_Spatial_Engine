# ðŸ›¡ï¸ CTG Shield â€” Spatial Backend Engine

[![CTG Shield Backend CI](https://github.com/irtazirfan08-source/CTG_Shield_Spatial_Engine/actions/workflows/test.yml/badge.svg)](https://github.com/irtazirfan08-source/CTG_Shield_Spatial_Engine/actions/workflows/test.yml)
![Python Version](https://img.shields.io/badge/python-3.11%2B-blue)
![PyTest](https://img.shields.io/badge/tests-34%20passed-brightgreen)
![PostGIS](https://img.shields.io/badge/PostGIS-Spatial%204326-336791)

High-performance FastAPI, PostgreSQL, and PostGIS backend engine providing real-time spatial analysis, citizen authentication, and WebSocket emergency broadcasting for the Chittagong metropolitan area.

- **Production API:** https://ctg-shield-backend.onrender.com
- **Interactive Swagger Docs:** https://ctg-shield-backend.onrender.com/docs

---

## ðŸ“± Mobile Client (Android)

Download the verified production APK featuring citizen authentication, live safety radar, and emergency SOS dispatch:

[![Download Android APK](https://img.shields.io/badge/Download-Android%20APK%20(v1.0.1)-3B82F6?style=for-the-badge&logo=android&logoColor=white)](https://github.com/irtazirfan08-source/CTG_Shield_Mobile/releases/download/v1.0.1/app-release.apk)

- **Mobile Source Repository:** [CTG_Shield_Mobile](https://github.com/irtazirfan08-source/CTG_Shield_Mobile)

---

## ðŸ›ï¸ System Architecture

```mermaid
flowchart TD
    Client[Flutter Mobile Client / Web Console] -->|HTTPS REST| Gateway[FastAPI Gateway: main.py]
    Client -->|Bidirectional WS| WSStream[WS /ws/safety-stream/user_id]

    subgraph Spatial & Auth Services
        Gateway -->|JWT & Bcrypt| Auth[auth_utils.py]
        Gateway -->|ST_Contains & ST_DWithin| Spatial[SpatialSafetyService: spatial_service.py]
        Spatial --> PostGIS[(PostgreSQL 16 + PostGIS)]
    end

    subgraph Real-Time Proximity SOS Engine
        Gateway -->|POST /api/v1/sos/trigger| Dispatcher[ProximitySOSDispatcher: sos_dispatcher.py]
        WSStream -->|Live GPS Pings| Dispatcher
        Dispatcher -->|Haversine Radius Filter| WSStream
        Dispatcher -->|Channel Broadcast| PubSub[RedisBroadcastManager: pubsub.py]
    end
```

- **Spatial Polygon Engine:** PostgreSQL 16 + PostGIS for point-in-polygon (`ST_Contains`) and metric distance calculations (`ST_DWithin`).
- **Temporal Risk Windows:** Slices crime probabilities by recurring hour blocks (e.g., Early Morning Snatching vs. Late Night Corridors).
- **Citizen Authentication:** Direct bcrypt password hashing with Jose JWT token generation and persistent session validation.
- **Proximity SOS Dispatcher & PubSub:** Asynchronous WebSocket engine and Redis PubSub broadcaster tracking live client coordinates and pushing emergency sirens to responders within a 2.5 km radius.
- **Interactive UI:** OpenStreetMap + Leaflet.js real-time risk heatmaps and live incident reporting console.

---

## ðŸš€ Endpoints & Interfaces

### Authentication & Database
- `POST /api/v1/auth/register` â€” Citizen registration with encrypted password storage.
- `POST /api/v1/auth/login` â€” JWT authentication and session token issuance.
- `POST /api/v1/auth/token` â€” OAuth2 form-compatible token route for Swagger UI authorization.
- `GET /api/v1/auth/me` â€” Validates Bearer JWT token and returns the authenticated citizen profile.
- `GET /init-db` â€” PostgreSQL database schema and table initialization.

### Spatial Radar & Dispatch
- `GET /map` â€” Interactive Chittagong high-alert polygon heatmap and incident pinboard.
- `GET /simulator` â€” Multi-client WebSocket proximity SOS alarm simulator.
- `GET /api/v1/safety/evaluate-location` â€” Evaluates real-time danger scores based on GPS coordinates and time.
- `POST /api/v1/incidents/report` â€” Submits crowdsourced incidents tagged with PostGIS Point geometry.
- `GET /api/v1/incidents/recent` â€” Retrieves recent incidents with extracted latitude/longitude coordinates.
- `POST /api/v1/sos/trigger` â€” Broadcasts panic alerts to active responders within radius.
- `WS /ws/safety-stream/{user_id}` â€” Streams live GPS coordinates and receives proximity SOS siren payloads.

---

## ðŸ› ï¸ Local Setup & Testing

```bash
git clone [https://github.com/irtazirfan08-source/CTG_Shield_Spatial_Engine.git](https://github.com/irtazirfan08-source/CTG_Shield_Spatial_Engine.git)
cd CTG_Shield_Spatial_Engine
pip install -r requirements.txt
pytest tests/ -v
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```


---

## 🐳 Docker Compose Stack (PostGIS + Redis)

Spin up the FastAPI gateway alongside PostgreSQL 16 + PostGIS and Redis locally in one command:

```bash
docker compose up --build -d
curl http://localhost:8000/health
```

### CLI Proximity SOS Load Simulator

```bash
python simulate_sos_broadcast.py --api-url http://127.0.0.1:8000 --responders 5 --radius 2500
```
