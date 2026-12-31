import json
import logging
import mimetypes
import shutil
import uuid
from dataclasses import dataclass
from pathlib import Path
from uuid import UUID

import httpx
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from fastapi.responses import Response
from sqlmodel import Session

from charservice.auth.jwt import create_access_token
from charservice.config import config
from charservice.db import get_db
from charservice.mdb import get_redis
from charservice.models.model import Character, Image
from charservice.modules.auth.service import get_permitted_stories

router = APIRouter()


@router.get("/images/{image_uri}", include_in_schema=False)
async def get_images(
    image_uri: str,
):
    return Response(
        media_type=mimetypes.guess_type(image_uri)[0] or "application/octet-stream",
        content=None,
        headers={"X-Accel-Redirect": "/protected_files/" + image_uri},
    )


@router.post("/characters/upload-image")
async def upload_character_image(
    character_id: UUID = Form(
        ..., description="The ID of the character to associate the image with"
    ),
    image: UploadFile = File(..., description="The image file to upload"),
    session: Session = Depends(get_db),
    redis=Depends(get_redis),
):
    # Verify character existence
    character = session.get(Character, character_id)
    if not character:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Character with id {character_id} not found",
        )

    file_extension = Path(image.filename).suffix if image.filename else ""
    safe_name = f"{uuid.uuid4().hex}{file_extension}"

    image_dir = Path(config.image_dir)
    image_dir.mkdir(parents=True, exist_ok=True)

    save_path = image_dir / safe_name
    with open(save_path, "wb") as buffer:
        shutil.copyfileobj(image.file, buffer)

    db_image = Image(character_id=character_id, uri=safe_name)
    session.add(db_image)
    session.commit()

    await redis.publish(
        f"{character_id}",
        json.dumps(
            {
                "topic": "image",
                "filename": safe_name,
            }
        ),
    )

    return {"filename": safe_name}


@dataclass(slots=True)
class ImageJobRequest:
    character_id: str


@router.post("/api/v1/characters/generate-image", status_code=status.HTTP_202_ACCEPTED)
async def generate_character_image(
    message: ImageJobRequest,
    permitted_stories: set[str] = Depends(get_permitted_stories),
) -> None:

    url = f"{config.llm_proxy_url}/api/v1/jobs"
    token = create_access_token({"sub": "apifast"})
    try:
        async with httpx.AsyncClient() as client:
            response = await client.post(
                url,
                json={
                    "type": "image",
                    "character_id": str(message.character_id),
                    "permitted_stories": list(permitted_stories),
                },
                headers={"Authorization": f"Bearer {token}"},
            )
            logging.debug(f"LLM proxy response: {response}")
            response.raise_for_status()
    except Exception:
        return None
