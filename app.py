import json
import logging
import os
import re
import time
import uuid

from fastapi import FastAPI
from pydantic import BaseModel, ConfigDict, StringConstraints
from typing import Annotated

BASE, RC = "1.0.0", "1.1.0-rc.1"
ACCESS = {BASE: "password login locked verification", RC: "password login"}
BILLING = "refund charged invoice payment bill charge"


def predict(text, version):
    words = set(re.findall("[a-z]+", text.lower()))
    if words.intersection(ACCESS[version].split()):
        return "access"
    if words.intersection(BILLING.split()):
        return "billing"
    return "technical"


class Ticket(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]


def create(version, sink=None):
    if version not in ACCESS:
        raise ValueError("Unknown model")
    api = FastAPI(title="Ticket router", version=version)

    @api.middleware("http")
    async def observe(request, call_next):
        start = time.perf_counter()
        rid = uuid.uuid4().hex
        status = 500
        try:
            response = await call_next(request)
            status = response.status_code
            response.headers["X-Request-ID"] = rid
            return response
        finally:
            event = dict(request_id=rid, timestamp=time.time(), version=version,
                         path=request.url.path, status=status,
                         chars=getattr(request.state, "chars", None),
                         latency_ms=round(1000 * (time.perf_counter() - start), 4))
            if sink is None:
                logging.getLogger("uvicorn.error").info(json.dumps(event))
            else:
                sink.append(event)

    @api.get("/health")
    def health():
        return {"status": "ok", "version": version}

    from fastapi import Request

    @api.post("/route")
    def route(ticket: Ticket, request: Request):
        request.state.chars = len(ticket.text)
        return {"label": predict(ticket.text, version), "version": version}

    return api


app = create(os.getenv("MODEL_VERSION", BASE))
