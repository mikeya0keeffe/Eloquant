# Eloquent AI

## Overview
This repository runs a Dockerized FastAPI backend and Next.js frontend for a JWT-authenticated, multi-session support chatbot with RAG over a Pinecone knowledge index.

Core flow:
- User logs in and receives a JWT from `POST /login/`.
- Frontend creates/selects chat sessions (`/sessions`, `/sessions/me/select`) using an `httpOnly` `session_id` cookie.
- `POST /chat` stores user messages, retrieves KB context from Pinecone, generates grounded answers, stores assistant messages, and returns sources.
- When no strong KB match is found, the backend returns a grounded helpful fallback with related sources.

## Tech Stack
- Backend: FastAPI, SQLAlchemy, PostgreSQL
- Frontend: Next.js 14 (App Router), TypeScript, MUI
- RAG: OpenAI embeddings + OpenAI chat model + Pinecone vector search
- Infra: Docker Compose

## Current API Surface
Active backend endpoints:
- `POST /login/`
- `GET /customers/` (JWT protected)
- `POST /sessions`
- `GET /sessions/me/messages`
- `GET /sessions/me`
- `POST /sessions/me/select`
- `DELETE /sessions/{session_id}`
- `POST /chat`

Removed from codebase:
- Products APIs and related service/repository/model code
- Orders APIs and related service/repository/model code

## Environment
Create `.env` in repo root:

```env
# App
APP_PORT=8000
APP_HOST=0.0.0.0

# Postgres bootstrap
APP_POSTGRES_USER=appuser
APP_POSTGRES_PASSWORD=dbpassword
APP_POSTGRES_DB=store
POSTGRES_PASSWORD=dbadminpassword
POSTGRES_MASTER=postgres

# DB connection used by backend
DATABASE_URL=postgresql+asyncpg://appuser:dbpassword@db:5432/store

# Auth
SECRET_KEY=replace_me
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30

# RAG / AI
OPENAI_API_KEY=replace_me
OPENAI_EMBEDDING_MODEL=text-embedding-3-small
OPENAI_CHAT_MODEL=gpt-4o-mini
PINECONE_API_KEY=replace_me
PINECONE_HOST=replace_me
PINECONE_INDEX=knowledge-base
RAG_MIN_SCORE=0.6
```

Notes:
- `PINECONE_HOST` should be the exact endpoint URL provided by your challenge PDF.
- For the challenge index, embeddings must be 1536-dim (`text-embedding-3-small`).
- If OpenAI billing/quota is not enabled, calls can fail with `429 insufficient_quota`.

## Run Locally
```bash
docker compose up --build
```

URLs:
- Frontend: `http://localhost:3000`
- Login: `http://localhost:3000/login`
- Chat: `http://localhost:3000/chat`
- History: `http://localhost:3000/history`
- FastAPI: `http://localhost:8000`
- Swagger: `http://localhost:8000/docs`

## Login Accounts
Seeded by `server/db/init.sh`:
- `alice / alicepass`
- `bob / bobpass`
- `carol / carolpass`
- `david / davidpass`
- `john / johnpass`
- `eve / evepass`

## Knowledge Ingestion
Knowledge source file:
- `docs/knowledge_base.md`

Run ingestion inside Docker:
```bash
docker compose run --rm web python server/scripts/ingest_knowledge.py --path docs/knowledge_base.md
```

Important:
- Re-run ingestion after changing KB content.
- Re-run ingestion after changing embedding model/provider so vectors stay in the same embedding space.

## How Chat RAG Works
1. `POST /chat` stores the user message in the selected session.
2. Backend embeds the query with OpenAI embeddings.
3. Backend queries Pinecone (`top_k=5`).
4. Matches are score-filtered by `RAG_MIN_SCORE`, sorted desc, and capped to top 3 for context.
5. If strong matches exist:
- Backend calls OpenAI chat model with strict instruction to answer only from provided context.
- Response returns `reply` and `sources`.
6. If strong matches do not exist:
- Backend does not use general-world answering.
- Returns grounded helpful fallback text, related sources (up to 3), and `fallback_type="no_strong_match"`.

## Frontend Behavior
- Uses Next API proxy (`/api/*`) so browser talks to same-origin and avoids CORS/cookie issues.
- Stores JWT in browser storage for bearer-auth requests.
- Uses `credentials: include` for session cookie flows.
- On fallback responses, chat UI shows related-source context and suggestion buttons; clicking a suggestion sends it as a new message.

## Database Init and Reset
`server/db/init.sh` now initializes:
- `customers`

Chat tables are created by SQLAlchemy on app startup:
- `chat_sessions`
- `chat_messages`

If you need a full DB re-init from scratch:
```bash
docker compose down -v
docker compose up --build
```

## Testing
Backend tests:
```bash
docker compose run --rm web pytest
```

Test suite is network-safe using mocks for OpenAI and Pinecone integration points.

## Troubleshooting
- If login fails with 401, confirm seeded users exist and DB was initialized.
- If chat always falls back, verify:
  - ingestion was run after KB updates,
  - Pinecone host/index/api key are correct,
  - `RAG_MIN_SCORE` is not too high.
- If ingestion fails with module errors, run it from repo root inside container as shown above.

## AWS Deployment Strategy (ECS Fargate + Terraform)

### Architecture
- Deploy in a multi-AZ VPC (public + private subnets).
- Use CloudFront as the edge entrypoint.
- Use S3 for static frontend assets.
- Use API Gateway for `/api/*` routing, throttling, and auth controls.
- Run backend/frontend containers on ECS Fargate behind an ALB.
- Use RDS PostgreSQL for persistence.
- Use Secrets Manager/SSM for sensitive configuration.

### Request Flow
1. Client -> CloudFront.
2. CloudFront routes static paths to S3.
3. CloudFront routes API paths to API Gateway.
4. API Gateway integrates with ALB -> ECS Fargate backend.
5. Backend connects to RDS, Pinecone, and OpenAI.

### Terraform Layout
- `infra/modules/network`: VPC, subnets, routes, NAT.
- `infra/modules/compute`: ECS cluster, task defs, services, autoscaling.
- `infra/modules/data`: RDS, backups, parameter groups.
- `infra/modules/edge`: S3, CloudFront, ACM, Route53.
- `infra/modules/api`: API Gateway, custom domain, stages.
- `infra/envs/dev|staging|prod`: environment-specific variables and state.

### Environment Configuration
- Keep non-sensitive config as ECS environment variables.
- Store secrets in AWS Secrets Manager or SSM Parameter Store:
  - `OPENAI_API_KEY`, `PINECONE_API_KEY`, `SECRET_KEY`, DB credentials.
- Inject secrets into ECS task definitions using `secrets`, not plaintext `environment`.
- Separate Terraform state per environment.

### Scalability and Elasticity
- Enable ECS Service Auto Scaling on CPU, memory, and request count.
- Configure API Gateway throttling and usage plans.
- Use CloudFront caching/compression for static and cacheable responses.
- Run at least 2 tasks across AZs for HA.
- Enable RDS Multi-AZ and automated backups.
- Add CloudWatch alarms for latency, 5xx, task restarts, and DB utilization.

