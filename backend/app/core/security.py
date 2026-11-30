import os
import secrets
from pathlib import Path
from typing import Annotated

from dotenv import load_dotenv
from fastapi import Depends, HTTPException
from fastapi.security import APIKeyHeader

load_dotenv(Path(__file__).resolve().parents[2] / ".env")

api_key_header = APIKeyHeader(
    name="X-API-Key",
    auto_error=False,
)


def verify_api_key(
    api_key: Annotated[str | None, Depends(api_key_header)],
) -> None:

    expected_key = os.getenv("BOT_API_KEY")

    if not expected_key:
        raise HTTPException(
            status_code=503,
            detail="API key is not configured",
        )

    if api_key is None or not secrets.compare_digest(
        api_key.encode(),
        expected_key.encode(),
    ):
        raise HTTPException(
            status_code=403,
            detail="Invalid API key",
        )
