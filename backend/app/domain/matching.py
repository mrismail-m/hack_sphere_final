"""Item matching (arch §7.2-7.5, FR-3.x): candidates -> hybrid score -> decision.

Rule of the shop: never guess money. A price-differing choice with no clear winner becomes one question with
code-computed prices; same-price candidates are picked silently.
"""
from dataclasses import dataclass, field

from rapidfuzz import fuzz, utils
from sqlmodel import Session, or_, select

from backend.app.config import thresholds, units
from backend.app.domain.memory import HistoryLine, history_ref, history_shares, recent_skus
from backend.app.domain.normalizer import EDGE_WORDS, normalize, phonetic_key
from backend.app.domain.pricing import current_price_paisa
from backend.app.domain.stock import available_base
from backend.app.models import Alias, Product

AUTO, SILENT, ASK, DID_YOU_MEAN, UNKNOWN = "auto", "silent", "ask", "did_you_mean", "unknown"
UNKNOWN_ITEM = "UNKNOWN_ITEM"
AMBIGUOUS_ITEM = "AMBIGUOUS_ITEM"
HISTORY_REF_NOT_FOUND = "HISTORY_REF_NOT_FOUND"


@dataclass
class Candidate:
    sku: str
    name: str
    sale_unit: str
    price_paisa: int | None
    in_stock: bool
    exact: bool = False           # a catalog alias matched
    specific: bool = False        # ...and that alias belongs to this SKU only (a variant or brand word)
    owner_customer: float = 0.0   # owner-correction bonus, this customer
    owner_global: float = 0.0
    negative: bool = False        # owner said "not this one" for this alias
    fuzzy: float = 0.0            # 0-100
    history: float = 0.0          # 0-1 share within its group
    score: float = 0.0


@dataclass
class MatchResult:
    decision: str                 # auto | silent | ask | did_you_mean | unknown
    sku: str | None
    method: str | None            # alias | owner_alias | fuzzy | history
    score: float | None
    candidates: list[Candidate] = field(default_factory=list)  # options to show (usual first)
    flags: list[str] = field(default_factory=list)
    history_line: HistoryLine | None = None

    @property
    def needs_question(self) -> bool:
        return self.decision in (ASK, DID_YOU_MEAN, UNKNOWN)


def _cfg() -> dict:
    return thresholds().get("matching") or {}


def _keys(text: str) -> set[str]:
    return set(phonetic_key(text).split())


def _alias_hits(text_norm: str, text_keys: set[str], a: Alias) -> bool:
    """Whole phrase equals the alias, or every alias token appears in the phrase (by phonetic key)."""
    if a.alias_norm == text_norm or a.phonetic_key == phonetic_key(text_norm):
        return True
    alias_keys = set(a.phonetic_key.split())
    return bool(alias_keys) and alias_keys <= text_keys


def _fuzzy(text_norm: str, choice: str) -> float:
    a, b = utils.default_process(text_norm), utils.default_process(choice)
    if not a or not b:
        return 0.0
    plain = max(fuzz.token_set_ratio(a, b), fuzz.partial_ratio(a, b) if len(a) >= 4 else 0)
    phon = fuzz.ratio(phonetic_key(a), phonetic_key(b))
    return float(max(plain, phon))


def _candidates(session: Session, item: str, customer_id: str) -> tuple[dict[str, Candidate], set[str]]:
    """Stages 1-2: exact/owner alias hits + RapidFuzz >= fuzzy_min. Returns candidates and the phrase tokens
    no candidate explains (e.g. "broken" in "broken chawal")."""
    text_norm = normalize(item)
    text_keys = _keys(text_norm)
    products = {p.sku: p for p in session.exec(select(Product).where(Product.active == True)).all()}  # noqa: E712
    aliases = session.exec(select(Alias).where(
        Alias.sku.in_(list(products)), or_(Alias.customer_id == None, Alias.customer_id == customer_id)  # noqa: E711
    )).all()
    catalog_owners: dict[str, set[str]] = {}
    for a in aliases:
        if a.source == "catalog":
            catalog_owners.setdefault(a.alias_norm, set()).add(a.sku)

    cands: dict[str, Candidate] = {}

    def cand(sku: str) -> Candidate:
        if sku not in cands:
            p = products[sku]
            cands[sku] = Candidate(sku, p.name_en, p.sale_unit, current_price_paisa(session, sku),
                                   available_base(session, sku) > 0)
        return cands[sku]

    explained: set[str] = set()
    fuzzy_min = _cfg().get("fuzzy_min", 70)
    for a in aliases:
        if _alias_hits(text_norm, text_keys, a):
            c = cand(a.sku)
            if a.weight < 0:
                c.negative = True
                continue
            explained |= set(a.phonetic_key.split())
            if a.source == "catalog":
                c.exact = True
                c.specific = c.specific or len(catalog_owners.get(a.alias_norm, ())) == 1
            else:  # owner / auto (promoted) correction; bonus scales with confirmations (arch §7.3)
                bonus = min(1.0, max(a.hits, 1) / 3)
                if a.customer_id:
                    c.owner_customer = max(c.owner_customer, bonus)
                else:
                    c.owner_global = max(c.owner_global, bonus)
        score = _fuzzy(text_norm, a.alias_norm)
        if score >= fuzzy_min:
            c = cand(a.sku)
            c.fuzzy = max(c.fuzzy, score)
    for sku in list(cands):
        if cands[sku].negative:
            del cands[sku]
    # A phrase token found in a candidate's own product name also counts as explained.
    for c in cands.values():
        explained |= _keys(c.name)
    edge = {phonetic_key(w) for w in EDGE_WORDS}
    unexplained = {t for t in text_keys if t not in explained and t not in edge and not t[0].isdigit()}
    return cands, unexplained


