"""What this installation can do, so a screen never offers a button that cannot work."""
from fastapi import APIRouter, Depends

from ..deps import current_user
from ..models import User

router = APIRouter(prefix="/api", tags=["capabilities"])


@router.get("/capabilities")
def get_capabilities(_: User = Depends(current_user)):
    """The browser state, the engine that will run a test, and the commands that install the browser."""
    from ai_engine.capabilities import capability_report

    return capability_report()
