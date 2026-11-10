"""Policy retrieval and corpus management service — PRD §6.2, FR-06."""

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from order_care.db.models import PolicyClause, PolicyRelease, utc_now
from order_care.llm.config import llm_settings
from order_care.policies.embeddings import EmbeddingService
from order_care.policies.schemas import (
    CitationVerificationResult,
    PolicyClauseOutput,
    PolicySearchQuery,
)

CORPUS_PATH = (
    Path(__file__).resolve().parents[2] / "data" / "policies" / "policy_corpus.json"
)


# ponytail: stdlib one-liner parses ISO timestamp directly to UTC
def _parse_iso_utc(date_str: str) -> datetime:
    dt = datetime.fromisoformat(date_str)
    return dt if dt.tzinfo else dt.replace(tzinfo=UTC)


async def load_corpus_into_db(
    session: AsyncSession,
    corpus_path: Path = CORPUS_PATH,
    embedding_service: EmbeddingService | None = None,
) -> int:
    """Nạp toàn bộ điều khoản từ kho chính sách vào cơ sở dữ liệu."""
    if not corpus_path.exists():
        msg = f"Tệp chính sách không tồn tại: {corpus_path}"
        raise FileNotFoundError(msg)

    content_bytes = corpus_path.read_bytes()
    sha256_hash = hashlib.sha256(content_bytes).hexdigest()
    data = json.loads(content_bytes.decode("utf-8"))

    default_version = data.get("policy_version", "AMAZON-1.0")
    clauses_data = data.get("clauses", [])

    if not clauses_data:
        return 0

    clauses_by_version: dict[str, list[dict[str, Any]]] = {}
    for c in clauses_data:
        v = c.get("policy_version", default_version)
        clauses_by_version.setdefault(v, []).append(c)

    if embedding_service is None:
        embedding_service = EmbeddingService()

    total_records = 0
    for v, v_clauses in clauses_by_version.items():
        release_id = f"rel_{v.lower().replace('.', '_')}"
        eff_from_list = [_parse_iso_utc(c["effective_from"]) for c in v_clauses]
        eff_to_list = [_parse_iso_utc(c["effective_to"]) for c in v_clauses]
        earliest_eff_from = min(eff_from_list)
        latest_eff_to = max(eff_to_list)

        release = await session.get(PolicyRelease, release_id)
        if release is None:
            release = PolicyRelease(
                release_id=release_id,
                version=v,
                effective_from=earliest_eff_from,
                effective_to=latest_eff_to,
                sha256=sha256_hash,
                created_at_utc=utc_now(),
            )
            session.add(release)
            await session.flush()

        for clause_item in v_clauses:
            clause_id = clause_item["clause_id"]
            rule_id = clause_item.get("rule_ref", "POL-00")
            topic = clause_item.get("document_id", "general")

            for lang in ("vi", "en"):
                clause_pk = f"{v}_{clause_id}_{lang}"
                title = clause_item.get(f"title_{lang}") or clause_item.get("title", "")
                text_content = clause_item.get(f"text_{lang}") or clause_item.get(
                    "text", ""
                )

                existing = await session.get(PolicyClause, clause_pk)
                if existing is not None:
                    continue

                emb = await embedding_service.get_embedding(text_content)
                new_clause = PolicyClause(
                    clause_pk=clause_pk,
                    release_id=release_id,
                    clause_id=clause_id,
                    rule_id=rule_id,
                    topic=topic,
                    language=lang,
                    title=title,
                    text_content=text_content,
                    embedding=emb,
                )
                session.add(new_clause)
                total_records += 1

    await session.flush()
    return total_records


