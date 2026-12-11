"""Bounded agentic workflow (report Table 3-3 / 3-4).

Six specialised components run in a fixed, auditable sequence. Only deterministic
checks decide whether a recommendation may be shown; every step is written to
AGENT_TRACE_LOG. Outcomes: verified | fallback_a | fallback_b | fallback_c.
"""
import datetime, json, os
from dataclasses import dataclass, field
from sqlalchemy.orm import Session
from ..db import (WasteCategory, RecyclingRule, InformationSource, Recommendation,
                  AgentTraceLog, Region)

_CONFIG_PATH = os.path.join(os.path.dirname(__file__), "..", "..", "..", "model", "config.json")

def _config() -> dict:
    try:
        with open(_CONFIG_PATH) as f:
            return json.load(f)
    except OSError:
        return {}

CONFIDENCE_THRESHOLD = float(_config().get("tau", 0.60))
STALE_DAYS = int(_config().get("stale_days", 365))

def _today() -> datetime.date:
    return datetime.datetime.now(datetime.timezone.utc).date()

@dataclass
class Ctx:
    db: Session
    recommendation: Recommendation
    traces: list = field(default_factory=list)

    def log(self, agent: str, step: int, decision: str, detail: str = ""):
        self.traces.append(AgentTraceLog(
            recommendation_id=self.recommendation.recommendation_id,
            agent_name=agent, step_order=step, decision=decision, detail=detail[:2000]))

# ---------------------------------------------------------------- 1. gate
def confidence_scope_gate(ctx: Ctx, label: str, confidence: float) -> WasteCategory | None:
    cat = ctx.db.query(WasteCategory).filter_by(category_key=label).first()
    supported = bool(cat and cat.is_supported and cat.active)
    if not supported:
        ctx.log("ConfidenceScopeGate", 1, "fallback_a",
                f"class '{label}' is not in the supported set")
        return None
    if confidence < CONFIDENCE_THRESHOLD:
        ctx.log("ConfidenceScopeGate", 1, "fallback_a",
                f"confidence {confidence:.3f} < tau {CONFIDENCE_THRESHOLD}")
        return None
    ctx.log("ConfidenceScopeGate", 1, "proceed",
            f"confidence {confidence:.3f} >= tau {CONFIDENCE_THRESHOLD}; class '{label}' supported")
    return cat

# ---------------------------------------------------------------- 2. retrieval
def knowledge_retrieval(ctx: Ctx, cat: WasteCategory, region_id: int | None):
    """Prefer a current local rule when a region is supplied; else a current general rule."""
    q = ctx.db.query(RecyclingRule).filter_by(category_id=cat.category_id, active=True)

    def current(rule):
        return (_today() - rule.last_verified_date).days <= STALE_DAYS

    chosen, stale_seen, scope = None, False, None
    if region_id:
        local = [r for r in q.filter_by(region_id=region_id, scope_level="local").all()]
        fresh = [r for r in local if current(r)]
        if fresh:
            chosen, scope = fresh[0], "local"
        elif local:
            stale_seen = True
    if not chosen:
        general = [r for r in q.filter_by(scope_level="general").all()]
        fresh = [r for r in general if current(r)]
        if fresh:
            chosen, scope = fresh[0], "general"
        elif general:
            stale_seen = True
    if chosen:
        src = ctx.db.get(InformationSource, chosen.source_id)
        ctx.log("KnowledgeRetrieval", 2, "rule_found",
                f"rule_id={chosen.rule_id} scope={scope} source_id={chosen.source_id} "
                f"verified={chosen.last_verified_date} url={'set' if src and src.url else 'missing'}")
    else:
        ctx.log("KnowledgeRetrieval", 2, "fallback_b",
                "no current applicable rule" + (" (only stale rules exist)" if stale_seen else ""))
    return chosen, scope, stale_seen

# ---------------------------------------------------------------- 3. recommendation
def recommendation_agent(ctx: Ctx, rule: RecyclingRule, scope: str) -> dict:
    """Draft strictly from the retrieved rule's fields; adds nothing."""
    draft = {
        "rule_id": rule.rule_id,
        "scope": scope,
        "acceptance_status": rule.acceptance_status,
        "text_en": rule.disposal_action_en,
        "text_ar": rule.disposal_action_ar,
        "prep_en": rule.preparation_en or "",
        "prep_ar": rule.preparation_ar or "",
    }
    ctx.log("RecommendationAgent", 3, "drafted",
            f"draft from rule_id={rule.rule_id}, scope={scope}, status={rule.acceptance_status}")
    return draft

# ---------------------------------------------------------------- 4. verification
ALLOWED_STATUS = {"recyclable", "recyclable_with_prep", "check_locally", "not_recyclable", "compost"}

def verification_agent(ctx: Ctx, draft: dict, rule: RecyclingRule, scope: str) -> tuple[bool, str]:
    problems = []
    if draft["text_en"] != rule.disposal_action_en or draft["text_ar"] != rule.disposal_action_ar:
        problems.append("draft text differs from the retrieved rule")
    src = ctx.db.get(InformationSource, rule.source_id)
    if not src or not src.active or not src.url:
        problems.append("rule source missing or inactive")
    if scope == "local" and rule.scope_level != "local":
        problems.append("scope overstated: local claim from a general rule")
    if (_today() - rule.last_verified_date).days > STALE_DAYS:
        problems.append("rule is stale")
    if rule.acceptance_status not in ALLOWED_STATUS:
        problems.append(f"unknown acceptance_status '{rule.acceptance_status}'")
    if problems:
        ctx.log("VerificationAgent", 4, "rejected", "; ".join(problems))
        return False, "; ".join(problems)
    ctx.log("VerificationAgent", 4, "approved",
            f"draft matches rule_id={rule.rule_id}; source traceable; scope={scope}; rule current")
    return True, ""

