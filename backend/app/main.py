from fastapi import FastAPI

from app.api.v1.admin import router as admin_router
from app.api.v1.routes import router as routes_router
from app.api.v1.search import router as search_router
from app.core.errors import register_exception_handlers

app = FastAPI(
    title="Travel Mate API",
    version="0.1.0",
)

register_exception_handlers(app)
app.include_router(routes_router)
app.include_router(search_router)
app.include_router(admin_router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
