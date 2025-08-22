from src.routing import APIRouter
from src.routes.user.route import router as user_router


router = APIRouter(prefix="/v1")

router.include_router(user_router)
