from contextlib import asynccontextmanager
from datetime import date
from time import perf_counter
from typing import Annotated, Literal

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .core.config import Settings
from .schemas.paper import CategoriesResponse, Paper, SearchResponse, SuggestionsResponse
from .services.search import DemoSearchService, ElasticSearchService, SearchUnavailable


def create_app(settings: Settings | None = None, service=None):
    settings = settings or Settings()

    @asynccontextmanager
    async def lifespan(app):
        app.state.search = service or (DemoSearchService(settings) if settings.search_mode == "demo" else ElasticSearchService(settings))
        yield
        await app.state.search.close()

    app = FastAPI(title="Paper Atlas API", version="1.0.0", lifespan=lifespan,
                  description="Scientific paper search powered by Elasticsearch BM25. Offline fixture mode is explicitly marked.")
    app.add_middleware(CORSMiddleware, allow_origins=[s.strip() for s in settings.cors_origins.split(",") if s.strip()],
                       allow_methods=["GET"], allow_headers=["Accept", "Content-Type"])

    @app.exception_handler(SearchUnavailable)
    async def unavailable(request, exc):
        return JSONResponse(status_code=503, content={"error": {"code": "search_unavailable", "message": str(exc)}})

    @app.exception_handler(HTTPException)
    async def http_error(request, exc):
        return JSONResponse(status_code=exc.status_code, content={"error": {"code": str(exc.status_code), "message": exc.detail}})

    @app.exception_handler(RequestValidationError)
    async def validation_error(request, exc):
        return JSONResponse(status_code=422, content={"error": {"code": "validation_error", "message": "Invalid request parameters",
                            "details": [{"field": ".".join(map(str, e["loc"])), "message": e["msg"]} for e in exc.errors()]}})

    @app.get("/health", tags=["system"], summary="Liveness check (503 when Elasticsearch or the index is unreachable)")
    async def health(request: Request):
        await request.app.state.search.healthy()
        return {"status": "ok", "mode": request.app.state.search.mode}

    @app.get("/search", response_model=SearchResponse, tags=["papers"], summary="Full-text paper search",
             description="BM25 search over title, summary and authors with pagination, filters and sorting. "
                         "Matching terms are returned wrapped in <em> in `highlights`.")
    async def search(
        request: Request,
        q: str = Query("", max_length=500, description="Keywords; empty returns every paper (match_all)"),
        page: int = Query(1, ge=1, description="1-based page number"),
        size: int = Query(10, ge=1, le=100, description="Results per page"),
        category_code: Annotated[list[str] | None, Query(
            description="Repeatable category filter, e.g. `?category_code=cs.LG&category_code=cs.CV` (OR)")] = None,
        date_from: date | None = Query(None, description="Published on or after (YYYY-MM-DD)"),
        date_to: date | None = Query(None, description="Published on or before (YYYY-MM-DD)"),
        min_words: int | None = Query(None, ge=0, description="Minimum summary_word_count"),
        max_words: int | None = Query(None, ge=0, description="Maximum summary_word_count"),
        sort: Literal["relevance", "newest", "oldest"] = Query("relevance", description="Order by BM25 score or published_date"),
        mode: Literal["match", "multi_match"] = Query("multi_match", description="`match`: summary only; `multi_match`: title, summary, authors"),
        fuzzy: bool = Query(False, description="Tolerate typos (one edit for 4-12 char words, verbatim matches boosted)"),
        ranking: Literal["baseline", "boosted"] = Query("boosted", description="`boosted` weights title matches x3; `baseline` weights fields equally"),
    ):
        if page * size > 10000:
            raise HTTPException(422, "Pagination exceeds the 10,000 result window. Narrow your filters.")
        if date_from and date_to and date_from > date_to:
            raise HTTPException(422, "date_from must be on or before date_to")
        if min_words is not None and max_words is not None and min_words > max_words:
            raise HTTPException(422, "min_words must not exceed max_words")
        if category_code and (len(category_code) > 100 or any(len(c) > 64 for c in category_code)):
            raise HTTPException(422, "Too many or invalid categories")
        start = perf_counter()
        engine = request.app.state.search
        result = await engine.search(q=q, page=page, size=size, category_code=category_code,
            date_from=date_from, date_to=date_to, min_words=min_words, max_words=max_words,
            sort=sort, mode=mode, fuzzy=fuzzy, ranking=ranking)
        return {**result, "page": page, "size": size, "mode": engine.mode, "took_ms": round((perf_counter() - start) * 1000, 2)}

    @app.get("/papers/{paper_id:path}", response_model=Paper, tags=["papers"], summary="Paper details by arXiv ID",
             description="Accepts both modern (`2305.11627`) and legacy slash IDs (`hep-th/9901001`). 404 when unknown.")
    async def paper(paper_id: str, request: Request):
        result = await request.app.state.search.paper(paper_id)
        if result is None:
            raise HTTPException(404, "Paper not found")
        return result

    @app.get("/categories", response_model=CategoriesResponse, tags=["papers"], summary="Research categories with paper counts",
             description="Terms aggregation on category_code, most frequent first, plus the total corpus size.")
    async def categories(request: Request):
        engine = request.app.state.search
        return {**await engine.categories(), "mode": engine.mode}

    @app.get("/suggestions", response_model=SuggestionsResponse, tags=["papers"], summary="Autocomplete paper titles",
             description="Search-as-you-type: every typed word must match a title word, the last one as a prefix.")
    async def suggestions(request: Request,
                          q: str = Query("", max_length=500, description="Text typed so far"),
                          limit: int = Query(6, ge=1, le=10, description="Maximum number of suggestions")):
        return {"items": await request.app.state.search.suggestions(q.strip(), limit) if q.strip() else []}

    return app


app = create_app()
