
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import Response, JSONResponse
from fastapi.staticfiles import StaticFiles

from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path

import httpx
import time
import asyncio


# ========================================
# DATABASE IMPORTS
# ========================================

from backend.database import (
    init_db,
    save_request,
    get_all_requests,
    get_request_by_id,
    init_replay_db,
    save_replay,
    get_replay_history
)


# ========================================
# REPLAY ENGINE IMPORTS
# ========================================

from backend.replay import (
    replay_request,
    compare_responses
)


# ========================================
# FAULT ENGINE IMPORTS
# ========================================

from backend.fault_engine import (
    FaultRule,
    set_fault,
    get_fault,
    get_all_faults,
    clear_faults,
    apply_fault
)


# ========================================
# SESSION ENGINE IMPORTS
# ========================================

from backend.session import (
    SessionRequest,
    replay_session
)


# ========================================
# APPLICATION LIFESPAN
# ========================================

@asynccontextmanager
async def lifespan(app):

    await asyncio.to_thread(init_db)

    await asyncio.to_thread(init_replay_db)

    print("Database initialized successfully")

    yield


# ========================================
# FASTAPI APPLICATION
# ========================================

app = FastAPI(
    title="TimeMachine API Gateway",
    description="API Time-Travel Debugger and Fault Injection Platform",
    version="1.0.0",
    lifespan=lifespan
)


# ========================================
# CONFIGURATION
# ========================================

TARGET_URL = "http://127.0.0.1:8001"

MAX_BODY_SIZE = 64 * 1024


# ========================================
# SECURITY MIDDLEWARE
# ========================================

@app.middleware("http")
async def add_cache_protection(request: Request, call_next):

    response = await call_next(request)

    response.headers["Cache-Control"] = "no-store"

    response.headers["X-Content-Type-Options"] = "nosniff"

    return response


# ========================================
# HOME ENDPOINT
# ========================================

@app.get("/")
def home():

    return {
        "message": "TimeMachine is running"
    }


# ========================================
# REVERSE PROXY GATEWAY
# ========================================

@app.api_route(
    "/proxy/{path:path}",
    methods=["GET", "POST", "PUT", "DELETE", "PATCH"]
)
async def proxy(path: str, incoming_request: Request):

    start_time = time.perf_counter()

    timestamp = datetime.now(timezone.utc).isoformat()


    # ====================================
    # REQUEST SIZE LIMITING
    # ====================================

    body_buffer = bytearray()

    async for chunk in incoming_request.stream():

        if len(body_buffer) + len(chunk) > MAX_BODY_SIZE:

            return JSONResponse(
                status_code=413,
                content={
                    "detail": "Request body too large",
                    "max_bytes": MAX_BODY_SIZE
                }
            )

        body_buffer.extend(chunk)

    body = bytes(body_buffer)


    # ====================================
    # PREPARE REQUEST HEADERS
    # ====================================

    headers = {}

    if "content-type" in incoming_request.headers:

        headers["content-type"] = (
            incoming_request.headers["content-type"]
        )


    # ====================================
    # CHECK FAULT INJECTION RULES
    # ====================================

    rule = get_fault("/" + path)

    outgoing = await apply_fault(rule)


    # ====================================
    # FORWARD REQUEST TO DEMO BACKEND
    # ====================================

    if outgoing is None:

        try:

            async with httpx.AsyncClient(
                timeout=10.0
            ) as client:

                response = await client.request(

                    method=incoming_request.method,

                    url=f"{TARGET_URL}/{path}",

                    params=incoming_request.query_params.multi_items(),

                    headers=headers,

                    content=body
                )

            outgoing = Response(

                content=response.content,

                status_code=response.status_code,

                media_type=response.headers.get(
                    "content-type"
                )
            )

        except httpx.TimeoutException:

            outgoing = JSONResponse(
                status_code=504,
                content={
                    "detail": "Backend request timed out"
                }
            )

        except httpx.RequestError:

            outgoing = JSONResponse(
                status_code=502,
                content={
                    "detail": "Backend is unavailable"
                }
            )


    # ====================================
    # ATTACH FAULT INFORMATION
    # ====================================

    if rule is not None:

        outgoing.headers["X-TimeMachine-Fault"] = rule.mode

        print("Fault applied:", rule.mode)


    # ====================================
    # CALCULATE LATENCY
    # ====================================

    latency = (
        time.perf_counter() - start_time
    ) * 1000


    # ====================================
    # PREPARE REQUEST RECORD
    # ====================================

    record = {

        "timestamp": timestamp,

        "method": incoming_request.method,

        "path": "/" + path,

        "query_string":
            incoming_request.url.query,

        "request_content_type":
            incoming_request.headers.get("content-type"),

        "request_body":
            body.decode("utf-8", errors="replace"),

        "response_content_type":
            outgoing.headers.get("content-type"),

        "response_body":
            outgoing.body.decode("utf-8", errors="replace"),

        "status_code":
            outgoing.status_code,

        "latency":
            round(latency, 2)
    }


    # ====================================
    # STORE REQUEST IN SQLITE
    # ====================================

    request_id = await asyncio.to_thread(
        save_request,
        record
    )


    # ====================================
    # TERMINAL LOGGING
    # ====================================

    print("----------------------------------------")

    print("Request ID:", request_id)

    print("Method:", incoming_request.method)

    print("Path:", "/" + path)

    print("Status:", outgoing.status_code)

    print("Latency:", round(latency, 2), "ms")

    print("Request saved successfully")

    print("----------------------------------------")


    # RETURN RESPONSE TO CLIENT

    return outgoing


