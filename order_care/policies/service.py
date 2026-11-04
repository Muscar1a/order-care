"""Policy retrieval and corpus management service — PRD §6.2, FR-06."""

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from order_care.db.models import PolicyClause, PolicyRelease, utc_now
from order_care.policies.embeddings import EmbeddingService
from order_care.policies.schemas import (
    CitationVerificationResult,
    PolicyClauseOutput,
    PolicySearchQuery,
)

CORPUS_PATH = (
    Path(__file__).resolve().parents[2] / "data" / "policies" / "policy_corpus.json"
)


# ponytail: stdlib one-liner replaces multi-line hashlib boilerplate
def _compute_sha256(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


# ponytail: stdlib one-liner parses ISO timestamp directly to UTC
def _parse_iso_utc(date_str: str) -> datetime:
    dt = datetime.fromisoformat(date_str.replace("Z", "+00:00"))
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


# ponytail: compact dot product on unit-normalized vectors
def _cosine_similarity(vec1: list[float], vec2: list[float]) -> float:
    return max(0.0, min(1.0, float(sum(a * b for a, b in zip(vec1, vec2))))) if vec1 and vec2 and len(vec1) == len(vec2) else 0.0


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
    sha256_hash = _compute_sha256(content_bytes)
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
                text_content = clause_item.get(f"text_{lang}") or clause_item.get("text", "")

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

    stmt = (
        select(PolicyClause, PolicyRelease)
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
            b_time = b_time.replace(tzinfo=timezone.utc)
        stmt = stmt.where(
            PolicyRelease.effective_from <= b_time,
            PolicyRelease.effective_to >= b_time,
        )

    res = await session.execute(stmt)
    rows = res.all()

    scored: list[tuple[float, PolicyClauseOutput]] = []
    for row in rows:
        clause: PolicyClause = row[0]
        release: PolicyRelease = row[1]

        rel_version = release.version if release else query.version
        eff_from = (
            release.effective_from
            if release
            else datetime.min.replace(tzinfo=timezone.utc)
        )
        eff_to = (
            release.effective_to
            if release
            else datetime.max.replace(tzinfo=timezone.utc)
        )

        emb = list(clause.embedding) if clause.embedding is not None else []
        score = _cosine_similarity(query_vector, emb)
        lang: Literal["vi", "en"] = "vi" if clause.language == "vi" else "en"

        scored.append(
            (
                score,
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
                ),
            )
        )

    scored.sort(key=lambda x: x[0], reverse=True)
    limit = min(query.limit, 5)
    return [item[1] for item in scored[:limit]]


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
    eff_from = (
        release.effective_from if release else datetime.min.replace(tzinfo=timezone.utc)
    )
    eff_to = (
        release.effective_to if release else datetime.max.replace(tzinfo=timezone.utc)
    )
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
