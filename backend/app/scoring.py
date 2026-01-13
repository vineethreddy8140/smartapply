from __future__ import annotations

from typing import Dict, List, Tuple


def norm(s: str) -> str:
    return " ".join((s or "").lower().strip().split())


def importance_weight(importance: str) -> float:
    imp = norm(importance)
    if imp == "core":
        return 3.0
    if imp == "supporting":
        return 2.0
    if imp == "tooling":
        return 1.0
    return 1.5


def infer_implied_matches(resume_skills_norm: set, req_item_norm: str) -> bool:
    """
    Role-agnostic heuristics to avoid punishing candidates for implied concepts.
    req_item_norm is already normalized (lowercase).
    """
    # -------- Core engineering concepts (often implied) --------
    if req_item_norm in {"oop", "object-oriented programming", "design patterns", "mvc"}:
        language_signals = {"java", "python", "javascript", "typescript", "c#", "c++", "go", "ruby", "php", "kotlin"}
        framework_signals = {"spring", "django", "flask", "react", "angular", "vue", "node.js", "express", ".net", "dotnet"}
        return bool((resume_skills_norm & language_signals) and (resume_skills_norm & framework_signals))

    # Microservices implied if docker/k8s present
    if req_item_norm == "microservices":
        return ("microservices" in resume_skills_norm) or ("docker" in resume_skills_norm) or ("kubernetes" in resume_skills_norm)

    # REST implied if postman/api present
    if req_item_norm in {"rest", "rest api", "restful", "restful api"}:
        return ("rest" in resume_skills_norm) or ("api" in resume_skills_norm) or ("postman" in resume_skills_norm)

    # -------- Databases --------
    # Databases (generic): imply if sql or common db present
    if req_item_norm in {"database", "databases"}:
        db_signals = {"sql", "postgresql", "mysql", "mongodb", "oracle", "sqlite", "mariadb", "dynamodb"}
        return bool(resume_skills_norm & db_signals)

    # MySQL family: MariaDB should count
    if req_item_norm == "mysql":
        return "mariadb" in resume_skills_norm

    # PostgreSQL: "postgres" alias (if it ever appears)
    if req_item_norm == "postgresql":
        return "postgres" in resume_skills_norm

    # -------- Data engineering concepts --------
    # ETL and ELT are frequently used interchangeably in screening
    if req_item_norm == "elt":
        return "etl" in resume_skills_norm
    if req_item_norm == "etl":
        return "elt" in resume_skills_norm

    # Data modeling: often implied by SQL + ETL/ELT (soft inference)
    if req_item_norm in {"data modeling", "data modelling"}:
        return ("sql" in resume_skills_norm) and (("etl" in resume_skills_norm) or ("elt" in resume_skills_norm))

    return False

def weighted_match(resume_skills_norm: set, reqs: List[Dict[str, str]]) -> Tuple[float, List[str], List[str]]:
    total = 0.0
    hit = 0.0
    missing = []
    matched = []

    for r in reqs or []:
        item = (r or {}).get("item", "")
        imp = (r or {}).get("importance", "supporting")

        k = norm(item)
        if not k:
            continue

        w = importance_weight(imp)
        total += w

        if k in resume_skills_norm or infer_implied_matches(resume_skills_norm, k):
            hit += w
            matched.append(item)
        else:
            missing.append(item)

    ratio = 0.0 if total == 0 else hit / total
    return ratio, missing[:15], matched[:15]


def compute_score(resume: Dict, jd: Dict) -> Dict:
    resume_skills = resume.get("skills") or []
    resume_skills_norm = {norm(x) for x in resume_skills if x}

    must = jd.get("must_have") or []
    nice = jd.get("nice_to_have") or []

    must_ratio, must_missing, must_matched = weighted_match(resume_skills_norm, must)
    nice_ratio, nice_missing, nice_matched = weighted_match(resume_skills_norm, nice)

    # Experience alignment (soft)
    ry = resume.get("years_experience")
    jy = jd.get("min_years_experience")
    exp_ok = None
    exp_bonus = 0.0
    if isinstance(ry, (int, float)) and isinstance(jy, (int, float)):
        exp_ok = (ry + 0.25) >= jy
        exp_bonus = 0.05 if exp_ok else -0.10

    # Seniority alignment (soft)
    rs = norm(resume.get("seniority") or "")
    js = norm(jd.get("seniority") or "")
    seniority_bonus = 0.0
    if rs and js and rs == js:
        seniority_bonus = 0.03
    elif rs and js and rs != js:
        seniority_bonus = -0.05

    overall = (must_ratio * 0.78) + (nice_ratio * 0.17) + exp_bonus + seniority_bonus
    overall = max(0.0, min(1.0, overall))
    match_score = round(overall * 100)

    # decision
    if must_ratio < 0.25:
        decision = "SKIP"
    elif match_score >= 70:
        decision = "APPLY"
    elif match_score >= 45:
        decision = "APPLY_WITH_CAUTION"
    else:
        decision = "SKIP"

    return {
        "match_score": match_score,
        "decision": decision,
        "must_have_match_pct": round(must_ratio * 100),
        "nice_to_have_match_pct": round(nice_ratio * 100),
        "missing_must_have": must_missing,
        "matched_must_have": must_matched,
        "experience_ok": exp_ok,
    }


def response_likelihood_estimate(match_score: int) -> int:
    # conservative estimate (not a promise)
    if match_score < 40:
        return 7
    if match_score < 55:
        return 14
    if match_score < 70:
        return 24
    if match_score < 80:
        return 34
    if match_score < 90:
        return 42
    return 50
