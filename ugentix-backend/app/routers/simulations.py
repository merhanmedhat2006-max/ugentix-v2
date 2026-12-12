from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import current_user
from ..errors import ApiError
from ..models import Application, Issue, User
from ..services.data import get_sim, ser_live, ser_sim_details, ser_sim_item, user_issues, user_sims
from ..services.runner import request_stop
from sqlalchemy import select

router = APIRouter(prefix="/api", tags=["simulations"])


def _app(db: Session, application_id: str) -> Application:
    return db.get(Application, application_id)


@router.get("/simulations")
def list_simulations(user: User = Depends(current_user), db: Session = Depends(get_db)):
    apps = {a.application_id: a for a in db.scalars(select(Application).where(Application.user_id == user.user_id))}
    return [ser_sim_item(s, apps[s.application_id]) for s in user_sims(db, user) if s.application_id in apps]


@router.get("/simulations/{simulation_id}")
def get_simulation(simulation_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    sim = get_sim(db, user, simulation_id)
    issues = list(db.scalars(select(Issue).where(Issue.simulation_id == simulation_id).order_by(Issue.detected_at)))
    return ser_sim_details(sim, _app(db, sim.application_id), issues)


@router.get("/simulations/{simulation_id}/live")
def live_snapshot(simulation_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Polling endpoint for the live page: call it every 1-2 seconds while simulation_status is queued/running."""
    sim = get_sim(db, user, simulation_id)
    return ser_live(sim, _app(db, sim.application_id).application_name)


@router.post("/simulations/{simulation_id}/retest", status_code=202)
def retest_simulation(simulation_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Runs the same configuration again against the same product and compares the two sets of findings.

    The new run carries ``previous_simulation_id`` in its configuration, so the runner stores the comparison
    (fixed / unresolved / new / unverified) on the new report. Nothing about the earlier run is overwritten.
    """
    sim = get_sim(db, user, simulation_id)
    if sim.simulation_status in ("queued", "running"):
        raise ApiError(409, "still_running", "Wait for this run to finish before re-testing it.")
    config = dict(sim.test_configuration or {})
    if not config.get("selected_agents"):
        raise ApiError(409, "not_retestable", "This run has no stored configuration to repeat.")
    config["previous_simulation_id"] = sim.simulation_id
    from .tests import _start
    return _start(db, user, _app(db, sim.application_id), config)


@router.post("/simulations/{simulation_id}/stop", status_code=202)
def stop_simulation(simulation_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    sim = get_sim(db, user, simulation_id)
    if sim.simulation_status not in ("queued", "running") or not request_stop(simulation_id):
        raise ApiError(409, "not_running", "This simulation is not running.")
    return {"status": "stopping"}


@router.get("/analytics/simulations")
def analytics_records(user: User = Depends(current_user), db: Session = Depends(get_db)):
    """All simulation records of the user; the analytics page computes its numbers from these."""
    apps = {a.application_id: a for a in db.scalars(select(Application).where(Application.user_id == user.user_id))}
    issues_by_sim: dict[str, list[Issue]] = {}
    for i in user_issues(db, user):
        issues_by_sim.setdefault(i.simulation_id, []).append(i)
    return [ser_sim_details(s, apps[s.application_id], sorted(issues_by_sim.get(s.simulation_id, []), key=lambda i: i.detected_at))
            for s in user_sims(db, user) if s.application_id in apps]