# ---------------------------------------------------------------- 5. explanation
def explanation_generator(ctx: Ctx, cat: WasteCategory, confidence: float, draft: dict,
                          src: InformationSource) -> dict:
    en = (f"The image was classified as {cat.name_en} with {confidence:.0%} confidence. "
          f"This is {draft['scope']} guidance based on a verified rule from {src.publisher}, "
          f"last checked on {src.last_verified_date.isoformat()}.")
    ar = (f"صُنِّفت الصورة كـ«{cat.name_ar}» بثقة {confidence:.0%}. "
          f"هذه إرشادات {('محلية' if draft['scope'] == 'local' else 'عامة')} مستندة إلى قاعدة موثقة من {src.publisher}، "
          f"آخر تحقق بتاريخ {src.last_verified_date.isoformat()}.")
    ctx.log("ExplanationGenerator", 5, "explained", "explanation drafted from approved recommendation and rule")
    return {"en": en, "ar": ar}

# ---------------------------------------------------------------- 6. fallback
def fallback_handler(ctx: Ctx, reason: str, step: int = 6):
    messages = {
        "low_confidence": {
            "en": "The image is not clear enough for a reliable classification. Please retake the photo in good light, with a single item filling most of the frame, and try again. No disposal advice is given for uncertain results.",
            "ar": "الصورة غير واضحة بما يكفي لتصنيف موثوق. أعد التصوير في إضاءة جيدة مع عنصر واحد يملأ معظم الإطار ثم حاول مجددًا. لا تُقدَّم أي نصيحة تخلّص عند عدم اليقين."},
        "unsupported_class": {
            "en": "This item does not belong to the categories the system supports. No disposal advice can be given.",
            "ar": "هذا العنصر لا ينتمي إلى الفئات التي يدعمها النظام. لا يمكن تقديم نصيحة تخلّص."},
        "no_rule": {
            "en": "The item was classified, but no current verified disposal rule is available for it. Only general guidance can be shown; local acceptance cannot be verified.",
            "ar": "تم تصنيف العنصر، لكن لا توجد قاعدة تخلّص موثقة وحديثة له. يمكن عرض إرشاد عام فقط، ولا يمكن التحقق من القبول المحلي."},
        "verification_failed": {
            "en": "The recommendation failed the verification check and was withheld. The case has been flagged for administrator review.",
            "ar": "فشلت التوصية في فحص التحقق فحُجبت. سُجِّلت الحالة لمراجعة المسؤول."},
    }
    m = messages[reason]
    ctx.log("FallbackHandler", step, reason, m["en"])
    return m

# ---------------------------------------------------------------- orchestrator
def run_workflow(db: Session, recommendation: Recommendation, label: str,
                 confidence: float, region_id: int | None = None) -> Recommendation:
    ctx = Ctx(db=db, recommendation=recommendation)
    cat = confidence_scope_gate(ctx, label, confidence)
    if cat is None:
        reason = "unsupported_class" if not ctx.db.query(WasteCategory).filter_by(category_key=label, is_supported=True, active=True).first() else "low_confidence"
        m = fallback_handler(ctx, reason)
        recommendation.outcome_type = "fallback_a"
        recommendation.reason_code = reason
        recommendation.verification_status = "not_applicable"
        recommendation.recommendation_text_en, recommendation.recommendation_text_ar = m["en"], m["ar"]
        _flush(ctx)
        return recommendation

    rule, scope, stale_seen = knowledge_retrieval(ctx, cat, region_id)
    if rule is None:
        m = fallback_handler(ctx, "no_rule")
        recommendation.outcome_type = "fallback_b"
        recommendation.reason_code = "stale_rules" if stale_seen else "no_rule"
        recommendation.verification_status = "not_applicable"
        recommendation.recommendation_text_en, recommendation.recommendation_text_ar = m["en"], m["ar"]
        _flush(ctx)
        return recommendation

    draft = recommendation_agent(ctx, rule, scope)
    ok, why = verification_agent(ctx, draft, rule, scope)
    if not ok:
        m = fallback_handler(ctx, "verification_failed")
        recommendation.outcome_type = "fallback_c"
        recommendation.reason_code = why[:250]
        recommendation.verification_status = "rejected"
        recommendation.flagged_for_admin = True
        recommendation.recommendation_text_en, recommendation.recommendation_text_ar = m["en"], m["ar"]
        _flush(ctx)
        return recommendation

    src = db.get(InformationSource, rule.source_id)
    expl = explanation_generator(ctx, cat, confidence, draft, src)
    recommendation.outcome_type = "verified"
    recommendation.rule_id = rule.rule_id
    recommendation.verification_status = "approved"
    recommendation.recommendation_text_en = draft["text_en"] + ((" " + draft["prep_en"]) if draft["prep_en"] else "")
    recommendation.recommendation_text_ar = draft["text_ar"] + ((" " + draft["prep_ar"]) if draft["prep_ar"] else "")
    recommendation.explanation_en, recommendation.explanation_ar = expl["en"], expl["ar"]
    _flush(ctx)
    return recommendation

def _flush(ctx: Ctx):
    ctx.db.add_all(ctx.traces)
    ctx.db.commit()
