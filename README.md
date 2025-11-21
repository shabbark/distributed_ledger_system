# Distributed Payment Ledger System

A production-grade distributed ledger system built with FastAPI, PostgreSQL, Redis, and Celery. Demonstrates financial transaction processing with ACID compliance, idempotency, and automated reconciliation.

## Features

- **Double-Entry Bookkeeping**: Ensures financial integrity through balanced ledger entries
- **Optimistic Locking**: Prevents race conditions in concurrent transactions
- **Idempotency**: Redis-backed middleware prevents duplicate transactions
- **Background Reconciliation**: Automated ledger verification every 60 seconds
- **Async Architecture**: Built on FastAPI for high-performance async operations

## Tech Stack

- **Backend**: FastAPI (Python 3.11+)
- **Database**: PostgreSQL 15
- **Cache/Broker**: Redis 7
- **Task Queue**: Celery
- **Testing**: PyTest
- **Containerization**: Docker & Docker Compose

## Quick Start

### Prerequisites

- Docker Desktop installed and running
- Git

### Installation

1. Clone the repository:
```bash
git clone <your-repo-url>
cd distributed_ledger_system
```

2. Start the services:
```bash
docker-compose up --build -d
```

3. Verify all services are running:
```bash
docker-compose ps
```

### API Documentation

Once running, access the interactive API documentation at:
- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

## Usage

### Create an Account

```bash
curl -X POST http://localhost:8000/accounts \
  -H "Content-Type: application/json" \
  -d '{"initial_balance": 1000.00}'
```

### Transfer Money

```bash
curl -X POST http://localhost:8000/transfer \
  -H "Content-Type: application/json" \
  -H "Idempotency-Key: unique-key-123" \
  -d '{
    "from_account_id": "<sender-uuid>",
    "to_account_id": "<receiver-uuid>",
    "amount": 250.00,
    "reference_id": "txn-001"
  }'
```

## Architecture

### Database Schema

- **accounts**: Stores account balances with version numbers for optimistic locking
- **transactions**: Records transaction metadata
- **ledger_entries**: Double-entry bookkeeping records (DEBIT/CREDIT)

### Key Components

- **Idempotency Middleware**: Caches responses in Redis to prevent duplicate processing
- **Transfer Service**: Implements optimistic locking and double-entry logic
- **Reconciliation Worker**: Celery task that verifies ledger integrity

## Development

### Running Tests

```bash
docker-compose exec web pytest
```

### Viewing Logs

```bash
# All services
docker-compose logs -f

# Specific service
docker-compose logs -f web
docker-compose logs -f worker
```

### Stopping Services

```bash
docker-compose down
```

## Project Structure

```
distributed_ledger_system/
├── app/
│   ├── main.py           # FastAPI application and routes
│   ├── models.py         # SQLAlchemy database models
│   ├── schemas.py        # Pydantic validation schemas
│   ├── services.py       # Business logic
│   ├── database.py       # Database connection
│   ├── idempotency.py    # Idempotency middleware
│   └── worker.py         # Celery worker and tasks
├── tests/
│   ├── conftest.py       # Test fixtures
│   └── test_core.py      # Integration tests
├── docker-compose.yml    # Service orchestration
├── Dockerfile           # Container definition
└── requirements.txt     # Python dependencies
```

## License

MIT License - feel free to use this project for learning or as a portfolio piece.

## Contributing

Contributions are welcome! Please feel free to submit a Pull Request.
