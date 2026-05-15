# Run using: uvicorn gateway.main:app --reload --port 8000
import httpx
import os
from contextlib import asynccontextmanager
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, EmailStr, Field, model_validator
from shared.models import ChatMessage, ContentItem, InferenceResponse
from starlette.responses import Response
from typing import List

security = HTTPBearer()

INFERENCE_SERVICE_URL = os.getenv("INFERENCE_SERVICE_URL", "http://localhost:8001")
USER_SERVICE_URL = os.getenv("USER_SERVICE_URL", "http://localhost:8003")

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    app.state.client = httpx.AsyncClient(timeout=httpx.Timeout(30.0))

    yield

    # Shutdown
    await app.state.client.aclose()

app = FastAPI(lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Inference models
class UnauthInferenceRequest(BaseModel):
    messages: List[ChatMessage]

    @model_validator(mode="after")
    def validate_messages(cls, model):
        messages = model.messages
        if not messages or len(messages) == 0:
            raise ValueError("At least one message is required.")
        
        # No system role allowed
        if any(m.role == "system" for m in messages):
            raise ValueError("Messages with role 'system' are not allowed in the request.")
        
        # Enforce alternating roles: user -> assistant -> user -> assistant ...
        for i, m in enumerate(messages):
            if i % 2 == 0 and m.role != "user":
                raise ValueError(f"Message at position {i} should have role 'user'.")
            
            if i % 2 == 1 and m.role != "assistant":
                raise ValueError(f"Message at position {i} should have role 'assistant'.")
            
        return model

class AuthInferenceRequest(BaseModel):
    user_query: ChatMessage
    user_id: int = Field(..., gt=0)
    chat_id: int = Field(..., gt=0)

    @model_validator(mode="after")
    def validate_user_query(cls, model):
        if model.user_query.role != "user":
            raise ValueError("user_query must have role 'user'")
        
        return model

# User authentication models
class RegisterRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=50)
    email: EmailStr
    password: str = Field(..., min_length=6)

class LoginRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=50)
    password: str = Field(..., min_length=6)

class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    
@app.post("/unauth-inference")
async def proxy_unauth_inference(req: UnauthInferenceRequest, request: Request):
    client: httpx.AsyncClient = request.app.state.client

    response = await client.post(f"{INFERENCE_SERVICE_URL}/unauth-inference", json=req.model_dump(mode="json"))

    if response.status_code >= 500:
        raise HTTPException(
            status_code=502,
            detail="Inference service unavailable"
        )

    return Response(
        content=await response.aread(),
        status_code=response.status_code,
        headers={
            k: v for k, v in response.headers.items()
            if k.lower() not in {"content-length", "transfer-encoding", "connection"}
        },
    )

@app.post("/auth-inference")
async def proxy_auth_inference(
    req: AuthInferenceRequest,
    request: Request,
    credentials: HTTPAuthorizationCredentials = Depends(security)
    ):
    client: httpx.AsyncClient = request.app.state.client

    headers = {
        "Authorization": f"Bearer {credentials.credentials}"
    }
    
    response = await client.post(
        f"{INFERENCE_SERVICE_URL}/auth-inference", 
        headers=headers,
        json=req.model_dump()
    )

    if response.status_code >= 500:
        raise HTTPException(
            status_code=502,
            detail="Inference service unavailable"
        )

    return Response(
        content=await response.aread(),
        status_code=response.status_code,
        headers={
            k: v for k, v in response.headers.items()
            if k.lower() not in {"content-length", "transfer-encoding", "connection"}
        },
        )

@app.get("/chats/{user_id}")
async def get_user_chats(
    user_id: int,
    request: Request,
    credentials: HTTPAuthorizationCredentials = Depends(security)
    ):
    client: httpx.AsyncClient = request.app.state.client

    headers = {
        "Authorization": f"Bearer {credentials.credentials}"
    }

    response = await client.get(
        f"{USER_SERVICE_URL}/chats/{user_id}", 
        headers=headers
    )

    return Response(
        content=await response.aread(),
        status_code=response.status_code,
        headers=dict(response.headers)
        )

@app.post("/chats/{user_id}")
async def create_user_chat(
    user_id: int,
    request: Request,
    credentials: HTTPAuthorizationCredentials = Depends(security)
):
    client: httpx.AsyncClient = request.app.state.client

    headers = {
        "Authorization": f"Bearer {credentials.credentials}"
    }

    response = await client.post(
        f"{USER_SERVICE_URL}/chats/{user_id}", 
        headers=headers
    )

    return Response(
        content=await response.aread(),
        status_code=response.status_code,
        headers=dict(response.headers)
    )

@app.get("/chat/{user_id}/{chat_id}")
async def get_chat_history(
    user_id: int, 
    chat_id: int,
    request: Request,
    credentials: HTTPAuthorizationCredentials = Depends(security)
):
    client: httpx.AsyncClient = request.app.state.client

    headers = {
        "Authorization": f"Bearer {credentials.credentials}"
    }

    response = await client.get(
        f"{USER_SERVICE_URL}/chat/{user_id}/{chat_id}", 
        headers=headers
    )
    
    return Response(
        content=await response.aread(),
        status_code=response.status_code,
        headers=dict(response.headers)
    )

@app.post("/auth/register")
async def proxy_register(req: RegisterRequest, request: Request):
    client: httpx.AsyncClient = request.app.state.client

    response = await client.post(f"{USER_SERVICE_URL}/register", json=req.model_dump())

    return Response(
        content=await response.aread(),
        status_code=response.status_code,
        headers=dict(response.headers)
    )

@app.post("/auth/login", response_model=Token)
async def proxy_login(req: LoginRequest, request: Request):
    client: httpx.AsyncClient = request.app.state.client

    response = await client.post(f"{USER_SERVICE_URL}/login", json=req.model_dump())

    return Response(
        content=await response.aread(),
        status_code=response.status_code,
        headers=dict(response.headers)
    )