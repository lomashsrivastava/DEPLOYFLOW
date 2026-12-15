from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.database.session import get_db
from app.services.webhook_service import process_webhook_delivery

router = APIRouter(prefix="/webhooks", tags=["webhooks"])


@router.post("/github")
async def receive_github_webhook(
    request: Request,
    x_github_event: str | None = Header(default=None),
    x_github_delivery: str | None = Header(default=None),
    x_hub_signature_256: str | None = Header(default=None),
    db: Session = Depends(get_db),
):
    settings = get_settings()
    raw_body = await request.body()
    if len(raw_body) > settings.GITHUB_WEBHOOK_MAX_BODY_SIZE:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="Webhook payload exceeds maximum allowed size.",
        )

    return process_webhook_delivery(
        db,
        raw_body=raw_body,
        event_type=x_github_event,
        delivery_id=x_github_delivery,
        signature_header=x_hub_signature_256,
        ip_address=request.client.host if request.client else None,
    )
