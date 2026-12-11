import logging

from fastapi import HTTPException
from fastapi.responses import FileResponse, JSONResponse
from iat_agent.interfaces.interfaces import ConfigCrate, InputCrate
from iat_agent.pipelines.pipeline import IATAgentPipeline
from iat_service.iat_app import IATApp
from iat_service.models import IATAppRouters, IATRouterArgs, IATServiceConfig
from iat_service.router import IATRouter
from pydantic import BaseModel, Field
from yaml import safe_load

from local import ROOT
from review_store import run_review

logging.disable(logging.INFO)


class DraftRequest(BaseModel):
    account_id: str = Field(min_length=1, max_length=20)
    transaction_id: str = Field(min_length=1, max_length=20)
    question: str = Field(min_length=1, max_length=1000)


class ReviewRequest(BaseModel):
    action: str
    review_id: str = Field(pattern=r"^[a-f0-9]{32}$")
    reviewer: str = Field(default="", max_length=120)
    text: str = Field(default="", max_length=8000)


class DraftRoute(IATRouter):
    async def __call__(self, body: DraftRequest):
        config = safe_load((ROOT / "agent.yaml").read_text(encoding="utf-8"))
        pipeline = await IATAgentPipeline.instantiate(ConfigCrate(**config))
        request = body.model_dump()
        for field in ("account_id", "transaction_id"):
            request[field] = request[field].strip().upper()
        try:
            result = await pipeline.lowcode_pipeline_async(
                pipeline_input=InputCrate(pipeline_placeholders={"request": request}),
                predefined_runtime_graph_label="draft",
            )
        except Exception as error:
            logging.getLogger(__name__).error("Draft workflow failed: %s", type(error).__name__)
            raise HTTPException(503, "Could not generate a draft. Check Oracle and Ollama.") from error
        reply = result.output["reply"]
        if "evidence" not in result.output:
            return {"reply": reply}
        saved = run_review("draft", text=reply, evidence=result.output["evidence"])
        return {"reply": saved}


class ReviewRoute(IATRouter):
    async def __call__(self, body: ReviewRequest):
        if body.action not in {"inspect", "approve", "show-approved"}:
            raise HTTPException(400, "Choose a valid review action.")
        try:
            output = run_review(body.action, body.review_id, body.reviewer, body.text)
        except ValueError as error:
            return JSONResponse({"detail": str(error)}, status_code=400)
        return {"reply": output}


app = IATApp(
    config=IATServiceConfig(),
    router_args=[
        IATAppRouters(label=label, router_class=cls,
                      router_args=IATRouterArgs(path=path, methods=["POST"], response_model=dict))
        for label, cls, path in [
            ("draft", DraftRoute, "/api/draft"),
            ("review", ReviewRoute, "/api/review"),
        ]
    ],
    middlewares=[], shutdown_hooks={}, health_checks_calls={},
).app


@app.get("/")
async def index():
    return FileResponse(ROOT / "web" / "index.html")
