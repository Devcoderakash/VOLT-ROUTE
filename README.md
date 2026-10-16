# VoltRoute — Smart EV Charging Decision Engine ⚡

[![Live Web Application](https://img.shields.io/badge/Live%20Deploy-ev--smart--charging.vercel.app-16a34a?style=for-the-badge&logo=vercel)](https://ev-smart-charging.vercel.app)
[![FastAPI Backend](https://img.shields.io/badge/Backend-FastAPI%20%7C%20Python%203.14-009688?style=for-the-badge&logo=fastapi)](https://fastapi.tiangolo.com)
[![React Frontend](https://img.shields.io/badge/Frontend-React%2019%20%7C%20Tailwind-38bdf8?style=for-the-badge&logo=react)](https://react.dev)

> **Live Deployment:** [https://ev-smart-charging.vercel.app](https://ev-smart-charging.vercel.app)

VoltRoute is an intelligent EV charging navigation and slot allocation platform designed to eliminate range anxiety and charger contention in urban transit networks. The system blends real-time vehicle battery telemetry, station queue states, charger hardware speeds, and real-world range calculations with LLM-backed decision rationale (Groq / Llama 3.3) to recommend the single most optimal charging bay for any driver.

---

## 1. Problem & Core Mission

Electric vehicle adoption frequently encounters three bottlenecks:
1. **Range Uncertainty & Phantom Range**: Recommendations that fail to calculate whether an EV can physically reach a charger given its remaining state-of-charge (SoC) and certified vehicle range.
2. **Queue Blindness**: Drivers arriving at occupied stations only to face prolonged wait times or non-functional slow chargers.
3. **Emergency Panic**: Under critical battery conditions (<15%), generic navigation apps suggest distant chargers rather than prioritizing the nearest station with active DC fast-charging bays.

**VoltRoute solves this** with an algorithmic decision engine that filters reachable stations, weights travel time + predicted queue delay + replenishment duration, activates automatic emergency routing under 15% battery, and enables simulated instant slot reservations.

---

## 2. Key Features

- **Dynamic Range & Reachability Calculation**: Uses the Haversine distance model and real EV battery ratings (Tata Nexon EV Max, Tiago EV, Mahindra XUV400, Hyundai Kona, MG ZS EV, Kia EV6, BYD Atto 3, Ather 450X, Ola S1 Pro, BMW i4, or custom specs) to tag reachable vs out-of-range stations.
- **Smart Scoring Formula**: Computes a balanced multi-factor score (0–100) combining distance, road travel duration, predicted wait times, station charging kW rates, and fast charger availability.
- **Critical Low-Battery Emergency Mode**: Automatically engages when battery drops below 15%, switching routing priority to the nearest reachable DC fast charger with visual alert cues.
- **LLM-Powered Recommendation Explanations**: Uses Groq (`llama-3.3-70b-versatile`) to generate concise, human-friendly natural language justifications for why a specific station was selected, with a graceful heuristic fallback.
- **Simulated Bay Reservation & WhatsApp Confirmation**: Reserve a charging bay with departure estimation and instant sharing of booking details.
- **Interactive Map & Live Telemetry**: Leaflet map integration centered on Bengaluru with visual color-coded markers (available, low-battery emergency, and top match gold ring).
- **Network Charging Pattern Analytics**: Built-in visual analytics dashboard parsing 1,300+ historical charging sessions (`ev_charging_patterns.csv`) to show time-of-day demand spikes, charger type shares, and average power throughput.

---

## 3. Technology Stack

### Frontend
- **Framework**: React 19 Single Page Application
- **Routing**: React Router DOM v7
- **Styling**: Tailwind CSS with custom Design Tokens & Lucide React icons
- **Motion & Transitions**: Framer Motion
- **Map Visualizations**: Leaflet & React-Leaflet
- **Data Charts**: Recharts
- **UI Primitives**: Radix UI (Dialog, Select, Slider, Switch, Label)
- **Notification Feedback**: Sonner

### Backend
- **Framework**: FastAPI (Python 3.14)
- **Server Runtime**: Uvicorn ASGI server
- **Validation**: Pydantic v2 schemas
- **AI / LLM Integration**: Groq Python SDK (`AsyncGroq`)
- **Data Processing**: Standard library `csv`, `math`, `collections.defaultdict`

---

## 4. Project Structure

```
VOLT-ROUTE/
├── backend/
│   ├── data/
│   │   └── ev_charging_patterns.csv   # Historical charging session dataset
│   ├── .env                           # Backend environment variables
│   ├── requirements.txt               # Python package dependencies
│   └── server.py                      # FastAPI engine, scoring algorithm, and REST API
├── frontend/
│   ├── public/
│   │   ├── index.html                 # HTML entry point with metadata
│   │   └── favicon.ico
│   ├── src/
│   │   ├── components/
│   │   │   ├── ui/                    # Accessible UI primitives (button, dialog, slider, etc.)
│   │   │   ├── AnalyticsWidget.js     # Fleet analytics Recharts widget
│   │   │   ├── BookingDialog.js       # Slot booking modal & confirmation
│   │   │   ├── InputPanel.js          # Vehicle, battery, SoC, and origin controls
│   │   │   ├── Navbar.js              # Header navigation bar
│   │   │   ├── SlotPulse.js           # Live countdown & slot pulse indicator
│   │   │   ├── StationCard.js         # Station summary cards
│   │   │   ├── StationDetail.js       # Station deep-dive drawer
│   │   │   ├── StationMap.js          # Leaflet interactive map
│   │   │   └── TimeBreakdown.js       # Travel vs wait vs charging duration bar
│   │   ├── context/
│   │   │   └── EVContext.js           # Global vehicle & journey state
│   │   ├── data/
│   │   │   └── vehicles.js            # EV presets & battery capacities
│   │   ├── lib/
│   │   │   └── api.js                 # Axios API client wrapper
│   │   ├── pages/
│   │   │   ├── BookingStatus.js       # Confirmed reservations ledger
│   │   │   ├── Dashboard.js           # Decision engine & station map workspace
│   │   │   └── Home.js                # Editorial landing page & vehicle selector
│   │   ├── App.js                     # Routes & layout shell
│   │   ├── index.css                  # Typography, Tailwind layers, Leaflet overrides
│   │   └── index.js                   # React root mount
│   ├── .env                           # Frontend environment variables
│   ├── package.json                   # Dependencies and scripts
│   └── tailwind.config.js             # Tailwind design system configuration
└── README.md                          # Project documentation
```

---

## 5. Prerequisites & Local Installation

### Prerequisites
- **Node.js**: v18+ (tested on Node v26)
- **npm**: v9+ (or Yarn / pnpm)
- **Python**: 3.10+ (tested on Python 3.14)

### 1. Backend Setup

```bash
cd backend

# Create and activate Python virtual environment
python3 -m venv venv
source venv/bin/activate    # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Configure environment variables
# Copy or create backend/.env:
cat <<EOF > .env
PORT=8000
CORS_ORIGINS=http://localhost:3000,http://localhost:3005,http://127.0.0.1:3000,http://127.0.0.1:3005,*
GROQ_MODEL=llama-3.3-70b-versatile
# GROQ_API_KEY=your_groq_api_key_here (optional, heuristic fallback active if empty)
EOF

# Start backend server
uvicorn server:app --host 127.0.0.1 --port 8000 --reload
# or simply: python server.py
```

The backend API will be live at `http://127.0.0.1:8000/api/` and Swagger docs at `http://127.0.0.1:8000/docs`.

### 2. Frontend Setup

```bash
cd frontend

# Install dependencies
npm install --legacy-peer-deps

# Configure environment variables
# Copy or create frontend/.env:
cat <<EOF > .env
PORT=3005
BROWSER=none
REACT_APP_BACKEND_URL=http://localhost:8000
DISABLE_ESLINT_PLUGIN=true
ESLINT_NO_DEV_ERRORS=true
EOF

# Start React dev server
npm start
```

The web application will open at `http://localhost:3005`.

---

## 6. Available API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/` | Health check & station catalog count |
| `GET` | `/api/stations` | Query stations enriched with travel distance, queue times, and ratings |
| `POST` | `/api/recommend` | Main decision engine: scores stations according to SoC, range, and emergency state |
| `POST` | `/api/explain` | Natural language explanation via Groq LLM (or heuristic engine fallback) |
| `POST` | `/api/book-slot` | Reserve a charging slot and allocate bay |
| `GET` | `/api/bookings` | List session reservations |
| `DELETE` | `/api/bookings/{id}` | Cancel reservation |
| `GET` | `/api/analytics` | Aggregate fleet charging patterns from historical session data |

---

## 7. Scoring Algorithm

The decision engine calculates an objective station score:

$$\text{Score} = \max\left(0, 100 - \text{Penalty}\right)$$

### Normal Mode:
$$\text{Penalty} = 1.5 \cdot d + 0.4 \cdot T_{\text{travel}} + 0.8 \cdot T_{\text{wait}} + 0.2 \cdot T_{\text{charge}} + P_{\text{avail}} + P_{\text{urgency}} - B_{\text{fast}} - 0.1 \cdot R_{\text{kW}}$$

### Emergency Mode (Battery < 15%):
$$\text{Penalty} = 3.0 \cdot d + 0.6 \cdot T_{\text{travel}} + P_{\text{avail}} + 1.5 \cdot P_{\text{urgency}} - B_{\text{fast}} - 0.15 \cdot R_{\text{kW}}$$

Where:
- $d$: Haversine distance in kilometers
- $T_{\text{travel}}$: Estimated driving duration in minutes
- $T_{\text{wait}}$: Predicted queue time (0 min if slots available)
- $T_{\text{charge}}$: Replenishment time for required energy
- $B_{\text{fast}}$: Fast-charger bonus (-10)
- $P_{\text{avail}}$: Unavailability penalty (+15 if 0 bays open)
- $P_{\text{urgency}}$: Urgency factor scaling with remaining battery depth
- If distance exceeds remaining vehicle range: +500 unreachable penalty

---

## 8. Deployment

- **Production Frontend**: Deployed on Vercel at [https://ev-smart-charging.vercel.app](https://ev-smart-charging.vercel.app)
- **Production Backend**: Configured for ASGI containers (e.g. Render, Railway, AWS ECS, GCP Cloud Run) via Uvicorn.

---

## 9. License

Developed for the smart mobility community. Released under the MIT License.