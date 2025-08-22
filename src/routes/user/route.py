from src.routing import APIRouter

router = APIRouter(prefix="/user", tags=["user"])


@router.get("/")
async def get_user():
    return {"message": "Hello, World!"}