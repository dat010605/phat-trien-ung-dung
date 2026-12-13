"""save_discussion_rounds_bulk phải nhận cả dataclass lẫn dict (asdict trong _consensus_to_dict)."""
import json
import sys, os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from sqlalchemy import select, delete

from core.discussion_orchestrator import DiscussionRound
from database import crud
from database.database import AsyncSessionLocal
from database.models import DiscussionRound as DiscussionRoundModel

SID = 999999


async def test_save_rounds_accepts_dataclass_and_dict():
    rounds = [
        DiscussionRound(
            round_number=1, topic="Intro", participants=["reviewer", "security", "qa"],
            arguments={"reviewer": "A", "security": "B", "qa": "C"},
            verdict="v1", reasoning="r1",
        ),
        {  # dạng asdict() → dict, không còn attribute
            "round_number": 2, "topic": "Cross", "participants": ["reviewer", "security", "qa"],
            "arguments": {"reviewer": "x"}, "verdict": "v2", "reasoning": "r2",
        },
    ]

    async with AsyncSessionLocal() as db:
        await db.execute(delete(DiscussionRoundModel).where(DiscussionRoundModel.session_id == SID))
        await db.commit()
        await crud.save_discussion_rounds_bulk(db, SID, rounds)
        rows = (await db.execute(
            select(DiscussionRoundModel).where(DiscussionRoundModel.session_id == SID)
            .order_by(DiscussionRoundModel.round_number)
        )).scalars().all()
        await db.execute(delete(DiscussionRoundModel).where(DiscussionRoundModel.session_id == SID))
        await db.commit()

    r1, r2 = rows
    assert (r1.round_number, r1.topic, r1.verdict) == (1, "Intro", "v1")
    assert r1.participants == "reviewer,security,qa"
    assert json.loads(r1.arguments_json) == {"reviewer": "A", "security": "B", "qa": "C"}
    assert (r2.round_number, r2.verdict) == (2, "v2")
    assert json.loads(r2.arguments_json) == {"reviewer": "x"}
