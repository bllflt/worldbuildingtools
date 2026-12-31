import json
from dataclasses import dataclass
from enum import StrEnum
from uuid import UUID

import httpx
from fastapi import APIRouter, Depends, status
from sqlmodel import Session, select

from charservice.auth.jwt import create_access_token
from charservice.config import config
from charservice.db import get_db
from charservice.logging import logger
from charservice.mdb import get_redis
from charservice.models.model import Character, Image

router = APIRouter()


@dataclass(slots=True)
class CaptionJobRequest:
    image: str


@dataclass(slots=True)
class CaptionJobResult:
    character_id: UUID
    explanation: str | None
    merge: str | None


class JobType(StrEnum):
    CAPTION = "caption"
    IMAGE = "image"

class ActiveJobStatus(StrEnum):
    pending = "pending"
    running = "running"


@dataclass(slots=True)
class ActiveJobResponse:
    id: str
    type: JobType
    status: ActiveJobStatus


@router.put("/ai/work/caption/request", status_code=status.HTTP_202_ACCEPTED)
async def enque_caption_work(
    data: CaptionJobRequest,
    session: Session = Depends(get_db),
):
    character_id = (
        session.exec(
            select(Image).where(Image.uri == data.image, Image.character_id is not None)
        )
        .one()
        .character_id
    )
    c = session.get(Character, character_id)
    if c is None:
        return
    current_description = c.appearance

    token = create_access_token({"sub": "apifast"})
    url = f"{config.llm_proxy_url}/api/v1/jobs"
    try:
        async with httpx.AsyncClient() as client:
            response = await client.post(
                url,
                json={
                    "type": "caption",
                    "character_id": str(character_id),
                    "image_file": str(data.image),
                    "current_description": current_description,
                },
                headers={"Authorization": f"Bearer {token}"},
                timeout=30.0,
            )
            print(response.json())
    except httpx.RequestError as exc:
        print(f"An error occurred while requesting {exc.request.url!r}.")
        print(client.request)
        raise


@router.put("/ai/work/caption/complete", status_code=status.HTTP_202_ACCEPTED)
async def process_caption_result(
    data: CaptionJobResult,
    redis = Depends(get_redis),
    session: Session = Depends(get_db),
):
    character = session.get(Character, data.character_id)
    if character:
        await redis.publish(
            f"{data.character_id}",
            json.dumps(
                {
                    "topic": "reconcile",
                    "character_id": str(data.character_id),
                    "explanation": data.explanation,
                    "new_description": data.merge,
                }
            ),
        )

@router.get("/characters/{character_id}/jobs/active",  response_model=list[ActiveJobResponse])
async def get_queued_work(
    character_id: UUID,
) -> list[ActiveJobResponse]:

    token = create_access_token({"sub": "apifast"})
    url = f"{config.llm_proxy_url}/api/v1/characters/{character_id}/active-jobs"
   
    async with httpx.AsyncClient() as client:
        response = await client.get(
            url,
            headers={"Authorization": f"Bearer {token}"},
                timeout=30.0,
            )
        response.raise_for_status()
        logger.error(f"LLM proxy response: {response.json()}")
    return [ActiveJobResponse(**job) for job in response.json()]