async def search_policies(
    session: AsyncSession,
    query: PolicySearchQuery,
    embedding_service: EmbeddingService | None = None,
) -> list[PolicyClauseOutput]:
    """Truy xuất điều khoản chính sách theo ngữ nghĩa và bộ lọc nghiệp vụ."""
    clean_query = query.query.strip()
    if not clean_query:
        return []

    if embedding_service is None:
        embedding_service = EmbeddingService()

    query_vector = await embedding_service.get_embedding(clean_query)

    distance_expr = PolicyClause.embedding.cosine_distance(query_vector).label(
        "distance"
    )

    stmt = (
        select(PolicyClause, PolicyRelease, distance_expr)
        .join(PolicyRelease, PolicyClause.release_id == PolicyRelease.release_id)
        .where(
            PolicyRelease.version == query.version,
            PolicyClause.language == query.language,
        )
    )

    if query.topic:
        stmt = stmt.where(PolicyClause.topic == query.topic)

    if query.business_time:
        b_time = query.business_time
        if b_time.tzinfo is None:
            b_time = b_time.replace(tzinfo=UTC)
        stmt = stmt.where(
            PolicyRelease.effective_from <= b_time,
            PolicyRelease.effective_to >= b_time,
        )

    max_search_limit = getattr(llm_settings, "policy_search_limit", 5)
    limit = min(query.limit, max_search_limit)
    stmt = stmt.order_by(distance_expr).limit(limit)

    res = await session.execute(stmt)
    rows = res.all()

    results: list[PolicyClauseOutput] = []
    for row in rows:
        clause: PolicyClause = row[0]
        release: PolicyRelease = row[1]
        if len(row) > 2 and row[2] is not None:
            dist = float(row[2])
            score = max(0.0, min(1.0, 1.0 - dist))
        elif clause.embedding is not None and query_vector:
            dot = sum(a * b for a, b in zip(query_vector, list(clause.embedding)))
            score = max(0.0, min(1.0, float(dot)))
        else:
            score = 1.0

        rel_version = release.version if release else query.version
        eff_from = (
            release.effective_from if release else datetime.min.replace(tzinfo=UTC)
        )
        eff_to = release.effective_to if release else datetime.max.replace(tzinfo=UTC)
        lang: Literal["vi", "en"] = "vi" if clause.language == "vi" else "en"

        results.append(
            PolicyClauseOutput(
                clause_id=clause.clause_id,
                rule_id=clause.rule_id,
                topic=clause.topic,
                language=lang,
                title=clause.title,
                text_content=clause.text_content,
                policy_version=rel_version,
                effective_from=eff_from,
                effective_to=eff_to,
                score=round(score, 4),
            )
        )

    return results[:limit]


async def get_clause_by_id(
    session: AsyncSession,
    version: str,
    clause_id: str,
    language: str = "vi",
) -> PolicyClauseOutput | None:
    """Đọc chính xác một điều khoản chính sách theo phiên bản và mã định danh."""
    stmt = (
        select(PolicyClause, PolicyRelease)
        .join(PolicyRelease, PolicyClause.release_id == PolicyRelease.release_id)
        .where(
            PolicyRelease.version == version,
            or_(
                PolicyClause.clause_id == clause_id,
                PolicyClause.rule_id == clause_id,
            ),
            PolicyClause.language == language,
        )
    )
    res = await session.execute(stmt)
    row = res.first()
    if not row:
        return None

    clause: PolicyClause = row[0]
    release: PolicyRelease = row[1]

    rel_version = release.version if release else version
    eff_from = release.effective_from if release else datetime.min.replace(tzinfo=UTC)
    eff_to = release.effective_to if release else datetime.max.replace(tzinfo=UTC)
    lang: Literal["vi", "en"] = "vi" if clause.language == "vi" else "en"

    return PolicyClauseOutput(
        clause_id=clause.clause_id,
        rule_id=clause.rule_id,
        topic=clause.topic,
        language=lang,
        title=clause.title,
        text_content=clause.text_content,
        policy_version=rel_version,
        effective_from=eff_from,
        effective_to=eff_to,
        score=1.0,
    )


async def verify_policy_citation(
    session: AsyncSession,
    version: str,
    clause_id: str,
    language: str = "vi",
) -> CitationVerificationResult:
    """Xác thực nguồn trích chính sách theo phiên bản — PRD M2-05."""
    clause = await get_clause_by_id(
        session,
        version=version,
        clause_id=clause_id,
        language=language,
    )
    if clause is None:
        return CitationVerificationResult(
            is_valid=False,
            needs_review=True,
            clause_id=clause_id,
            policy_version=version,
            clause=None,
            reason=f"ERR_POLICY_CLAUSE_MISSING: Điều khoản '{clause_id}' không tồn tại trong phiên bản '{version}'.",
        )
    return CitationVerificationResult(
        is_valid=True,
        needs_review=False,
        clause_id=clause_id,
        policy_version=version,
        clause=clause,
        reason=None,
    )


def format_policy_citation(
    clause: PolicyClauseOutput,
    base_url: str = "/policies",
) -> str:
    """Tạo chuỗi hiển thị nguồn trích mở được cho giao diện người dùng."""
    return f"[{clause.clause_id}: {clause.title}]({base_url}/{clause.policy_version}/clauses/{clause.clause_id})"