def _score(c: Candidate) -> float:
    w = _cfg().get("weights") or {}
    return (w.get("exact_alias", 1.0) * c.exact
            + w.get("owner_customer", 0.6) * c.owner_customer
            + w.get("owner_global", 0.4) * c.owner_global
            + w.get("fuzzy", 0.35) * c.fuzzy / 100
            + w.get("history", 0.4) * c.history
            + w.get("in_stock", 0.1) * c.in_stock)


def _method(c: Candidate) -> str:
    if c.owner_customer or c.owner_global:
        return "owner_alias"
    if c.specific:
        return "alias"
    if c.history:
        return "history"
    return "alias" if c.exact else "fuzzy"


def _options(cands: list[Candidate]) -> list[Candidate]:
    """Usual first, then score; capped at the WhatsApp list limit."""
    return sorted(cands, key=lambda c: (-c.history, -c.score, c.name))[: _cfg().get("max_options", 10)]


def _catalog_options(session: Session) -> list[Candidate]:
    products = session.exec(select(Product).where(Product.active == True).order_by(Product.name_en)).all()  # noqa: E712
    return [Candidate(p.sku, p.name_en, p.sale_unit, current_price_paisa(session, p.sku),
                      available_base(session, p.sku) > 0) for p in products][: _cfg().get("max_options", 10)]


def _group_skus(session: Session, skus: set[str]) -> set[str]:
    groups = {p.group_key for p in session.exec(select(Product).where(Product.sku.in_(list(skus)))).all() if p.group_key}
    if not groups:
        return skus
    return skus | set(session.exec(select(Product.sku).where(Product.group_key.in_(list(groups)))).all())


def match_item(session: Session, item: str, customer_id: str, brand: str | None = None,
               is_history_ref: bool = False) -> MatchResult:
    cands, unexplained = _candidates(session, item, customer_id)
    if brand:
        b = normalize(brand)
        branded = {s: c for s, c in cands.items() if _keys(b) <= _keys(c.name) or _fuzzy(b, c.name) >= 85}
        if not branded:  # the brand word may itself be a catalog alias
            branded = {s: c for s, c in _candidates(session, brand, customer_id)[0].items() if s in cands} or {}
        if branded:
            cands = branded
            if len(cands) == 1:
                next(iter(cands.values())).specific = True
    if not cands:
        return MatchResult(UNKNOWN, None, None, None, _catalog_options(session), [UNKNOWN_ITEM])

    flags: list[str] = []
    if is_history_ref:  # FR-2.2: SQL picks the item and quantity, never the LLM
        hl = history_ref(session, customer_id, _group_skus(session, set(cands)))
        if hl:
            c = cands.get(hl.sku)
            return MatchResult(AUTO, hl.sku, "history", c.score if c else None, [c] if c else [], [], hl)
        flags.append(HISTORY_REF_NOT_FOUND)

    for sku, share in history_shares(session, customer_id, list(cands)).items():
        cands[sku].history = share
    for c in cands.values():
        c.score = round(_score(c), 4)
    ranked = sorted(cands.values(), key=lambda c: -c.score)
    top = ranked[0]
    runner = ranked[1].score if len(ranked) > 1 else 0.0

    has_owner = bool(top.owner_customer or top.owner_global)
    if unexplained and top.exact and not has_owner:
        # "broken chawal": the group exists but this variant does not -> say so and offer the group.
        return MatchResult(UNKNOWN, None, None, None, _options(ranked), [*flags, UNKNOWN_ITEM])

    if not (top.exact or has_owner or top.history):
        # Only fuzzy evidence (typo): one yes/no suggestion if clearly ahead, else a list (arch §7.5 step 4).
        s = thresholds().get("suggest") or {}
        lead = (top.fuzzy - (ranked[1].fuzzy if len(ranked) > 1 else 0)) / 100
        if top.fuzzy / 100 >= s.get("min_similarity", 0.8) and lead >= s.get("min_lead", 0.1):
            return MatchResult(DID_YOU_MEAN, top.sku, "fuzzy", top.score, [top], flags)
        return MatchResult(ASK, None, None, None, _options(ranked), [*flags, AMBIGUOUS_ITEM])

    gap = _cfg().get("auto_gap", 0.25)
    if top.specific or has_owner or len(ranked) == 1 or top.score - runner >= gap:
        return MatchResult(AUTO, top.sku, _method(top), top.score, [top], flags)

    close = [c for c in ranked if top.score - c.score < gap]
    if len({(c.price_paisa, c.sale_unit) for c in close}) == 1:
        return MatchResult(SILENT, top.sku, _method(top), top.score, [top], flags)  # FR-3.3: price same
    return MatchResult(ASK, None, None, None, _options(close), [*flags, AMBIGUOUS_ITEM])


