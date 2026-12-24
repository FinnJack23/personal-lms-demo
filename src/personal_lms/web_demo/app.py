"""FastAPI ASGI application for the Personal LMS Cloud Run demonstration.

Binds ``0.0.0.0:$PORT`` (default ``8080``), exposes ``/healthz``, enforces
per-visitor isolated ephemeral sessions via ``HttpOnly`` cookies, caps request
body sizes, adds strict security headers, and runs 100% offline with zero live
external LLM calls.
"""

from __future__ import annotations

import os
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from personal_lms.web_demo import DEMO_VERSION, EXECUTION_MODE
from personal_lms.web_demo.catalog import DemoCatalog, load_demo_catalog
from personal_lms.web_demo.router_inspector import evaluate_route_policy
from personal_lms.web_demo.sessions import (
    EphemeralSessionStore,
    VisitorSession,
    grade_objective_item,
)

COOKIE_NAME = "plms_demo_sid"
MAX_BODY_BYTES = 32_768
STATIC_DIR = Path(__file__).resolve().parent / "static"


class ProfileRequest(BaseModel):
    profile_id: str = Field(min_length=1, max_length=64)


class DrillAnswerRequest(BaseModel):
    track: str = Field(default="ccna-2.2", max_length=32)
    item_id: str = Field(min_length=1, max_length=64)
    answer: str | list[str] = Field(default="")


class LabCommandRequest(BaseModel):
    command: str = Field(default="", max_length=300)
    reset: bool = False


class RouterEvalRequest(BaseModel):
    privacy_classification: str = Field(default="internal", max_length=32)
    deterministic_capable: bool = False
    requires_reasoning: bool = False
    requires_vision: bool = False
    local_provider_available: bool = True
    hosted_provider_available: bool = True
    daily_limit_usd: str = Field(default="0.00", max_length=16)
    auto_call_limit_usd: str = Field(default="0.00", max_length=16)
    local_only: bool = False


class PaceRequest(BaseModel):
    action: str = Field(min_length=1, max_length=32)


def _apply_security_headers(response: Response) -> Response:
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers.setdefault("Cache-Control", "no-store")
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; style-src 'self'; script-src 'self'; "
        "img-src 'self' data:; object-src 'none'; base-uri 'none'; "
        "form-action 'self'; frame-ancestors 'none'"
    )
    return response


def _set_session_cookie(response: Response, request: Request, session_id: str) -> None:
    forwarded_proto = request.headers.get("x-forwarded-proto", "").split(",", 1)[0].strip().lower()
    is_https = forwarded_proto == "https" or request.url.scheme == "https"
    response.set_cookie(
        key=COOKIE_NAME,
        value=session_id,
        httponly=True,
        samesite="lax",
        secure=is_https,
        path="/",
        max_age=3600,
    )


