from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.config.path_conf import BASE_DIR
from app.config.setting import settings
from app.core.exceptions import register_exception_handlers
from app.init_app import lifespan
from app.routers.ai import router as ai_router
from app.routers.root import router as root_router
from app.routers.user import router as user_router



def create_app() -> FastAPI:
    app = FastAPI(
        debug=settings.DEBUG,
        title=settings.TITLE,
        version=settings.VERSION,
        description=settings.DESCRIPTION,
        lifespan=lifespan,
    )

    register_exception_handlers(app)
    app.include_router(root_router)
    app.include_router(user_router)
    app.include_router(ai_router)

    frontend_dist = BASE_DIR.parent / "frontend" / "web" / "dist"
    if frontend_dist.is_dir():
        app.mount("/chat", StaticFiles(directory=frontend_dist, html=True), name="chat")


    return app


app = create_app()
