"""Deterministic coordinator and evidence verifier for the multi-agent strategy."""
import re
from dataclasses import dataclass

SHAP = "explain_shap"
RAG = "explain_rag"
CF = "explain_counterfactual"

ROUTES = (
    (CF, r"\b(change|changes|shift|different|counterfactual|alter|rewrite|wording)\b"),
    (RAG, r"\b(symptom|symptoms|themes?|patterns?|domain knowledge|behaviou?r)\b"),
    (SHAP, r"\b(words?|phrases?|features?|prediction|result)\b"),
)
BROAD = r"\b(overall|comprehensive|complete|multiple perspectives|all evidence)\b"


def coordinate(question, allowed, tried):
    """Select an allowlisted specialist for each interpretation of the question."""
    query = question.casefold()
    if re.search(BROAD, query):
        ranked = [SHAP, RAG, CF]
    else:
        ranked = [tool for tool, pattern in ROUTES if re.search(pattern, query)]
        if CF in ranked and not re.search(r"\b(words|phrases|features)\b", query):
            ranked = [tool for tool in ranked if tool != SHAP]
        if RAG in ranked and not re.search(r"\b(words?|phrases?|features?)\b", query):
            ranked = [tool for tool in ranked if tool != SHAP]
    return next((tool for tool in (ranked or [SHAP]) if tool in allowed and tool not in tried), "finish")


@dataclass(frozen=True)
class Claim:
    evidence_id: str
    tool: str
    text: str


def specialist_claims(evidence):
    claims = []
    for tool, payload in evidence.items():
        data = payload["data"]
        items = []
        if tool == SHAP:
            items = [(token.get("token"), 'The model attribution highlighted "{}".')
                     for token in data.get("risk_tokens", ())]
        elif tool == RAG:
            items = [(doc.get("symptom_name"), 'The retrieved knowledge base matched the theme "{}".')
                     for doc in data.get("retrieved_docs", ())]
        elif tool == CF:
            best = data.get("best_cf") or {}
            if best.get("flip_success"):
                items = [(best.get("text"), 'The model prediction changed for the tested rewrite "{}".')]
        for index, (fact, template) in enumerate(items[:3], 1):
            if isinstance(fact, str) and fact.strip():
                fact = " ".join(fact.split())[:400]
                claims.append(Claim(f"{tool}:{index}", tool, template.format(fact)))
    return claims


def score_claims(answer, evidence):
    """Conservative exact-claim rubric shared by both benchmark strategies."""
    supported = {claim.text for claim in specialist_claims(evidence)}
    unmatched = answer.strip()
    hits = 0
    for claim in supported:
        if claim in unmatched:
            hits += 1
            unmatched = unmatched.replace(claim, "", 1)
    unmatched = re.sub(r"\[explain_[a-z]+:\d+\]", "", unmatched).strip()
    remainder = [part for part in re.split(r"\n+|(?<=[.!?])\s+", unmatched) if part.strip()]
    return {"supported": hits, "scored": hits + len(remainder)}


def verify(answer, evidence):
    """Accept an exact supported answer or repair it once using specialist evidence."""
    claims = specialist_claims(evidence)
    if not claims:
        return ("No supported explanation was available for this passage.", [], "abstained")
    lookup = {claim.text: claim for claim in claims}
    # Structured claims use one exact specialist sentence per line.
    submitted = [line.strip() for line in answer.splitlines() if line.strip()]
    if submitted and all(line in lookup for line in submitted):
        chosen = [lookup[line] for line in dict.fromkeys(submitted)]
        status = "verified"
    else:
        chosen = claims
        status = "repaired"
    text = "\n".join(f"{claim.text} [{claim.evidence_id}]" for claim in chosen)
    return (text, [claim.evidence_id for claim in chosen], status)
