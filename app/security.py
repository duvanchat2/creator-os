"""Proteccion opcional por clave. /health queda abierto; el resto exige la clave si API_KEY esta definida."""
import hmac

from fastapi import Depends, Header, HTTPException

from app.config import Settings, get_settings


def require_api_key(
    x_api_key: str = Header(default=""),
    settings: Settings = Depends(get_settings),
) -> None:
    if not settings.api_key:
        return
    if not hmac.compare_digest(x_api_key, settings.api_key):
        raise HTTPException(status_code=401, detail="Clave de API invalida o ausente")
