"""项目持久化。"""
import time
import uuid
from fastapi import APIRouter, HTTPException, Depends

from app.core.logging import get_logger
from app.core.security import (
    api_key_dependency,
    rate_limit_dependency,
    sanitize_user_input,
)
from app.core.db import list_projects, get_project, upsert_project, delete_project
from app.models.schemas import Project, Envelope

logger = get_logger(__name__)
router = APIRouter(
    dependencies=[Depends(api_key_dependency), Depends(rate_limit_dependency)],
)

# 文本字段最大长度
MAX_FIELD_LEN = {
    "title": 200,
    "summary": 2000,
}


def _sanitize_project_data(data: dict) -> dict:
    """净化项目数据中的文本字段。"""
    for field, max_len in MAX_FIELD_LEN.items():
        val = data.get(field)
        if isinstance(val, str) and val:
            if len(val) > max_len:
                data[field] = val[:max_len]
    # 标签
    tags = data.get("tags")
    if isinstance(tags, list):
        data["tags"] = [t[:50] for t in tags if isinstance(t, str)][:20]
    return data


@router.get('/projects', response_model=Envelope)
async def list_all():
    return Envelope(data=await list_projects())


@router.post('/projects', response_model=Envelope)
async def create(p: Project):
    now = int(time.time() * 1000)
    payload = p.model_dump()
    payload = _sanitize_project_data(payload)
    payload['id'] = payload.get('id') or uuid.uuid4().hex
    payload['created_at'] = payload.get('created_at') or now
    payload['updated_at'] = now
    saved = await upsert_project(payload)
    return Envelope(data=saved)


@router.get('/projects/{pid}', response_model=Envelope)
async def get_one(pid: str):
    item = await get_project(pid)
    if not item:
        raise HTTPException(status_code=404, detail='not found')
    return Envelope(data=item)


@router.put('/projects/{pid}', response_model=Envelope)
async def update(pid: str, patch: dict):
    item = await get_project(pid)
    if not item:
        raise HTTPException(status_code=404, detail='not found')
    item.update(patch)
    item['id'] = pid
    item['updated_at'] = int(time.time() * 1000)
    saved = await upsert_project(item)
    return Envelope(data=saved)


@router.delete('/projects/{pid}', response_model=Envelope)
async def remove(pid: str):
    await delete_project(pid)
    return Envelope(data={'id': pid})
