from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.config.path_conf import BASE_DIR, RAG_WEB_DIR
from app.config.setting import settings
from app.core.exceptions import register_exception_handlers
from app.init_app import lifespan
from app.routers.ai import router as ai_router
from app.routers.rag import router as rag_router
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
    app.include_router(rag_router)

    @app.get("/rag", include_in_schema=False)
    def rag_page() -> FileResponse:
        return FileResponse(RAG_WEB_DIR / "index.html")

    app.mount("/rag/assets", StaticFiles(directory=RAG_WEB_DIR / "assets"), name="rag-assets")

    frontend_dist = BASE_DIR.parent / "frontend" / "web" / "dist"
    if frontend_dist.is_dir():
        app.mount("/chat", StaticFiles(directory=frontend_dist, html=True), name="chat")


    return app


app = create_app()
