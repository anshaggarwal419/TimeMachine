
import asyncio
from typing import Literal
from pydantic import BaseModel, Field
from fastapi.responses import JSONResponse

class FaultRule(BaseModel):

    path: Literal["/products", "/orders", "/payment"]

    mode: Literal[
        "error_500",
        "error_503",
        "delay",
        "timeout",
        "override"
    ]

    delay_ms: int = Field(
        default=2000, ge=100, le=5000
    )

    override_body: dict = Field(
        default_factory=lambda: {
            "message": "Injected response"
        }
    )

fault_rules = {}

def set_fault(rule):
    fault_rules[rule.path] = rule

def get_fault(path):
    return fault_rules.get(path)

def get_all_faults():
    return list(fault_rules.values())

def clear_faults():
    fault_rules.clear()

async def apply_fault(rule):

    if rule is None:
        return None

    if rule.mode == "error_500":

        return JSONResponse(
            status_code=500,
            content={
                "detail": "Injected internal server error"
            }
        )

    elif rule.mode == "error_503":

        return JSONResponse(
            status_code=503,
            content={
                "detail": "Injected service unavailable"
            }
        )

    elif rule.mode == "delay":

        await asyncio.sleep(rule.delay_ms / 1000)

        return None

    elif rule.mode == "timeout":

        await asyncio.sleep(rule.delay_ms / 1000)

        return JSONResponse(
            status_code=504,
            content={
                "detail": "Simulated gateway timeout"
            }
        )

    elif rule.mode == "override":

        return JSONResponse(
            status_code=200,
            content=rule.override_body
        )

    return None