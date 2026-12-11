from datetime import timedelta  # noqa: F401
from fastapi import APIRouter, Depends
from sqlalchemy import delete
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import current_user
from ..errors import ApiError
from ..models import Application, Issue, Notification, Simulation, User
from ..schemas import ApplicationDraft
from ..services import stats
from ..services.data import (get_app, ser_application, ser_issue, ser_simulation_summary, user_apps, user_issues, user_sims)
from ..timeutil import iso, utcnow

router = APIRouter(prefix="/api", tags=["applications"])


@router.get("/dashboard")
def dashboard(user: User = Depends(current_user), db: Session = Depends(get_db)):
    apps, sims, issues = user_apps(db, user), user_sims(db, user), user_issues(db, user)
    by_status = stats.count_by([s.simulation_status for s in sims], stats.STATUSES)
    names = {a.application_id: a.application_name for a in apps}
    verbs = {"queued": "Queued a simulation for", "running": "Started a simulation for",
             "completed": "Completed a simulation for", "failed": "A simulation failed for"}
    activity = [(a.created_at, a.application_id, f'Added application "{a.application_name}"', f"act_app_{a.application_id}") for a in apps]
    activity += [(s.started_at, s.application_id, f'{verbs[s.simulation_status]} "{names.get(s.application_id, "application")}"', f"act_{s.simulation_id}") for s in sims]
    activity.sort(key=lambda x: x[0], reverse=True)
    return {
        "total_applications": len(apps), "total_simulations": len(sims),
        "completed_tests": by_status["completed"], "detected_issues": len(issues),
        "simulations_by_status": by_status,
        "simulations_per_week": stats.weekly_points([s.started_at for s in sims], utcnow()),
        "issues_by_severity": stats.count_by([i.severity for i in issues], stats.SEVERITIES),
        "recent_activity": [{"activity_id": aid, "application_id": app_id, "message": msg, "timestamp": iso(ts)} for ts, app_id, msg, aid in activity[:6]],
    }


@router.get("/applications")
def list_applications(user: User = Depends(current_user), db: Session = Depends(get_db)):
    sims = user_sims(db, user)
    return [ser_application(a, sims) for a in user_apps(db, user)]


@router.post("/applications", status_code=201)
def create_application(body: ApplicationDraft, user: User = Depends(current_user), db: Session = Depends(get_db)):
    app = Application(user_id=user.user_id, application_name=body.application_name, target_url=body.target_url, description=body.description)
    db.add(app)
    db.commit()
    return ser_application(app, [])


@router.get("/applications/{application_id}")
def get_application(application_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    app = get_app(db, user, application_id)
    return ser_application(app, user_sims(db, user, application_id))


@router.put("/applications/{application_id}")
def update_application(application_id: str, body: ApplicationDraft, user: User = Depends(current_user), db: Session = Depends(get_db)):
    app = get_app(db, user, application_id)
    app.application_name, app.target_url, app.description = body.application_name, body.target_url, body.description
    db.commit()
    return ser_application(app, user_sims(db, user, application_id))


@router.delete("/applications/{application_id}", status_code=204)
def delete_application(application_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    app = get_app(db, user, application_id)
    if any(s.simulation_status in ("queued", "running") for s in user_sims(db, user, application_id)):
        raise ApiError(409, "simulation_running", "Stop or wait for the running simulation before deleting this application.")
    # Explicit deletes so this also works on SQLite without foreign-key enforcement.
    sim_ids = [s.simulation_id for s in user_sims(db, user, application_id)]
    db.execute(delete(Issue).where(Issue.application_id == application_id))
    db.execute(delete(Simulation).where(Simulation.application_id == application_id))
    if sim_ids:
        db.execute(delete(Notification).where(Notification.user_id == user.user_id,
                                              Notification.link_to.in_([f"/simulations/{i}" for i in sim_ids])))
    db.delete(app)
    db.commit()


@router.get("/applications/{application_id}/simulations")
def application_simulations(application_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    get_app(db, user, application_id)
    return [ser_simulation_summary(s) for s in user_sims(db, user, application_id)]


@router.get("/applications/{application_id}/issues")
def application_issues(application_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    get_app(db, user, application_id)
    return [ser_issue(i) for i in user_issues(db, user, application_id)]


@router.get("/applications/{application_id}/stats")
def application_stats(application_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    app = get_app(db, user, application_id)
    sims, issues = user_sims(db, user, application_id), user_issues(db, user, application_id)
    return {
        "total_simulations": len(sims),
        "completed_simulations": sum(s.simulation_status == "completed" for s in sims),
        "failed_simulations": sum(s.simulation_status == "failed" for s in sims),
        "total_issues": len(issues),
        "issues_by_severity": stats.count_by([i.severity for i in issues], stats.SEVERITIES),
        "last_tested_at": ser_application(app, sims)["last_tested_at"],
    }
