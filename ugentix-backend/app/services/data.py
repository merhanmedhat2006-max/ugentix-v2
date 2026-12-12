"""Database queries and JSON serializers. Output shapes match the frontend's src/types/*.ts exactly."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from ai_engine.report import group_findings
from ..errors import not_found
from ..models import Application, Issue, Notification, Simulation, User
from ..timeutil import iso
from . import stats

REPORT_PREFIX = "report_"


# ---------- lookups (always scoped to the owner) ----------
def get_app(db: Session, user: User, application_id: str) -> Application:
    app = db.scalar(select(Application).where(Application.application_id == application_id, Application.user_id == user.user_id))
    if not app:
        raise not_found("This application does not exist or was deleted.")
    return app


def get_sim(db: Session, user: User, simulation_id: str) -> Simulation:
    sim = db.scalar(select(Simulation).where(Simulation.simulation_id == simulation_id, Simulation.user_id == user.user_id))
    if not sim:
        raise not_found("This simulation does not exist.")
    return sim


def user_apps(db: Session, user: User) -> list[Application]:
    return list(db.scalars(select(Application).where(Application.user_id == user.user_id).order_by(Application.created_at.desc())))


def user_sims(db: Session, user: User, application_id: str | None = None) -> list[Simulation]:
    q = select(Simulation).where(Simulation.user_id == user.user_id)
    if application_id:
        q = q.where(Simulation.application_id == application_id)
    return list(db.scalars(q.order_by(Simulation.started_at.desc())))


def user_issues(db: Session, user: User, application_id: str | None = None) -> list[Issue]:
    q = select(Issue).where(Issue.user_id == user.user_id)
    if application_id:
        q = q.where(Issue.application_id == application_id)
    return list(db.scalars(q.order_by(Issue.detected_at.desc())))


# ---------- serializers ----------
def ser_user(u: User) -> dict:
    return {"full_name": u.full_name, "email": u.email}


def ser_profile(u: User) -> dict:
    return {"full_name": u.full_name, "email": u.email, "profile_image_url": u.profile_image_url}


def ser_settings(u: User) -> dict:
    return {"language": u.language, "notification_preferences": dict(u.notification_preferences)}


def ser_notification(n: Notification) -> dict:
    return {"notification_id": n.notification_id, "notification_type": n.notification_type, "message": n.message,
            "created_at": iso(n.created_at), "is_read": n.is_read, "link_to": n.link_to}


def ser_application(a: Application, sims: list[Simulation]) -> dict:
    own = [s for s in sims if s.application_id == a.application_id]
    tested = [s.started_at for s in own if s.simulation_status in ("completed", "failed")]
    return {
        "application_id": a.application_id, "application_name": a.application_name, "target_url": a.target_url,
        "description": a.description, "created_at": iso(a.created_at),
        "last_tested_at": iso(max(tested)) if tested else None,
        "simulation_count": len(own),
        "status": stats.application_status([s.simulation_status for s in own]),
    }


def ser_simulation_summary(s: Simulation) -> dict:
    return {"simulation_id": s.simulation_id, "application_id": s.application_id, "test_id": s.test_id,
            "simulation_status": s.simulation_status, "started_at": iso(s.started_at),
            "agent_count": len(_enabled_agents(s)), "issue_count": s.issue_count}


def _enabled_agents(s: Simulation) -> list[dict]:
    return [a for a in s.test_configuration.get("selected_agents", []) if a.get("enabled", True)]


def ser_issue(i: Issue) -> dict:
    out = {"issue_id": i.issue_id, "issue_type": i.issue_type, "description": i.description, "severity": i.severity,
           "code": getattr(i, "code", "") or "", "params": dict(getattr(i, "params", None) or {}),
           "page_url": i.page_url, "application_id": i.application_id, "simulation_id": i.simulation_id,
           "detected_at": iso(i.detected_at)}
    if i.related_agent:
        out["related_agent"] = i.related_agent
    if i.related_agents:
        out["related_agents"] = list(i.related_agents)
    out["recommendation"] = i.recommendation
    out["evidence"] = list(i.evidence or [])
    return out


def finding_count(issues: list[Issue]) -> int:
    """How many distinct findings these issue rows make up - the unit the report and the plan both count."""
    return len(group_findings([ser_issue(i) for i in issues]))


def ser_sim_item(s: Simulation, app: Application) -> dict:
    return {"simulation_id": s.simulation_id, "test_id": s.test_id, "application_id": s.application_id,
            "application_name": app.application_name, "target_url": app.target_url,
            "simulation_status": s.simulation_status, "started_at": iso(s.started_at),
            "selected_agents": [a["agent_type"] for a in _enabled_agents(s)], "issue_count": s.issue_count}


def _config(s: Simulation) -> dict:
    c = s.test_configuration
    return {"test_id": s.test_id, "target_url": c["target_url"], "selected_agents": c.get("selected_agents", []),
            "testing_goals": c.get("testing_goals", []), "simulation_settings": c.get("simulation_settings", {})}


def ser_sim_details(s: Simulation, app: Application, issues: list[Issue]) -> dict:
    return {
        **ser_sim_item(s, app),
        "ended_at": iso(s.ended_at),
        "engine_mode": s.engine_mode,  # extra field: always "real" in this build
        "test_configuration": _config(s),
        "agent_run_status": s.agent_run_status,
        "actions": s.actions, "journey_steps": s.journey_steps,
        "issues": [ser_issue(i) for i in issues],
        "finding_count": finding_count(issues),
        "performance_metrics": s.performance_metrics,
        "agent_feedback": s.agent_feedback,
        # Re-test loop: the run this one repeats, and how the two compare when the runner computed it.
        "previous_simulation_id": (s.test_configuration or {}).get("previous_simulation_id"),
        "retest": (s.report_summary or {}).get("retest"),
    }


def report_id_for(simulation_id: str) -> str:
    return REPORT_PREFIX + simulation_id


def simulation_id_from_report(report_id: str) -> str | None:
    return report_id[len(REPORT_PREFIX):] if report_id.startswith(REPORT_PREFIX) else None


def has_report(s: Simulation) -> bool:
    return s.simulation_status in ("completed", "failed")


def ser_report_item(s: Simulation, app: Application, issues: list[Issue]) -> dict:
    return {
        "report_id": report_id_for(s.simulation_id), "test_id": s.test_id, "simulation_status": s.simulation_status,
        "detected_issues": [ser_issue(i) for i in issues], "finding_count": finding_count(issues),
        "performance_metrics": s.performance_metrics,
        "agent_feedback": [{k: f[k] for k in ("feedback_id", "agent_id", "feedback_type", "feedback_description")} for f in s.agent_feedback],
        "generated_at": iso(s.report_generated_at or s.ended_at or s.started_at),
        "simulation_id": s.simulation_id, "application_id": s.application_id, "application_name": app.application_name,
    }


def ser_report_details(s: Simulation, app: Application, issues: list[Issue]) -> dict:
    summary = dict(s.report_summary or {})
    findings = summary.get("findings") or group_findings([ser_issue(i) for i in issues])
    by_id = {i.issue_id: i for i in issues}
    summary["findings"] = [{**f, "screenshots": [
        {"url": f"/api/issues/{iid}/evidence/{e['file']}", "label": e.get("label"), "page_url": e.get("page_url")}
        for iid in (f.get("issue_ids") or [f.get("finding_id")]) if iid in by_id
        for e in (by_id[iid].evidence or []) if e.get("file")][:6]} for f in findings]
    return {
        **ser_report_item(s, app, issues),
        "test_configuration": _config(s), "agent_run_status": s.agent_run_status,
        "actions": s.actions, "journey_steps": s.journey_steps, "feedback_messages": s.agent_feedback,
        "summary": summary,
        "agent_events": s.agent_events or [],
        "recommendations": [{"issue_id": i.issue_id, "text": i.recommendation} for i in issues if i.recommendation],
    }


def ser_live(s: Simulation, application_name: str = "") -> dict:
    agents = []
    for a in _enabled_agents(s):
        own = [j for j in s.journey_steps if j["agent_id"] == a["agent_id"]]
        last = own[-1] if own else None
        agents.append({
            "agent_id": a["agent_id"], "agent_type": a["agent_type"],
            "status": s.agent_run_status.get(a["agent_id"], "waiting"),
            "current_action": last["action"] if last else None,
            "current_page_url": last["page_url"] if last else None,
            "step_count": len(own),
        })
    return {"simulation_id": s.simulation_id, "application_name": application_name,
            "simulation_status": s.simulation_status, "agents": agents,
            "journey": s.journey_steps, "step_count": len(s.journey_steps), "issue_count": s.issue_count,
            "updated_at": iso(s.ended_at or _last_ts(s) or s.started_at)}


def _last_ts(s: Simulation):
    from datetime import datetime
    if not s.journey_steps:
        return None
    try:
        return datetime.strptime(s.journey_steps[-1]["timestamp"], "%Y-%m-%dT%H:%M:%SZ")
    except (KeyError, ValueError):
        return None
