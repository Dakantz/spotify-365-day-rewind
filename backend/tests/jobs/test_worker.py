from typing import Any

import httpx
import respx
from sqlalchemy.ext.asyncio import AsyncSession

from app.jobs import names, tasks, worker
from tests.factories import Factory
from tests.jobs.conftest import ACCOUNTS, token_response


def test_every_job_name_is_registered() -> None:
    registered = {f.name for f in worker.WorkerSettings.functions}
    expected = {v for k, v in vars(names).items() if k.isupper() and isinstance(v, str)}
    assert expected <= registered


def test_cron_schedule() -> None:
    crons = {c.name: c for c in worker.WorkerSettings.cron_jobs}
    assert set(crons) >= {
        "cron:sync_all",
        "cron:refresh_tokens",
        "cron:weekly_reports",
        "cron:monthly_reports",
        "cron:refresh_due_playlists",
    }
    assert crons["cron:sync_all"].minute == set(range(0, 60, 5))
    weekly = crons["cron:weekly_reports"]
    assert (weekly.weekday, weekly.hour, weekly.minute) == ("sun", 8, 5)
    monthly = crons["cron:monthly_reports"]
    assert (monthly.day, monthly.hour, monthly.minute) == (1, 8, 5)
    assert worker._every(15) == {0, 15, 30, 45}
    assert worker._every(0) == set(range(60))


def test_sync_job_frees_its_id_when_done() -> None:
    fns = {f.name: f for f in worker.WorkerSettings.functions}
    assert fns[names.SYNC_USER].keep_result_s == 0


async def test_startup_and_shutdown() -> None:
    ctx: dict[str, Any] = {}
    await worker.startup(ctx)
    assert isinstance(ctx["http"], httpx.AsyncClient)
    assert "mailer" in ctx
    await worker.shutdown(ctx)
    assert ctx["http"].is_closed


async def test_sync_all_enqueues_one_job_per_user(factory: Factory, ctx: dict) -> None:
    a, b = await factory.user("A"), await factory.user("B")
    assert await tasks.sync_all(ctx) == 2
    # a second tick while the jobs are still queued does not pile up duplicates
    assert await tasks.sync_all(ctx) == 0
    jobs = await ctx["redis"].queued_jobs()
    assert sorted((j.function, j.args) for j in jobs) == [
        (names.SYNC_USER, (a.userid,)),
        (names.SYNC_USER, (b.userid,)),
    ]


async def test_refresh_tokens(
    session: AsyncSession, factory: Factory, ctx: dict, spotify_api: respx.MockRouter
) -> None:
    good, revoked = await factory.user("Good"), await factory.user("Revoked")

    def handler(request: httpx.Request) -> httpx.Response:
        if f"refresh_token={revoked.refreshtoken}".encode() in request.content:
            return httpx.Response(400, json={"error": "invalid_grant"})
        return token_response("rotated")

    spotify_api.post(f"{ACCOUNTS}/api/token").mock(side_effect=handler)
    revoked_token = revoked.token

    assert await tasks.refresh_tokens(ctx) == 1

    await session.refresh(good)
    await session.refresh(revoked)
    assert good.token == "rotated"
    assert revoked.token == revoked_token