def candidate_names(session: Session, text: str, customer_id: str, k: int = 10) -> list[str]:
    """Product names for the extraction prompt: fuzzy hits for the message's words plus the customer's recent
    items. Names only, never prices (agents.md §4.3)."""
    text_norm = normalize(text)
    tokens = text_norm.split()
    phrases = {text_norm, *tokens, *(" ".join(tokens[i:i + 2]) for i in range(len(tokens) - 1))}
    products = {p.sku: p for p in session.exec(select(Product).where(Product.active == True)).all()}  # noqa: E712
    aliases = session.exec(select(Alias).where(
        Alias.sku.in_(list(products)), or_(Alias.customer_id == None, Alias.customer_id == customer_id),  # noqa: E711
        Alias.weight > 0)).all()
    best: dict[str, float] = {}
    fuzzy_min = _cfg().get("fuzzy_min", 70)
    for a in aliases:
        for ph in phrases:
            if len(ph) < 3:
                continue
            s = _fuzzy(ph, a.alias_norm)
            if s >= fuzzy_min and s > best.get(a.sku, 0):
                best[a.sku] = s
    ranked = sorted(best, key=lambda sku: -best[sku])
    for sku in recent_skus(session, customer_id):
        if sku in products and sku not in ranked:
            ranked.append(sku)
    return [products[sku].name_en for sku in ranked[:k]]


def vocabulary_terms(session: Session) -> list[str]:
    """Catalog names, aliases and brand words + unit/number words, for the Whisper prompt."""
    terms: list[str] = []
    for p in session.exec(select(Product).where(Product.active == True)).all():  # noqa: E712
        terms += [p.name_en, *(p.aliases or [])] + ([p.name_ur] if p.name_ur else [])
    table = units()
    for key in ("units", "fractions", "number_words", "multipliers"):
        terms += list((table.get(key) or {}).keys())
    terms += table.get("pack_words") or []
    return list(dict.fromkeys(t for t in terms if t))


# ---------- owner-correction learning (arch §7.6, FR-7.6) ----------

def learn_alias(session: Session, customer_id: str | None, alias_text: str, sku: str, wrong_sku: str | None,
                actor: str) -> list[str]:
    """Owner said "for this customer, X means this SKU": +1 alias for the SKU, -1 for the rejected one.

    The same correction for 2 different customers is promoted to a global alias (source 'auto').
    Returns what was learned, for the trace and the decision resolution.
    """
    norm = normalize(alias_text)
    if not norm:
        return []
    key = phonetic_key(norm)
    learned = []

    def upsert(target_sku: str, weight: int, scope: str | None, source: str) -> None:
        row = session.exec(select(Alias).where(Alias.alias_norm == norm, Alias.sku == target_sku,
                                               Alias.customer_id == scope if scope else Alias.customer_id == None,  # noqa: E711
                                               Alias.source != "catalog")).first()
        if row is None:
            session.add(Alias(alias_norm=norm, phonetic_key=key, sku=target_sku, customer_id=scope, source=source,
                              weight=weight, hits=1, created_by=actor))
        else:
            row.weight, row.hits, row.source = weight, row.hits + 1, source
            session.add(row)
        learned.append(f"{'+' if weight > 0 else '-'}{norm}->{target_sku}@{scope or 'global'}")

    upsert(sku, 1, customer_id, "owner")
    if wrong_sku and wrong_sku != sku:
        upsert(wrong_sku, -1, customer_id, "owner")
    session.flush()
    teachers = {a.customer_id for a in session.exec(select(Alias).where(
        Alias.alias_norm == norm, Alias.sku == sku, Alias.source == "owner", Alias.weight > 0,
        Alias.customer_id != None)).all()}  # noqa: E711
    if len(teachers) >= 2:
        upsert(sku, 1, None, "auto")
    return learned


def confirm_owner_aliases(session: Session, customer_id: str, used: list[tuple[str | None, str]]) -> None:
    """Each confirmed order that used an owner alias makes it stronger (hits -> bigger bonus, arch §7.3)."""
    for source_text, sku in used:
        norm = normalize(source_text or "")
        for a in session.exec(select(Alias).where(Alias.sku == sku, Alias.source.in_(("owner", "auto")),
                                                  Alias.weight > 0,
                                                  or_(Alias.customer_id == customer_id, Alias.customer_id == None))  # noqa: E711
                              ).all():
            if a.alias_norm and a.alias_norm in norm:
                a.hits += 1
                session.add(a)