# ========================================
# GET REQUEST HISTORY
# ========================================

@app.get("/history")
def history():

    return get_all_requests()


# ========================================
# GET INDIVIDUAL REQUEST DETAILS
# ========================================

@app.get("/history/{request_id}")
def request_details(request_id: int):

    record = get_request_by_id(request_id)

    if record is None:

        raise HTTPException(
            status_code=404,
            detail="Request not found"
        )

    return record


# ========================================
# SINGLE REQUEST REPLAY
# ========================================

@app.post("/replay/{request_id}")
async def replay(request_id: int):

    original = await asyncio.to_thread(
        get_request_by_id,
        request_id
    )

    if original is None:

        raise HTTPException(
            status_code=404,
            detail="Request not found"
        )


    # Replay original request

    replayed = await replay_request(
        original,
        TARGET_URL
    )


    # Compare original and replayed responses

    comparison = compare_responses(
        original,
        replayed
    )


    # Generate replay report

    report = {

        "original": original,

        "replayed": replayed,

        "comparison": comparison
    }


    # Save replay report permanently

    replay_id = await asyncio.to_thread(
        save_replay,
        report
    )

    report["replay_id"] = replay_id

    return report


# ========================================
# PERSISTENT REPLAY HISTORY
# ========================================

@app.get("/replays")
def replay_history():

    return get_replay_history()


# ========================================
# CONFIGURE FAULT INJECTION
# ========================================

@app.put("/faults")
async def configure_fault(rule: FaultRule):

    set_fault(rule)

    return {

        "message": "Fault configured successfully",

        "rule": rule
    }


# ========================================
# GET ACTIVE FAULT RULES
# ========================================

@app.get("/faults")
async def active_faults():

    return get_all_faults()


# ========================================
# CLEAR ALL FAULT RULES
# ========================================

@app.delete("/faults")
async def remove_faults():

    clear_faults()

    return {
        "message": "All fault rules cleared"
    }


# ========================================
# SESSION REPLAY
# ========================================

@app.post("/sessions/replay")
async def execute_session(session: SessionRequest):

    records = []

    for request_id in session.request_ids:

        record = await asyncio.to_thread(
            get_request_by_id,
            request_id
        )

        if record is None:

            raise HTTPException(

                status_code=404,

                detail=f"Request {request_id} not found"
            )

        records.append(record)


    # Execute all requests in entered order

    return await replay_session(

        records,

        TARGET_URL,

        session.stop_on_error
    )


# ========================================
# SERVE FRONTEND DASHBOARD
# ========================================

FRONTEND_DIR = (
    Path(__file__).resolve().parent.parent / "frontend"
)

app.mount(

    "/dashboard",

    StaticFiles(
        directory=FRONTEND_DIR,
        html=True
    ),

    name="dashboard"
)
