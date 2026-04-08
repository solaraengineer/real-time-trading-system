# CRYPTICAL

A real-time cryptocurrency trading simulator built with Django, WebSockets, and Redis. Trade BTC, ETH, and SOL with live price feeds from Binance.

## Architecture

```
Browser (HTML/JS/WebSocket)
    |
    v
Django + Channels (uvicorn ASGI)
    |
    +-- REST API (JWT auth, CSRF protected)
    +-- WebSocket /ws/prices/ (real-time price broadcast)
    |
    v
PostgreSQL (users, wallets, assets, transactions)
Redis (live price storage + Channels layer)
    ^
    |
Binance WebSocket Feed (BTC/ETH/SOL trade streams)
```

## Features

- Real-time price ticker via Binance WebSocket
- 10-second OHLC candlestick charts with EMA 12/26 indicators
- Simulated trading with $10,000 starting balance
- Portfolio dashboard with allocation breakdown
- Transaction history with CSV export and invoice generation
- JWT cookie-based authentication
- Atomic database transactions to prevent double-spending
- Price verification with tolerance (0.1%) and quote expiry (3s)

## Tech Stack

- **Backend**: Django 5+, Django Channels, uvicorn
- **Database**: PostgreSQL (via dj-database-url)
- **Cache/PubSub**: Redis (price storage + Channels layer)
- **Auth**: PyJWT (httponly cookie)
- **Price Feed**: Binance WebSocket API
- **Frontend**: Vanilla HTML/CSS/JS (no framework)

## Project Structure

```
.
├── manage.py
├── requirements.txt
├── docker-compose.yml
├── .env
├── settings/
│   ├── __init__.py
│   ├── settings.py
│   ├── urls.py
│   ├── asgi.py
│   └── wsgi.py
└── logic/
    ├── __init__.py
    ├── apps.py
    ├── models.py          # User, Wallet, Asset, Transaction
    ├── views.py           # Buy, sell, wallet, assets, portfolio, transactions API
    ├── auth_views.py      # Login, register, logout, dashboard
    ├── decorators.py      # JWT authentication decorator
    ├── redis_client.py    # Price storage and verification
    ├── binance.py         # Binance WebSocket price consumer
    ├── consumers.py       # Django Channels WebSocket consumer
    ├── routing.py         # WebSocket URL routing
    ├── urls.py
    ├── admin.py
    ├── tests.py
    ├── migrations/
    └── templates/
        ├── index.html     # Main dashboard
        ├── login.html
        └── register.html
```

## Data Models

- **User** - extends Django AbstractUser
- **Wallet** - one-to-one with User, stores USD balance (default $10,000)
- **Asset** - user's crypto holdings (BTC, ETH, SOL), unique per user+coin
- **Transaction** - records all buy/sell operations with price and total

## API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| GET/POST | `/login/` | User login |
| GET/POST | `/register/` | User registration |
| GET | `/logout/` | Clear JWT cookie |
| GET | `/` | Dashboard (requires auth) |
| POST | `/api/buy/` | Execute buy order |
| POST | `/api/sell/` | Execute sell order |
| GET | `/api/wallet/` | Get wallet info |
| GET | `/api/assets/` | Get user holdings |
| GET | `/api/transactions/` | List transactions (paginated) |
| GET | `/api/transactions/export/` | Export CSV |
| GET | `/api/transactions/<id>/` | Transaction invoice detail |
| GET | `/api/portfolio/` | Portfolio summary |
| WS | `/ws/prices/` | Real-time price stream |

## Setup

### With Docker

```bash
cp .env.example .env   # edit with your database credentials
docker-compose up --build
```

The app will be available at `http://localhost:8000`.

### Without Docker

Prerequisites: Python 3.11+, PostgreSQL, Redis

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Create a `.env` file:

```
DATABASE_URL=postgresql://user:password@localhost:5432/cryptical
REDIS_URL=redis://127.0.0.1:6379
SECRET_KEY=your-secret-key
JWT_SECRET=your-jwt-secret
```

Run migrations and start the server:

```bash
python manage.py migrate
python -m uvicorn settings.asgi:application --host 0.0.0.0 --port 8000 --reload
```

### First Use

1. Open `http://localhost:8000`
2. Register a new account
3. You start with $10,000 USD
4. Buy/sell BTC, ETH, or SOL at live Binance prices

## Trading Flow

1. Prices stream in real-time from Binance via WebSocket
2. User opens trade modal, gets a price quote locked for 3 seconds
3. On buy: server verifies the quoted price matches Redis within 0.1% tolerance
4. Atomic transaction: deducts USD, creates/updates asset, records transaction
5. On sell: server fetches latest price from Redis, verifies holdings, executes trade
6. All balances and charts update in real-time
