"""转写 API。"""
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile

from app.core.logging import get_logger
from app.core.security import api_key_dependency, rate_limit_dependency
from app.models.schemas import Envelope
from app.services.transcribe import transcribe as do_transcribe

logger = get_logger(__name__)
router = APIRouter(
    dependencies=[Depends(api_key_dependency), Depends(rate_limit_dependency)],
)

UPLOAD_DIR = Path(__file__).resolve().parent.parent.parent / 'uploads'
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)


@router.post('/transcribe', response_model=Envelope)
async def transcribe(audio: UploadFile = File(...)):
    filename = audio.filename or 'recording.wav'
    target = UPLOAD_DIR / filename

    content = await audio.read()
    file_size = len(content)
    target.write_bytes(content)

    logger.info("收到音频上传 | file=%s size=%d", filename, file_size)

    try:
        result = await do_transcribe(str(target), file_size=file_size)
        return Envelope(data=result)
    except ValueError as e:
        logger.warning("音频文件校验失败 | %s", e)
        raise HTTPException(status_code=400, detail=str(e))