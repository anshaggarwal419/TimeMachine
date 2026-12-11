
# TimeMachine
### API Time-Travel Debugger & Fault Injection Platform

![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)
![JavaScript](https://img.shields.io/badge/JavaScript-F7DF1E?logo=javascript&logoColor=black)
![Tests](https://img.shields.io/badge/Tests-18_Passed-brightgreen)

## Overview

TimeMachine is an API debugging and fault injection platform
that enables developers to record, replay, inspect and compare
historical HTTP requests.

It acts as a reverse proxy between a client and a backend
application, capturing API traffic and storing request-response
data for subsequent analysis.

The platform provides an interactive dashboard for debugging
API failures, analyzing latency, injecting controlled faults
and reproducing multi-request workflows.


## Screenshots

### Dashboard and Performance Analytics

![Dashboard](screenshots/dashboard.png)

### Time-Travel Replay and Response Comparison

![Replay Inspector](screenshots/replay.png)

### Fault Injection Lab

![Fault Injection](screenshots/fault-injection.png)

### Session Replay

![Session Replay](screenshots/session-replay.png)

### Automated Testing

![Test Results](screenshots/tests.png)

## Problem Statement

Modern backend applications can experience intermittent API
failures that are difficult to reproduce.

Traditional logs may not provide a convenient mechanism
to re-execute historical requests and compare their responses.

TimeMachine addresses this problem through historical request
replay, structural response comparison and controlled
fault simulation.

## Key Features

### API Recording
- Reverse proxy-based traffic interception.
- Capture HTTP methods, paths, query parameters and bodies.
- Record response status codes and latency.
- Persistent storage using SQLite.

### Time-Travel Replay
- Re-execute previously recorded API requests.
- Compare original and replayed responses.
- Detect changes in HTTP status and response content.
- Store individual replay reports persistently.

### JSON Difference Engine
- Recursive comparison of nested JSON structures.
- Detect added, removed and modified fields.
- Identify changes using JSON Pointer-style paths.
- Compare arrays by index.

### Fault Injection
- Simulate HTTP 500 Internal Server Errors.
- Simulate HTTP 503 Service Unavailable errors.
- Introduce artificial latency.
- Simulate HTTP 504 Gateway Timeouts.
- Override API responses with custom JSON.

### Session Replay
- Execute up to 20 historical requests sequentially.
- Preserve user-defined execution order.
- Stop execution on the first failure.
- Generate detailed session reports.
- Export reports as JSON files.

### Performance Analytics
- Average request latency.
- P50, P95 and P99 latency percentiles.
- Maximum latency.
- Request success rate and failure statistics.
- Automatic dashboard refresh every five seconds.

### Reliability and Security
- SQLite Write-Ahead Logging (WAL).
- Database busy timeout.
- Parameterized SQL queries.
- 64 KiB proxy request body limit.
- HTTP cache-control and content-type security headers.
- 18 automated tests covering core backend functionality.

## System Architecture

```mermaid
flowchart TD
    A[Client / Dashboard] --> B[FastAPI Gateway]

    B --> C[Fault Injection Engine]
    C --> D[Demo Backend]
    D --> B

    C -->|Injected Response| B

    B --> E[Request Recording Engine]
    E --> F[(SQLite Database)]

    A --> G[Replay Engine]
    F --> G
    G --> D

    G --> H[JSON Difference Engine]
    H --> F
    H --> A

    A --> I[Session Replay Engine]
    I --> G
```

## Technology Stack

| Component | Technology |
|---|---|
| Backend | Python, FastAPI |
| HTTP Client | HTTPX |
| Database | SQLite |
| Frontend | HTML, CSS, JavaScript |
| API Server | Uvicorn |
| Data Validation | Pydantic |
| Testing | Pytest, FastAPI TestClient |
| Version Control | Git, GitHub |

## Project Structure

```text
TimeMachine/
|
|-- backend/
|   |-- main.py
|   |-- database.py
|   |-- replay.py
|   |-- response_diff.py
|   |-- fault_engine.py
|   |-- session.py
|
|-- demo_app/
|   |-- main.py
|
|-- frontend/
|   |-- index.html
|   |-- style.css
|   |-- script.js
|
|-- tests/
|   |-- test_timemachine.py
|
|-- requirements.txt
|-- .gitignore
|-- README.md
```

## Installation and Setup

### 1. Create a virtual environment

```powershell
python -m venv venv
```

### 2. Activate the virtual environment

Windows PowerShell:

```powershell
.\venv\Scripts\Activate.ps1
```

Linux/macOS:

```bash
source venv/bin/activate
```

### 3. Install dependencies

```bash
python -m pip install -r requirements.txt
```

### 4. Start the demo backend

```bash
python -m uvicorn demo_app.main:app --reload --port 8001
```

### 5. Start the TimeMachine gateway

Open another terminal, activate the virtual environment,
and execute:

```bash
python -m uvicorn backend.main:app --reload --port 8000
```

### 6. Open the dashboard

http://127.0.0.1:8000/dashboard/

## API Documentation

Swagger UI:

http://127.0.0.1:8000/docs

| Method | Endpoint | Description |
|---|---|---|
| GET | / | Gateway health check |
| Various | /proxy/{path} | Forward and record requests |
| GET | /history | Retrieve recent request history |
| GET | /history/{id} | Retrieve request details |
| POST | /replay/{id} | Replay a historical request |
| GET | /replays | Retrieve saved replay reports |
| PUT | /faults | Configure a fault |
| GET | /faults | Retrieve active faults |
| DELETE | /faults | Clear fault configurations |
| POST | /sessions/replay | Replay a sequence of requests |

## Example Workflow

1. Generate a successful product API request.
2. Configure an HTTP 500 fault for the products endpoint.
3. Generate another request and record the failure.
4. Clear the fault configuration.
5. Replay the previously failed request.
6. Compare the original and replayed responses.
7. Inspect structural JSON differences.
8. Review the persistent replay report.

## Automated Testing

Execute all tests:

```bash
python -m pytest -v
```

Latest local test result:

```text
18 passed
```

The automated test suite covers request recording, database
operations, replay, fault injection, JSON comparison,
session execution, input validation and security headers.

Tests use isolated temporary databases and an in-process
demo application.

## Engineering Concepts Demonstrated

- Reverse Proxy Architecture
- REST API Design
- Asynchronous Programming
- Recursive Data Structures
- Fault Injection Testing
- Database Persistence
- SQL Injection Prevention
- API Observability
- Latency Percentile Analysis
- Automated Software Testing

## Current Limitations

- Designed for local development with simulated API traffic.
- No authentication or multi-user access control.
- Request and response bodies are stored without redaction.
- Dashboard analytics cover the latest 100 recorded requests.
- Individual replay history displays the latest 20 reports.
- Fault configurations are stored in memory.
- Replay executes requests against the current backend state.
- Session replay does not restore historical database state
  or automatically chain response values.
- Replay bypasses active fault injection rules.

## Future Improvements

- Authentication and role-based access control.
- Sensitive-data redaction.
- WebSocket-based dashboard updates.
- Configurable upstream services.
- Persistent fault configurations.
- Docker-based deployment.
- CI/CD integration.

## Author

Ansh Aggarwal

B.Tech | Electronics and Communication Engineering