def create_app(
    *,
    catalog: DemoCatalog | None = None,
    session_store: EphemeralSessionStore | None = None,
) -> FastAPI:
    """Construct the stateless Personal LMS Cloud Run ASGI application."""
    loaded_catalog = catalog if catalog is not None else load_demo_catalog()
    store = session_store if session_store is not None else EphemeralSessionStore()

    app = FastAPI(
        title="Personal LMS — Grounded Tutor & Study Command Center",
        version=DEMO_VERSION,
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )

    @app.middleware("http")
    async def security_and_size_middleware(
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        content_length = request.headers.get("content-length")
        if content_length is not None:
            try:
                parsed_len = int(content_length)
            except ValueError:
                return _apply_security_headers(
                    JSONResponse(status_code=400, content={"detail": "Invalid Content-Length."})
                )
            if parsed_len < 0:
                return _apply_security_headers(
                    JSONResponse(status_code=400, content={"detail": "Invalid Content-Length."})
                )
            if parsed_len > MAX_BODY_BYTES:
                return _apply_security_headers(
                    JSONResponse(
                        status_code=413,
                        content={"detail": "Request payload exceeds 32 KB demo limit."},
                    )
                )
        elif request.method in {"POST", "PUT", "PATCH"}:
            body = await request.body()
            if len(body) > MAX_BODY_BYTES:
                return _apply_security_headers(
                    JSONResponse(
                        status_code=413,
                        content={"detail": "Request payload exceeds 32 KB demo limit."},
                    )
                )

        response = await call_next(request)
        return _apply_security_headers(response)

    def _resolve_session(request: Request, response: Response) -> VisitorSession:
        sess, created = store.get_or_create(request.cookies.get(COOKIE_NAME))
        if created:
            _set_session_cookie(response, request, sess.session_id)
        return sess

    if STATIC_DIR.is_dir():
        app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

    @app.get("/favicon.ico", include_in_schema=False)
    def favicon() -> Response:
        return Response(status_code=204)

    @app.get("/healthz")
    def healthz() -> dict[str, Any]:
        return {
            "status": "ok",
            "service": "personal-lms-demo",
            "version": DEMO_VERSION,
            "execution_mode": EXECUTION_MODE,
            "live_external_llm": False,
            "active_sessions": store.active_count(),
        }

    @app.get("/")
    def index(request: Request) -> Response:
        index_file = STATIC_DIR / "index.html"
        if not index_file.is_file():
            raise HTTPException(status_code=500, detail="Static UI bundle missing.")
        resp = FileResponse(index_file, media_type="text/html; charset=utf-8")
        _resolve_session(request, resp)
        return resp

    @app.get("/api/bootstrap")
    def bootstrap(request: Request, response: Response) -> dict[str, Any]:
        sess = _resolve_session(request, response)
        profiles_meta = [
            {
                "profile_id": "fresh-visitor",
                "label": "Fresh Visitor (Blank Baseline)",
                "description": "Start from zero attempts in your own isolated ephemeral session.",
            }
        ]
        for pid, pdata in loaded_catalog.learner_profiles.items():
            profiles_meta.append(
                {
                    "profile_id": pid,
                    "label": pid.replace("-", " ").title(),
                    "description": pdata["description"],
                }
            )

        # Strip answer keys from client payload for honest interactive drills
        def _sanitize_item(it: dict[str, Any]) -> dict[str, Any]:
            return {
                "item_id": it["item_id"],
                "ordinal": it["ordinal"],
                "phase": it["phase"],
                "facet": it.get("facet", "concept"),
                "item_type": it["item_type"],
                "difficulty": it.get("difficulty", "foundation"),
                "prompt": it["prompt"],
                "options": it.get("options", []),
                "steps": it.get("steps", []),
                "claim_ids": it.get("claim_ids", []),
                "rubric": it.get("rubric", []),
            }

        return {
            "version": DEMO_VERSION,
            "execution_mode": EXECUTION_MODE,
            "live_external_llm": False,
            "adr_0008_boundary": (
                "Trellis governance roles (Caretaker/Tender) are intentionally separate per "
                "ADR-0008. This demo showcases Personal LMS's own roles and deterministic engine."
            ),
            "tracks": list(loaded_catalog.tracks),
            "source_readiness": loaded_catalog.source_readiness,
            "claims": list(loaded_catalog.claims),
            "items": {
                "baseline": [_sanitize_item(i) for i in loaded_catalog.baseline_items],
                "followup": [_sanitize_item(i) for i in loaded_catalog.followup_items],
                "exit_probe": [_sanitize_item(i) for i in loaded_catalog.exit_probe_items],
            },
            "build_week": {
                "learning_objective": loaded_catalog.build_week_lesson["learning_objective"],
                "knowledge_scope": loaded_catalog.build_week_lesson["knowledge_scope"],
                "privacy_classification": loaded_catalog.build_week_lesson[
                    "privacy_classification"
                ],
                "lesson": loaded_catalog.build_week_lesson["lesson"],
                "verification_status": loaded_catalog.build_week_lesson["verification_status"],
                "model_route": loaded_catalog.build_week_lesson["model_route"],
                "retrieval_gaps": loaded_catalog.build_week_lesson["retrieval_gaps"],
                "citations": loaded_catalog.build_week_lesson["citations"],
                "drill_questions": [
                    {
                        "question_id": q["question_id"],
                        "question_text": q["question_text"],
                        "answer_choices": q["answer_choices"],
                        "supporting_citation_ids": q["supporting_citation_ids"],
                    }
                    for q in loaded_catalog.build_week_lesson["drill_questions"]
                ],
            },
            "lab_brief": loaded_catalog.lab_scenario.get("brief", {}),
            "roles": list(loaded_catalog.roles),
            "profiles": profiles_meta,
            "study_workflows": loaded_catalog.study_workflows,
            "harvest_manifest": loaded_catalog.harvest_manifest,
            "session": sess.to_dict(loaded_catalog),
        }

    @app.post("/api/session/profile")
    def select_profile(
        payload: ProfileRequest, request: Request, response: Response
    ) -> dict[str, Any]:
        sess = _resolve_session(request, response)
        valid = {"fresh-visitor", *loaded_catalog.learner_profiles.keys()}
        if payload.profile_id not in valid:
            raise HTTPException(status_code=400, detail="Unknown synthetic learner profile.")
        sess.apply_profile(loaded_catalog, payload.profile_id)
        return {"session": sess.to_dict(loaded_catalog)}

    @app.post("/api/session/reset")
    def reset_session(request: Request, response: Response) -> dict[str, Any]:
        old_id = request.cookies.get(COOKIE_NAME, "")
        sess = store.reset(old_id)
        sess.record_profile_snapshot(loaded_catalog, "session_reset")
        _set_session_cookie(response, request, sess.session_id)
        return {"session": sess.to_dict(loaded_catalog)}

    @app.post("/api/session/pace")
    def update_session_pace(
        payload: PaceRequest, request: Request, response: Response
    ) -> dict[str, Any]:
        sess = _resolve_session(request, response)
        action = payload.action.strip().lower()
        if action not in {"pause", "resume", "switch_modality"}:
            raise HTTPException(status_code=400, detail="Unsupported pace action.")
        if action == "pause":
            sess.pace_state = "paused_no_judgment"
            sess.add_event(
                "personal_coach",
                "Learner requested a breather — session placed on gentle hold (zero judgment).",
                level="info",
            )
        elif action == "resume":
            sess.pace_state = "active"
            sess.consecutive_misses = 0
            sess.add_event(
                "personal_coach",
                "Learner resumed at comfortable pace; consecutive miss counter reset cleanly.",
                level="ok",
            )
        else:
            sess.pace_state = "active"
            sess.consecutive_misses = 0
            sess.add_event(
                "personal_coach",
                "Learner switched study modality to reset focus (zero penalty).",
                level="ok",
            )
        sess.record_profile_snapshot(loaded_catalog, f"pace:{action}")
        return {"session": sess.to_dict(loaded_catalog)}

    @app.post("/api/drill/answer")
    def submit_drill_answer(
        payload: DrillAnswerRequest, request: Request, response: Response
    ) -> dict[str, Any]:
        sess = _resolve_session(request, response)
        sess.pace_state = "active"

        if payload.track == "build-week-routes":
            questions = {
                q["question_id"]: q for q in loaded_catalog.build_week_lesson["drill_questions"]
            }
            q = questions.get(payload.item_id)
            if q is None:
                raise HTTPException(status_code=404, detail="Unknown Build Week question.")
            ans = str(payload.answer or "").strip()
            expected = str(q["expected_answer"]).strip()
            if q["answer_choices"]:
                correct = ans.lower() == expected.lower()
            else:
                norm = ans.lower()
                correct = ("connected" in norm and "local" in norm) or (norm == expected.lower())
            result = {
                "item_id": payload.item_id,
                "correct": correct,
                "explanation": q["explanation"],
                "supporting_citation_ids": q["supporting_citation_ids"],
                "feedback": (
                    f"Correct! {q['explanation']}" if correct else f"Review: {q['explanation']}"
                ),
            }
            sess.build_week_results[payload.item_id] = result
            sess.consecutive_misses = 0 if correct else (sess.consecutive_misses + 1)
            sess.add_event(
                "drill_master",
                f"Build Week {payload.item_id}: {'correct' if correct else 'needs review'}.",
                level="ok" if correct else "warn",
            )
            sess.record_profile_snapshot(loaded_catalog, f"build_week:{payload.item_id}")
            return {"result": result, "session": sess.to_dict(loaded_catalog)}

        item = loaded_catalog.all_items_by_id.get(payload.item_id)
        if item is None:
            raise HTTPException(status_code=404, detail="Unknown Objective 2.2 item.")
        graded = grade_objective_item(item, payload.answer)
        sess.item_results[payload.item_id] = graded
        sess.consecutive_misses = 0 if graded["correct"] else (sess.consecutive_misses + 1)
        outcome_label = (
            "INJECTION FLAGGED"
            if graded["injection_flagged"]
            else ("correct" if graded["correct"] else "misconception logged")
        )
        sess.add_event(
            "drill_master",
            f"Objective 2.2 item #{item['ordinal']} ({graded['facet']}): {outcome_label}.",
            level="denied"
            if graded["injection_flagged"]
            else ("ok" if graded["correct"] else "warn"),
        )
        sess.record_profile_snapshot(loaded_catalog, f"item:{item['ordinal']}")
        return {"result": graded, "session": sess.to_dict(loaded_catalog)}

    @app.post("/api/lab/command")
    def run_lab_command(
        payload: LabCommandRequest, request: Request, response: Response
    ) -> dict[str, Any]:
        sess = _resolve_session(request, response)
        sess.pace_state = "active"
        if payload.reset:
            sess.lab.reset()
            sess.add_event("lab_coach", "Reset LAB-SW1/LAB-SW2 clean-room lab to starting hash.")
            sess.record_profile_snapshot(loaded_catalog, "lab:reset")
            return {"entry": None, "session": sess.to_dict(loaded_catalog)}

        entry = sess.lab.execute(payload.command)
        if entry["status"] == "denied":
            sess.add_event("lab_coach", f"Blocked forbidden CLI token: {payload.command}", "denied")
        elif payload.command.strip().lower() == "submit solution":
            grade = sess.lab.submitted_grade or {}
            sess.consecutive_misses = 0 if grade.get("passed") else (sess.consecutive_misses + 1)
            sess.add_event(
                "lab_coach",
                f"Submitted trunk lab -> {grade.get('total', 0)}/100 "
                f"({'PASSED' if grade.get('passed') else 'INCOMPLETE'}).",
                "ok" if grade.get("passed") else "warn",
            )
            sess.record_profile_snapshot(loaded_catalog, "lab:submit")
        elif len(sess.lab.history) in {1, 6, 12}:
            sess.record_profile_snapshot(loaded_catalog, f"lab:cmd_{len(sess.lab.history)}")
        return {"entry": entry, "session": sess.to_dict(loaded_catalog)}

    @app.post("/api/router/evaluate")
    def evaluate_router(
        payload: RouterEvalRequest, request: Request, response: Response
    ) -> dict[str, Any]:
        sess = _resolve_session(request, response)
        try:
            decision = evaluate_route_policy(
                privacy_classification=payload.privacy_classification,
                deterministic_capable=payload.deterministic_capable,
                requires_reasoning=payload.requires_reasoning,
                requires_vision=payload.requires_vision,
                local_provider_available=payload.local_provider_available,
                hosted_provider_available=payload.hosted_provider_available,
                daily_limit_usd=payload.daily_limit_usd,
                auto_call_limit_usd=payload.auto_call_limit_usd,
                local_only=payload.local_only,
            )
        except (ValueError, ArithmeticError) as exc:
            raise HTTPException(
                status_code=400, detail=f"Invalid routing parameters: {exc}"
            ) from exc

        sess.last_router_decision = decision
        detail = decision["error_type"] or decision["capability_profile"] or "tier0"
        sess.add_event(
            "deterministic_router",
            f"Evaluated route -> {decision['outcome']} ({detail}).",
            level="denied" if decision["status"] == "denied" else "ok",
        )
        return {"decision": decision, "session": sess.to_dict(loaded_catalog)}

    @app.get("/api/export/quizlet.csv")
    def export_quizlet(request: Request, response: Response) -> Response:
        sess = _resolve_session(request, response)
        csv_text = sess.export_quizlet_csv(loaded_catalog)
        resp = PlainTextResponse(
            content=csv_text,
            media_type="text/csv; charset=utf-8",
            headers={
                "Content-Disposition": "attachment; filename=personal-lms-objective-2.2-quizlet.csv"
            },
        )
        _set_session_cookie(resp, request, sess.session_id)
        return resp

    @app.get("/api/export/lab-closeout.md")
    def export_lab_closeout(request: Request, response: Response) -> Response:
        sess = _resolve_session(request, response)
        md_text = sess.export_lab_closeout_md()
        resp = PlainTextResponse(
            content=md_text,
            media_type="text/markdown; charset=utf-8",
            headers={"Content-Disposition": "attachment; filename=redacted-trunk-lab-closeout.md"},
        )
        _set_session_cookie(resp, request, sess.session_id)
        return resp

    return app


def main() -> None:
    """CLI entrypoint binding ``0.0.0.0:$PORT`` for Cloud Run or local preview."""
    import uvicorn

    host = os.environ.get("HOST", "0.0.0.0")
    port = int(os.environ.get("PORT", "8080"))
    uvicorn.run(create_app(), host=host, port=port, log_level="info")
