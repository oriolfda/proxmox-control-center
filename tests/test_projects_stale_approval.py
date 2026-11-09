"""A newer QA revision must never allow approval of an older T01 deployment."""
import asyncio
from unittest.mock import AsyncMock, patch

import pytest
from fastapi import HTTPException

from app import projects_api


OLD = "a" * 40
NEW = "b" * 40


def inventory(qa, actions=("deploy", "approve")):
    return {"projects": [{
        "id": "pcc", "manifest": "valid",
        "qa_commit": qa, "deployed_commit": OLD,
        "validated_commit": None, "available_actions": list(actions),
    }]}


def test_new_qa_blocks_old_approval_even_when_source_advertises_approve():
    runner = AsyncMock(return_value={"accepted": True})
    with patch.object(projects_api, "read_project_inventory", new=AsyncMock(return_value=inventory(NEW))), \
         patch.object(projects_api, "run_project_action", new=runner):
        with pytest.raises(HTTPException) as error:
            asyncio.run(projects_api.project_action("pcc", "approve", {"expected_sha": OLD}))
    assert error.value.status_code == 409
    runner.assert_not_awaited()


def test_matching_qa_keeps_human_approval_possible():
    runner = AsyncMock(return_value={"accepted": True})
    with patch.object(projects_api, "read_project_inventory", new=AsyncMock(return_value=inventory(OLD, ("approve",)))), \
         patch.object(projects_api, "run_project_action", new=runner):
        response = asyncio.run(projects_api.project_action("pcc", "approve", {"expected_sha": OLD}))
    assert response.status_code == 202
    runner.assert_awaited_once()


def test_new_qa_still_allows_deploy():
    runner = AsyncMock(return_value={"accepted": True})
    with patch.object(projects_api, "read_project_inventory", new=AsyncMock(return_value=inventory(NEW))), \
         patch.object(projects_api, "run_project_action", new=runner):
        response = asyncio.run(projects_api.project_action("pcc", "deploy", {}))
    assert response.status_code == 202
    runner.assert_awaited_once()
