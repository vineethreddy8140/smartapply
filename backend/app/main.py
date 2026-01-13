from __future__ import annotations

from fastapi import FastAPI, UploadFile, File, Form, Body, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from .settings import settings
from .parse import extract_resume_text
from .ai import resume_to_json, jd_to_json, canonicalize_items
from .scoring import compute_score, response_likelihood_estimate
allow_origins=[
  "http://localhost:3000",
  "https://smartapply-ten.vercel.app",
]


app = FastAPI(title="SmartApply API", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # tighten later
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def dedupe_preserve_order(items: list[str]) -> list[str]:
    seen = set()
    out = []
    for x in items or []:
        k = (x or "").strip()
        if not k:
            continue
        kk = k.lower()
        if kk in seen:
            continue
        seen.add(kk)
        out.append(k)
    return out


@app.get("/health")
def health():
    return {"ok": True}


@app.post("/resume/extract")
async def resume_extract(file: UploadFile = File(...)):
    data = await file.read()
    try:
        text = extract_resume_text(file.filename, data)
        if len(text) < settings.MIN_TEXT_CHARS:
            raise ValueError("Resume content too short.")

        resume = resume_to_json(text[: settings.MAX_TEXT_CHARS])

        # canonicalize + dedupe skills
        skills = resume.get("skills") or []
        mapping = canonicalize_items(skills)
        resume["skills"] = [mapping.get(x, x) for x in skills]
        resume["skills"] = dedupe_preserve_order(resume["skills"])

        return {"resume": resume}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/jd/extract-text")
def jd_extract_text(jd_text: str = Body(..., media_type="text/plain")):
    try:
        if len((jd_text or "").strip()) < 50:
            raise ValueError("JD too short")

        jd = jd_to_json(jd_text[: settings.MAX_TEXT_CHARS])

        # canonicalize JD items
        must_items = [x.get("item") for x in (jd.get("must_have") or []) if isinstance(x, dict)]
        nice_items = [x.get("item") for x in (jd.get("nice_to_have") or []) if isinstance(x, dict)]

        must_map = canonicalize_items([x for x in must_items if x])
        nice_map = canonicalize_items([x for x in nice_items if x])

        new_must = []
        for r in (jd.get("must_have") or []):
            if not isinstance(r, dict) or "item" not in r:
                continue
            item = r["item"]
            new_must.append({"item": must_map.get(item, item), "importance": r.get("importance", "supporting")})

        new_nice = []
        for r in (jd.get("nice_to_have") or []):
            if not isinstance(r, dict) or "item" not in r:
                continue
            item = r["item"]
            new_nice.append({"item": nice_map.get(item, item), "importance": r.get("importance", "supporting")})

        jd["must_have"] = new_must
        jd["nice_to_have"] = new_nice

        return {"jd": jd}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/analyze")
async def analyze(
    file: UploadFile = File(...),
    jd_text: str = Form(...),
):
    """
    ✅ MAIN MVP ENDPOINT:
    - user uploads resume (pdf/docx)
    - user pastes JD normal text
    - returns score + decision
    """
    data = await file.read()

    try:
        # resume -> text -> json
        resume_text = extract_resume_text(file.filename, data)
        if len(resume_text) < settings.MIN_TEXT_CHARS:
            raise ValueError("Resume content too short.")
        resume = resume_to_json(resume_text[: settings.MAX_TEXT_CHARS])

        # canonicalize + dedupe resume skills
        skills = resume.get("skills") or []
        mapping = canonicalize_items(skills)
        resume["skills"] = [mapping.get(x, x) for x in skills]
        resume["skills"] = dedupe_preserve_order(resume["skills"])

        # jd -> json
        if len((jd_text or "").strip()) < 50:
            raise ValueError("JD too short")
        jd = jd_to_json(jd_text[: settings.MAX_TEXT_CHARS])

        # canonicalize JD requirement items
        must_items = [x.get("item") for x in (jd.get("must_have") or []) if isinstance(x, dict)]
        nice_items = [x.get("item") for x in (jd.get("nice_to_have") or []) if isinstance(x, dict)]
        must_map = canonicalize_items([x for x in must_items if x])
        nice_map = canonicalize_items([x for x in nice_items if x])

        for r in (jd.get("must_have") or []):
            if isinstance(r, dict) and "item" in r:
                r["item"] = must_map.get(r["item"], r["item"])

        for r in (jd.get("nice_to_have") or []):
            if isinstance(r, dict) and "item" in r:
                r["item"] = nice_map.get(r["item"], r["item"])

        # score
        result = compute_score(resume, jd)
        result["response_likelihood_estimate"] = response_likelihood_estimate(result["match_score"])

        # optional debug samples (helps you trust the pipeline)
        result["canonical_resume_skills_sample"] = (resume.get("skills") or [])[:25]
        result["must_have_sample"] = (jd.get("must_have") or [])[:15]
        result["nice_to_have_sample"] = (jd.get("nice_to_have") or [])[:15]

        return {"resume": resume, "jd": jd, "result": result}

    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))
