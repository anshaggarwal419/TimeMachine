
import os
import sys
import time
import secrets
import base64
import subprocess
import tempfile

from pathlib import Path
from urllib.request import urlopen
from urllib.parse import urlsplit

import uvicorn

from fastapi import Request
from fastapi.responses import JSONResponse

from backend.main import app
from backend import database


# ========================================
# DEPLOYMENT CONFIGURATION
# ========================================

def main():

    password = os.environ.get("DEMO_PASSWORD")

    if not password:
        raise RuntimeError(
            "DEMO_PASSWORD environment variable is required"
        )

    username = "demo"

    expected_credentials = base64.b64encode(
        f"{username}:{password}".encode("utf-8")
    )


    # ====================================
    # PASSWORD PROTECTION
    # ====================================

    @app.middleware("http")
    async def protect_demo(request: Request, call_next):

        # Allow the hosting platform's health check

        if (
            request.url.path == "/" and
            request.method == "GET"
        ):
            return await call_next(request)

        authorization = request.headers.get(
            "Authorization", ""
        )

        scheme, _, credentials = authorization.partition(" ")

        authenticated = (
            scheme.lower() == "basic" and
            secrets.compare_digest(
                credentials.encode("utf-8"),
                expected_credentials
            )
        )

        if not authenticated:

            return JSONResponse(
                status_code=401,
                content={
                    "detail": "Authentication required"
                },
                headers={
                    "WWW-Authenticate":
                        'Basic realm="TimeMachine Demo"',
                    "Cache-Control": "no-store"
                }
            )

        # Reject cross-origin write requests

        if request.method not in ("GET", "HEAD", "OPTIONS"):

            origin = request.headers.get("origin")

            if (
                request.headers.get("sec-fetch-site")
                == "cross-site"
                or (
                    origin and
                    urlsplit(origin).netloc.lower()
                    != request.headers.get("host", "").lower()
                )
            ):

                return JSONResponse(
                    status_code=403,
                    content={
                        "detail": "Cross-origin request denied"
                    },
                    headers={
                        "Cache-Control": "no-store"
                    }
                )

        return await call_next(request)


    # ====================================
    # START DEMO BACKEND
    # ====================================

    demo_process = subprocess.Popen([

        sys.executable,

        "-m",

        "uvicorn",

        "demo_app.main:app",

        "--host", "127.0.0.1",

        "--port", "8001"

    ])

    try:

        # Check whether demo backend is ready

        ready = False

        for _ in range(50):

            if demo_process.poll() is not None:

                raise RuntimeError(
                    "Demo backend stopped unexpectedly"
                )

            try:

                with urlopen(
                    "http://127.0.0.1:8001/",
                    timeout=0.5
                ) as response:

                    if response.status == 200:
                        ready = True
                        break

            except OSError:

                time.sleep(0.2)

        if not ready:

            raise RuntimeError(
                "Demo backend failed to start"
            )

        print("Demo backend started successfully")


        # ====================================
        # ISOLATED DEMO DATABASE
        # ====================================

        with tempfile.TemporaryDirectory() as folder:

            database.DB_PATH = (
                Path(folder) / "timemachine.db"
            )


            # ====================================
            # START TIMEMACHINE GATEWAY
            # ====================================

            port = int(
                os.environ.get("PORT", "8000")
            )

            host = (
                "0.0.0.0"
                if "PORT" in os.environ
                else "127.0.0.1"
            )

            uvicorn.run(
                app,
                host=host,
                port=port
            )

    finally:

        # Stop demo backend when gateway closes

        if demo_process.poll() is None:

            demo_process.terminate()

            try:

                demo_process.wait(timeout=5)

            except subprocess.TimeoutExpired:

                demo_process.kill()
                demo_process.wait()


if __name__ == "__main__":

    main()
