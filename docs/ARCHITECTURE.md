# Architecture & Decision Engine Specification — VoltRoute

This document details the architectural layout, data flow, scoring mechanics, and component hierarchy of the **VoltRoute** Smart EV Charging Decision Engine.

## 1. System Architecture Overview

```
+------------------------------------------------------------------------+
|                          Client (Browser)                              |
|   React 19 SPA · Leaflet Map · Tailwind CSS · Recharts · Radix UI      |
+-----------------------------------+------------------------------------+
                                    |
                                    | REST / JSON
                                    v
+-----------------------------------+------------------------------------+
|                         FastAPI Backend                                |
|   Python 3.14 · Uvicorn · Pydantic v2 Models · In-Memory Allocations    |
+------------------+-------------------------------+---------------------+
                   |                               |
                   v                               v
    +--------------+-------------+   +-------------+---------------+
    |   Decision Engine & Score  |   |    Groq LLM Service         |
    |   Haversine Distance Model |   |    llama-3.3-70b-versatile  |
    |   Queue Wait Predictor     |   |    Natural Language Advisor |
    +----------------------------+   +-----------------------------+
```

## 2. Decision Engine Workflow

1. **Telemetry Input**:
   - The driver enters or detects: Current SoC (0-100%), required charge (kWh), user GPS coordinates $(lat, lng)$, and vehicle model (rated range $R_{km}$).
2. **Dynamic Range Filtering**:
   - Calculate current reachable range:
     $$Range_{remaining} = \left(\frac{SoC}{100}\right) \times R_{km}$$
   - Any station where $Distance_{km} > Range_{remaining}$ receives a prohibitive penalty (+500 score deficit) and is tagged as unreachable.
3. **Emergency State Detection**:
   - If $SoC < 15\%$, Emergency Mode is triggered.
   - Urgency multiplier increases by $1.5\times$.
   - Proximity to DC fast-charging units becomes the primary sort key.
4. **Ranking & Multi-Factor Scoring**:
   - Evaluates road travel time, bay availability, queuing likelihood, and charging speed.
5. **AI Justification**:
   - Passes top recommendation context to Groq's Llama 3.3 model for conversational, driver-friendly rationale. Falls back transparently to engine heuristics if no API key is provided.
6. **Slot Allocation**:
   - Automatically computes expected start and departure timestamps, ensuring bay allocations do not exceed total available hardware capacity.

## 3. Data Schema & Persistence

- **Stations**: Ephemerally seeded with deterministic coordinates across major Bangalore transit corridors (Whitefield, Koramangala, Indiranagar, Electronic City, MG Road, Hebbal, etc.).
- **Bookings**: In-memory session reservation registry supporting creation, querying, and cancellation.
- **Analytics**: Pre-computed aggregates from `backend/data/ev_charging_patterns.csv` loaded lazily into backend cache upon first request.
