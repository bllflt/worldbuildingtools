from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastmcp import FastMCP
from fastmcp.server.auth.providers.jwt import JWTVerifier
from fastmcp.utilities.lifespan import combine_lifespans
from starlette.concurrency import run_in_threadpool

from charservice.config import config
from charservice.mcp.character_connections import mcp as mcp_character_connections
from charservice.mcp.characters import mcp as mcp_characters
from charservice.modules.arsmagica import router as arsmagica
from charservice.modules.auth import router as auth
from charservice.modules.auth.service import get_current_user
from charservice.modules.stories import router as stories
from charservice.routers import (
    ai,
    character_connections,
    characters,
    chat,
    events,
    images,
    partnership_participants,
    partnerships,
)
from charservice.services.query import get_embedding_model

verfier = JWTVerifier(
    public_key=config.jwt_secret,
    algorithm="HS256",
)

mcp = FastMCP("My App MCP", auth=verfier)
mcp.mount(mcp_characters)
mcp.mount(mcp_character_connections)
mcp_app = mcp.http_app("/")


@asynccontextmanager
async def model_lifespan(app: FastAPI):
    await run_in_threadpool(get_embedding_model)
    try:
        yield
    finally:
        get_embedding_model.cache_clear()


app = FastAPI(lifespan=combine_lifespans(model_lifespan, mcp_app.lifespan))
app.mount("/mcp", mcp_app)

app.add_middleware(
    CORSMiddleware,
    allow_origins=config.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    # MCP Inspector needs to access the session ID header to correlate requests with MCP sessions
    expose_headers=["mcp-session-id"],
)

app.include_router(auth.router, prefix="/api/v1")
app.include_router(stories.router, prefix="/api/v1")
app.include_router(characters.router, prefix="/api/v1")
app.include_router(
    character_connections.router,
    prefix="/api/v1",
)
app.include_router(partnerships.router, prefix="/api/v1")
app.include_router(
    partnership_participants.router,
    prefix="/api/v1",
)

app.include_router(
    ai.router, prefix="/api/v1", dependencies=[Depends(get_current_user)]
)
app.include_router(events.router, prefix="/api/v1")

app.include_router(
    chat.router, prefix="/api/v1", dependencies=[Depends(get_current_user)]
)

app.include_router(arsmagica.router, prefix="/api/v1")

app.include_router(images.router)

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=2000)
