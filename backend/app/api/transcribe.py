"""转写 API。"""
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile

from app.core.config import settings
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

CHUNK_SIZE = 1024 * 1024


@router.post('/transcribe', response_model=Envelope)
async def transcribe(audio: UploadFile = File(...)):
    filename = audio.filename or 'recording.wav'
    suffix = Path(filename).suffix.lower() or '.wav'
    target = UPLOAD_DIR / f"upload_{uuid.uuid4().hex}{suffix}"

    file_size = 0
    try:
        with target.open('wb') as out:
            while True:
                chunk = await audio.read(CHUNK_SIZE)
                if not chunk:
                    break
                file_size += len(chunk)
                if file_size > settings.MAX_UPLOAD_SIZE:
                    logger.warning(
                        "上传音频超过限制 | file=%s size=%d max=%d",
                        filename, file_size, settings.MAX_UPLOAD_SIZE,
                    )
                    raise HTTPException(
                        status_code=413,
                        detail=f"音频文件超过 {settings.MAX_UPLOAD_SIZE} 字节限制",
                    )
                out.write(chunk)
    except Exception:
        target.unlink(missing_ok=True)
        raise
    finally:
        await audio.close()

    logger.info("收到音频上传 | file=%s stored=%s size=%d", filename, target.name, file_size)

    try:
        result = await do_transcribe(str(target), file_size=file_size)
        return Envelope(data=result)
    except ValueError as e:
        logger.warning("音频文件校验失败 | %s", e)
        raise HTTPException(status_code=400, detail=str(e))
    finally:
        # The downstream transcription call has finished with this file.
        target.unlink(missing_ok=True)
