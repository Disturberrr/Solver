"""HTTP-интерфейс AI Engine. Сервис внутренний: к нему обращается только backend."""
from __future__ import annotations

import asyncio
import hmac
import logging
from contextlib import asynccontextmanager

from fastapi import Form, Depends, FastAPI, Header, HTTPException, Request, UploadFile
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from . import ocr
from .config import settings
from .errors import EngineError
from .pipeline import Engine
from .providers import create_provider
from .sandbox import sandbox

MAX_BYTES = 8 * 1024 * 1024
log = logging.getLogger("uvicorn.error")


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.engine = Engine(create_provider())
    sandbox()
    if settings().local_ocr:
        app.state.warm = asyncio.create_task(asyncio.to_thread(ocr.warm_up))
    yield
    sandbox().close()
    if app.state.engine.provider:
        await app.state.engine.provider.close()


def auth(x_engine_token: str = Header(default="")):
    if not settings().token and not settings().require_token:
        return  # запуск на своём компьютере
    if not settings().token or not hmac.compare_digest(x_engine_token.encode(), settings().token.encode()):
        raise HTTPException(401)


app = FastAPI(title="AI Engine", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)


@app.exception_handler(EngineError)
async def engine_error(_: Request, e: EngineError):
    return JSONResponse({"code": e.code, "message": e.message}, e.status)


@app.exception_handler(Exception)
async def unexpected(_: Request, e: Exception):
    log.exception("engine failure")
    return JSONResponse({"code": "internal", "message": "Внутренняя ошибка. Попробуйте ещё раз."}, 500)


class Text(BaseModel):
    text: str = Field(min_length=1, max_length=4000)


class Answer(Text):
    answer: str = Field(min_length=1, max_length=500)


async def _bytes(image: UploadFile) -> bytes:
    data = await image.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise EngineError("too_large", "Изображение больше 8 МБ.", 413)
    return data


@app.get("/health")
def health(request: Request):
    p = request.app.state.engine.provider
    return {"ok": True, "provider": p.name if p else None, "local_ocr": settings().local_ocr}


@app.post("/solve", dependencies=[Depends(auth)])
async def solve(b: Text):
    return await app.state.engine.solve(b.text)


@app.post("/hint", dependencies=[Depends(auth)])
async def hint(b: Text):
    return await app.state.engine.hint(b.text)


@app.post("/check", dependencies=[Depends(auth)])
async def check(b: Answer):
    return await app.state.engine.check(b.text, b.answer)


@app.post("/recognize", dependencies=[Depends(auth)])
async def recognize(image: UploadFile):
    return await app.state.engine.recognize(await _bytes(image))


@app.post("/detect", dependencies=[Depends(auth)])
async def detect(image: UploadFile):
    return await app.state.engine.detect(await _bytes(image))


@app.post("/screen", dependencies=[Depends(auth)])
async def screen(request: Request, image: UploadFile, answers: bool = False, pictures: bool = False, title: str = Form("", max_length=300)):
    return await app.state.engine.screen(await _bytes(image), answers, pictures, title, request.is_disconnected)
