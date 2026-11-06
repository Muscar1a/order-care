"""Tập lệnh dọn dẹp toàn bộ dữ liệu demo (Support Cases và Action Requests) khỏi PostgreSQL."""

import asyncio
import logging
import sys
from pathlib import Path

# Đảm bảo đường dẫn module gốc
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from sqlalchemy import delete, select, text
from order_care.db.session import transaction_scope
from order_care.db.models.support import SupportCase
from order_care.db.models.actions import (
    ActionQuote,
    ActionRequest,
    ApprovalDecision,
    SimulatedExecution,
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("purge_demo_requests")


async def purge_demo_data():
    logger.info("=== Bắt đầu loại bỏ dữ liệu demo khỏi PostgreSQL ===")
    async with transaction_scope() as session:
        # 1. Thu hồi các SimulatedExecution thuộc về demo
        stmt_exec = delete(SimulatedExecution).where(
            (SimulatedExecution.request_id.like("req_app_case_%"))
            | (SimulatedExecution.request_id.like("req_demo_%"))
            | (SimulatedExecution.execution_id.like("exec_app_case_%"))
            | (SimulatedExecution.execution_id.like("exec_demo_%"))
        )
        res_exec = await session.execute(stmt_exec)
        logger.info("Đã xóa %d bản ghi SimulatedExecution demo.", res_exec.rowcount)

        # 2. Thu hồi các ApprovalDecision thuộc về demo
        stmt_dec = delete(ApprovalDecision).where(
            (ApprovalDecision.request_id.like("req_app_case_%"))
            | (ApprovalDecision.request_id.like("req_demo_%"))
            | (ApprovalDecision.decision_id.like("dec_app_case_%"))
            | (ApprovalDecision.decision_id.like("dec_demo_%"))
        )
        res_dec = await session.execute(stmt_dec)
        logger.info("Đã xóa %d bản ghi ApprovalDecision demo.", res_dec.rowcount)

        # 3. Thu hồi các ActionRequest thuộc về demo
        stmt_req = delete(ActionRequest).where(
            (ActionRequest.request_id.like("req_app_case_%"))
            | (ActionRequest.request_id.like("req_demo_%"))
        )
        res_req = await session.execute(stmt_req)
        logger.info("Đã xóa %d bản ghi ActionRequest demo.", res_req.rowcount)

        # 4. Thu hồi các ActionQuote thuộc về demo
        stmt_quo = delete(ActionQuote).where(
            (ActionQuote.quote_id.like("quo_app_case_%"))
            | (ActionQuote.quote_id.like("quo_demo_%"))
        )
        res_quo = await session.execute(stmt_quo)
        logger.info("Đã xóa %d bản ghi ActionQuote demo.", res_quo.rowcount)

        # 5. Thu hồi các SupportCase thuộc về demo hoặc test
        stmt_case = delete(SupportCase).where(
            (SupportCase.case_id.like("case_demo_%"))
            | (SupportCase.case_id.like("case_test_%"))
            | (SupportCase.case_id == "case_18bba2b5886943af")
        )
        res_case = await session.execute(stmt_case)
        logger.info("Đã xóa %d bản ghi SupportCase demo/test.", res_case.rowcount)

    logger.info("=== Hoàn tất dọn dẹp dữ liệu demo thành công! ===")


if __name__ == "__main__":
    asyncio.run(purge_demo_data())
