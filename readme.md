# ELoquent AI README

## Overview

This project is a FastAPI application for managing customers, products, and orders. The backend is implemented using asynchronous APIs with PostgreSQL as the database. I have implemented an extra customers get api for ease of access to customer details.

## Prerequisites

1. **Docker**: Install Docker by following the instructions on the [Docker Hub website](https://www.docker.com/get-started).
2. **Docker Compose**: Docker Compose is included with Docker Desktop.

## Installation

1. **Clone the repository**:
    ```
    git clone git@github.com:mikeya0keeffe/Opply.git
    cd Opply
    ```

2. **Set up environment variables**:
    Create a `.env` file in the root directory and add the following environment variables:
    ```
    # APP INFO
    APP_PORT=8000
    APP_HOST=0.0.0.0

    # DB CREDENTIALS
    APP_POSTGRES_USER=appuser
    APP_POSTGRES_PASSWORD=dbpassword
    APP_POSTGRES_VOLUME=db
    APP_POSTGRES_DB=store
    POSTGRES_PASSWORD=dbadminpassword
    POSTGRES_MASTER=postgres
    POSTGRES_HOST=db
    POSTGRES_PORT=5432
    POSTGRES_TABLE=customers
    POSTGRES_VOLUME=db

    DATABASE_URL=postgresql+asyncpg://appuser:dbpassword@db:5432/store

    # AUTH
    SECRET_KEY = "09d25e094faa6ca2556c818166b7a9563b93f7099f6f0f4caa6cf63b88e8d3e7"
    ALGORITHM = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES = 30

    # RAG / AI
    OPENAI_API_KEY=replace_me
    OPENAI_EMBEDDING_MODEL=text-embedding-3-small
    OPENAI_CHAT_MODEL=gpt-4o-mini
    EMBEDDING_PROVIDER=openai
    PINECONE_API_KEY=replace_me
    PINECONE_HOST=replace_me
    PINECONE_INDEX=knowledge-base
    PINECONE_CLOUD=aws
    PINECONE_REGION=us-east-1
    RAG_MIN_SCORE=0.6
    ```

## Usage

### Build and start the Docker containers:

1. **Build and run the application**:
    ```
    docker compose up --build
    ```

2. **Stop the application**:
    ```
    docker compose down
    ```

### Access the app

- Frontend login page: `http://localhost:3000/login`
- Frontend chat UI: `http://localhost:3000/chat` (root `/` redirects to `/chat`)
- Frontend history page: `http://localhost:3000/history`
- FastAPI backend: `http://localhost:8000`
- FastAPI Swagger docs: `http://localhost:8000/docs`

### Chat flow

- Chat endpoints now require a JWT bearer token (same auth mechanism as other protected APIs).
- The `/login` page calls `POST /login` and stores the returned access token locally.
- After login, the frontend creates a session by calling `POST /sessions` and receives an `httpOnly` cookie.
- Message history is loaded from `GET /sessions/me/messages`.
- New messages are sent to `POST /chat` with `{ "message": "<text>" }`.
- Session history is loaded from `GET /sessions/me` and includes session datetime plus first user message.
- You can resume a previous session via `POST /sessions/me/select` (sets `session_id` cookie).
- You can delete a session and all its messages via `DELETE /sessions/{session_id}`.
- If a call returns `401`, the frontend creates a new session and retries once.
- `POST /chat` now uses RAG retrieval from Pinecone and returns `reply` plus `sources`.

### RAG ingestion

1. Ensure `OPENAI_API_KEY`, `PINECONE_API_KEY`, and `PINECONE_HOST` are set.
   Use `PINECONE_HOST` as the endpoint URL provided in the challenge PDF.
2. Run ingestion:
   ```
   python scripts/ingest_knowledge.py --path docs/knowledge_base.md
   ```
3. This indexes markdown knowledge chunks into Pinecone with metadata used at chat time.
4. If you change embedding model/provider, you MUST re-run ingestion.

### RAG request flow

- Ingest: `scripts/ingest_knowledge.py` embeds and upserts knowledge chunks.
- Retrieve: `/chat` embeds the user query and fetches top Pinecone matches.
- Answer: the LLM gets strict instruction to answer only from retrieved context.
- Grounding: if retrieval is empty/low-score, response is `I can’t find that in the help centre articles I have. If you tell me what you’re trying to do, I can suggest where to look.`

### How To Demo

- `How do I reset my password?`
- `Does AcmeCloud support SMS authentication for 2FA?`
- `What are the API rate limits for Pro tier?`

### Embedding requirements

- For the challenge Pinecone index, embeddings must be OpenAI `text-embedding-3-small` (1536 dimensions).
- If dimension does not match, backend raises:
  `Challenge Pinecone index requires 1536-dim embeddings; use text-embedding-3-small.`
- OpenAI billing/quota must be enabled. If not, OpenAI may return `429 insufficient_quota`.

### Frontend/backend connectivity

- The frontend uses Next.js API proxy routes under `/api/*` to forward requests to the FastAPI `web` service.
- Browser calls stay same-origin (`localhost:3000`), which avoids CORS and works cleanly with cookies.
- `NEXT_PUBLIC_API_BASE_URL` is set to `http://localhost:3000/api` in Docker Compose.
- Proxy handlers use `BACKEND_API_BASE_URL=http://web:8000` inside the Docker network.
- Frontend source is bind-mounted in Docker Compose, so edits under `frontend/` hot reload automatically.

### Troubleshooting

- If chat calls fail with `401`, refresh the page to trigger a new session cookie.
- Ensure both ports are free: `3000` for frontend and `8000` for backend.
- If frontend dependencies fail to install during build, rerun `docker compose up --build`.

### Database Management

I recommend using [DBeaver](https://dbeaver.io/) to manage your PostgreSQL database. DBeaver is a free and open-source universal database tool.

### Access the API Documentation

Once the application is running, navigate to the following URL to access the Swagger UI for the FastAPI application:

```
http://localhost:8000/docs
```

Here you can explore the API endpoints and test them out. To log in, use one of the predefined users (e.g., `alice`, `bob`, etc.).

### Predefined Users
You can use the following predefined users to log in:

- **Username**: alice, **Password**: alicepass
- **Username**: bob, **Password**: bobpass
- **Username**: carol, **Password**: carolpass
- **Username**: david, **Password**: davidpass
- **Username**: john, **Password**: johnpass
- **Username**: eve, **Password**: evepass

## Directory Structure

The project is organized as follows:

```
frontend/
├── app/
│   ├── api/[...path]/route.ts
│   ├── chat/page.tsx
│   ├── chat/styles.css
│   ├── globals.css
│   ├── layout.tsx
│   ├── page.tsx
├── lib/
│   ├── api.ts
├── Dockerfile
├── package.json
server/
├── app/
│   ├── __init__.py
│   ├── main.py
│   ├── models.py
│   ├── schemas.py
│   ├── controllers/
│   │   ├── auth_controller.py
│   │   ├── customer_controller.py
│   │   ├── order_controller.py
│   │   ├── product_controller.py
│   ├── services/
│   │   ├── base_service.py
│   │   ├── auth_service.py
│   │   ├── customer_service.py
│   │   ├── order_service.py
│   │   ├── product_service.py
│   ├── repositories/
│   │   ├── base_repository.py
│   │   ├── customer_repository.py
│   │   ├── order_repository.py
│   │   ├── product_repository.py
│   ├── dependencies/
│   │   ├── auth.py
│   ├── connect.py
│   ├── init_db.py
├── Dockerfile
├── docker-compose.yml
```

### Justification for Structure

- **Controllers**: Handle the HTTP requests and responses.
- **Services**: Contain business logic.
- **Repositories**: Handle database interactions.
- **Dependencies**: Handle shared dependencies like authentication.

### Asynchronous APIs

Using asynchronous APIs improves the performance and scalability of the application by allowing it to handle more concurrent requests.

### Database Choice

PostgreSQL is used due to its robustness, scalability, and support for advanced features like JSONB, full-text search, and more.

## Deployment on AWS

1. **Create an ECR repository**:
    ```
    aws ecr create-repository --repository-name opply-task
    ```

2. **Build the Docker image**:
    ```
    docker build -t opply-task .
    ```

3. **Tag the Docker image**:
    ```
    docker tag opply-task:latest <AWS_ACCOUNT_ID>.dkr.ecr.<REGION>.amazonaws.com/opply-task:latest
    ```

4. **Push the Docker image to ECR**:
    ```
    docker push <AWS_ACCOUNT_ID>.dkr.ecr.<REGION>.amazonaws.com/opply-task:latest
    ```

5. **Deploy RDS Instance**
    a. Open the RDS console and create a new PostgreSQL instance.
    b. Configure the instance with the desired settings.
    c. Update the `.env` file with the RDS endpoint and credentials.
    d. Deploy the db using the db/init.sh script 

5. **Create an ECS cluster and task definition**:
    Follow the steps below to create a cluster, task definition, and service on AWS ECS. Ensure you set up autoscaling and an HTTPS certificate using AWS Certificate Manager and Route 53.

    #### Create an ECS Cluster:
    - Go to the [AWS Management Console](https://aws.amazon.com/console/).
    - Navigate to **ECS**, click on **Clusters**, then **Create Cluster**.
    - Select the cluster template (EC2 or Fargate), configure settings, and click **Create**.

    #### Create a Task Definition:
    - In the ECS console, click on **Task Definitions**, then **Create new Task Definition**.
    - Input the variables from the .env file
    - Choose launch type (EC2 or Fargate), add a container with your Docker image, and click **Create**.

    #### Create a Service:
    - In the ECS console, select your cluster, click **Create** in the Services tab.
    - Configure service settings, select the task definition, and click **Create Service**.

    #### Set Up Autoscaling:
    - Enable autoscaling during service creation.
    - Set minimum, desired, and maximum number of tasks.

    #### Set Up an HTTPS Certificate:
    - Go to [AWS Certificate Manager (ACM) console](https://console.aws.amazon.com/acm/home).
    - Request a public certificate for your domain.

    #### Configure Route 53:
    - Go to [Route 53 console](https://console.aws.amazon.com/route53/).
    - Create a hosted zone if needed and create an A record pointing to your load balancer.

    #### Attach the HTTPS Certificate to the Load Balancer:
    - Go to [Elastic Load Balancing console](https://console.aws.amazon.com/ec2/v2/home#LoadBalancers:).
    - Select your load balancer, go to **Listeners**, click **View/edit rules** for the HTTPS listener.
    - Add a new rule to forward traffic to your ECS service and select the ACM certificate.

    Your ECS cluster with autoscaling and an HTTPS certificate should now be set up and running.

## Next Steps if there were more time

- **Testing**: Write unit and integration tests.
- **Migrations**: Add Alembic migrations to manage db changes.
- **Error Handling**: Write classes for common errors and improve API responses.
- **Authorization**: Add permission levels to protect apis like "customers".
- **Logging**: Implement logging.
