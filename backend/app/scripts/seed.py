"""Scenario seed: a ready-made Doxa world to test every endpoint.

    python -m app.scripts.seed                 # seed an empty database
    python -m app.scripts.seed --reset --yes   # wipe all data (except audit_logs) and seed again

Writes seed_output.json (JWTs, magic links, ids). Needs the same .env as the API.
"""
import argparse
import json
import sys
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from uuid import UUID, uuid4

from sqlalchemy import create_engine, select, text
from sqlalchemy.orm import Session

from app.core import enums as E
from app.core.config import get_settings
from app.core.security import create_access_token, create_magic_token, hash_password
from app.db.base import Base
from app.models.tables import (Application, AuditLog, AvailabilitySlot, Candidate, Document, DocumentChunk,
                               Evaluation, EvaluationCriterion, EvaluationScore, Interview, JobOffer,
                               JobOfferVersion, Notification, RecruitmentRequest, User)

PASSWORD = "Doxa2026!"
NOW = datetime.now(UTC)
A, R, C = "Architecture et conception", "Raisonnement et résolution de problèmes", "Communication"
GRID = [(A, "TECH", 40), (R, "REASONING", 40), (C, "SOFT", 20)]
TOPIC = {"banking": 0, "retail": 1, "training": 2, "backend": 3, "marketing": 4}   # RAG demo axes


def day(n: int, hour: int = 9) -> datetime:
    return (NOW + timedelta(days=n)).replace(hour=hour, minute=0, second=0, microsecond=0)


def slot(start: datetime, hours: int = 1) -> dict:
    return {"slot_id": str(uuid4()), "start_at": start.isoformat(), "end_at": (start + timedelta(hours=hours)).isoformat()}


class World:
    def __init__(self, s: Session):
        self.s, self.cfg = s, get_settings()
        self.users: dict[str, User] = {}
        self.out: dict = {"password": PASSWORD, "users": {}, "applications": {}, "offers": {}, "requests": {}}
        self.docs_dir = Path(self.cfg.storage_dir) / "seed"
        self.docs_ok = True
        try:
            self.docs_dir.mkdir(parents=True, exist_ok=True)
        except OSError:
            self.docs_ok = False

    def add(self, obj):
        self.s.add(obj)
        self.s.flush()
        return obj

    def audit(self, who: User | None, action, etype, eid, offer=None, app=None, reason=None, version=None, **meta):
        self.add(AuditLog(actor_id=who.id if who else None, actor_role=who.role.value if who else "SYSTEM",
                          action=action, entity_type=etype, entity_id=eid, offer_id=offer.id if offer else None,
                          application_id=app.id if app else None, offer_version=version, reason=reason, meta=meta))

    # ---------- building blocks
    def user(self, email, name, role, dept, skills=()):
        u = self.add(User(email=email, full_name=name, role=role, department=dept, skills=list(skills),
                          password_hash=hash_password(PASSWORD)))
        self.users[email.split("@")[0]] = u
        self.out["users"][email] = {"id": str(u.id), "role": role.value, "department": dept,
                                    "jwt": create_access_token(u)}
        return u

    def request(self, key, manager, title, status, locations, headcount, missions, must, learn, comment=None):
        r = self.add(RecruitmentRequest(
            requester_id=manager.id, department=manager.department, title=title, reason=E.RequestReason.WORKLOAD,
            locations=locations, headcount=headcount, target_date=date.today() + timedelta(days=60),
            missions=missions, must_have_skills=must, learnable_skills=learn, status=status, drh_comment=comment,
            proposed_criteria=[{"label": l, "category": c, "weight": w, "max_score": 20} for l, c, w in GRID]))
        self.out["requests"][key] = str(r.id)
        return r

    def offer(self, key, manager, title, status, locations, must, learn, headcount=1, recruiter=None, closed=False):
        drh, rec = self.users["samira"], recruiter or self.users["ines"]
        req = self.request(key, manager, title, E.RequestStatus.APPROVED, locations, headcount,
                           f"Missions du poste « {title} ».", must, learn, "Approuvé")
        o = self.add(JobOffer(request_id=req.id, recruiter_id=rec.id, status=status, grid_validated_by=drh.id,
                              grid_frozen_at=NOW - timedelta(days=20), strategy_status=E.StrategyStatus.PROPOSED))
        v = self.add(JobOfferVersion(offer_id=o.id, version_number="v1.0", title=title, description=req.missions,
                                     locations=locations, qualifications=", ".join(must), conditions="CDI, 40h/semaine",
                                     is_frozen=True, created_by=rec.id))
        o.current_version_id = v.id
        if status in (E.OfferStatus.STRATEGY_PENDING, E.OfferStatus.OPEN, E.OfferStatus.CLOSED):
            o.strategy_channels = [E.SearchChannel.INTERNAL, E.SearchChannel.JOBBOARD]
            o.strategy_notes = "Diffusion interne + sites d'emploi."
        if status in (E.OfferStatus.OPEN, E.OfferStatus.CLOSED):
            o.strategy_status, o.strategy_validated_by = E.StrategyStatus.APPROVED, drh.id
        if closed:
            o.closed_by, o.closed_at = rec.id, NOW - timedelta(days=3)
        crit = {l: self.add(EvaluationCriterion(offer_id=o.id, label=l, category=E.CriterionCategory(c), weight=w, max_score=20))
                for l, c, w in GRID}
        self.audit(drh, "REQUEST_APPROVED", "recruitment_request", req.id, offer=o, reason="Approuvé")
        self.audit(rec, "OFFER_CREATED", "job_offer", o.id, offer=o, version="v1.0")
        self.out["offers"][key] = {"id": str(o.id), "title": title, "status": status.value, "request_id": str(req.id)}
        o._crit, o._ver, o._req = crit, v, req     # python-side handles, not columns
        return o

    def candidate(self, name, email):
        c = self.s.scalar(select(Candidate).where(Candidate.email == email))
        return c or self.add(Candidate(email=email, full_name=name, phone="0555 00 00 00"))

    def doc(self, a: Application, kind, filename, content, topic=None):
        path = ""
        if self.docs_ok:
            p = self.docs_dir / f"{uuid4()}-{filename}"
            p.write_text(content, encoding="utf-8")
            path = str(p)
        d = self.add(Document(application_id=a.id, doc_type=kind, filename=filename, mime_type="text/plain",
                              storage_path=path or f"/missing/{filename}", extracted_text=content))
        if topic:
            vec = [0.0] * self.cfg.embedding_dim
            vec[TOPIC[topic]] = 1.0
            self.add(DocumentChunk(document_id=d.id, section="CV", page=1, content=content, embedding=vec))
        return d

    def application(self, key, offer, name, email, status=E.ApplicationStatus.RECEIVED, cv=None, topic=None, **fields):
        cand = self.candidate(name, email)
        a = self.add(Application(offer_id=offer.id, candidate_id=cand.id, status=status, **fields))
        if cv:
            self.doc(a, E.DocumentType.CV, f"cv_{name.split()[0].lower()}.txt", cv, topic)
        self.out["applications"][key] = {"id": str(a.id), "candidate": name, "offer_id": str(offer.id),
                                         "status": status.value, "magic_token": create_magic_token(cand.id, a.id)}
        a._cand = cand
        return a

    def interview(self, a, offer, kind, evaluators, status, start=None, end=None, slots=None, scores=None, recs=None):
        """evaluators: list of (user, skills). scores: {email_key: {criterion_label: points}} => SUBMITTED."""
        iv = self.add(Interview(application_id=a.id, offer_version_id=offer._ver.id, interview_type=kind, start_at=start,
                                end_at=end, proposed_slots=slots or [], status=status, scheduled_by=self.users["coord"].id,
                                location_or_link="Salle B2, siège Doxa (Alger)" if kind != E.InterviewType.HR else "https://meet.doxa.dz/rh",
                                candidate_instructions="Entretien technique de 1h : apportez une pièce d'identité."))
        for u, skills in evaluators:
            ev = Evaluation(interview_id=iv.id, evaluator_id=u.id, offer_version_id=offer._ver.id, assigned_skills=skills)
            key = next(k for k, v in self.users.items() if v is u)
            if scores and key in scores:
                ev.status, ev.submitted_at = E.EvaluationStatus.SUBMITTED, NOW - timedelta(days=2)
                ev.recommendation = E.Recommendation[recs[key]]
                ev.overall_comment = f"Appréciation de {u.full_name}."
                self.add(ev)
                for label, pts in scores[key].items():
                    self.add(EvaluationScore(evaluation_id=ev.id, criterion_id=offer._crit[label].id, score=pts))
            else:
                self.add(ev)
        return iv


def seed(s: Session) -> dict:
    w = World(s)
    Role, OS, AS, IS = E.Role, E.OfferStatus, E.ApplicationStatus, E.InterviewStatus
    w.user("nassim@doxa.dz", "Nassim Hamdi", Role.MANAGER, "Commercial")
    w.user("karim@doxa.dz", "Karim Boudiaf", Role.MANAGER, "IT")
    w.user("lamia@doxa.dz", "Lamia Ferhat", Role.MANAGER, "Marketing")
    w.user("samira@doxa.dz", "Samira Aoudia", Role.DRH, "RH")
    w.user("ines@doxa.dz", "Inès Bensalem", Role.RECRUITER, "RH")
    w.user("yasmine@doxa.dz", "Yasmine Rahmani", Role.RECRUITER, "RH")
    w.user("coord@doxa.dz", "Coordinateur Évaluations", Role.INTERNAL_EVALUATOR, "RH")
    mehdi = w.user("mehdi@doxa.dz", "Mehdi Kaci", Role.OPERATIONAL_EVALUATOR, "IT", ["Architecture logicielle", "Python", "Backend"])
    sofia = w.user("evaluator2@doxa.dz", "Sofia Mansouri", Role.OPERATIONAL_EVALUATOR, "IT", ["PostgreSQL", "Bases de données"])
    w.user("evaluator3@doxa.dz", "Reda Slimani", Role.OPERATIONAL_EVALUATOR, "IT", ["Frontend"])   # never assigned
    w.user("admin@doxa.dz", "Admin Doxa", Role.ADMIN, None)
    nassim, karim, lamia, ines = (w.users[k] for k in ("nassim", "karim", "lamia", "ines"))
    coord = w.users["coord"]

    # evaluators' working hours for the next 14 days (Sun-Thu), 08:00-16:00 UTC
    for u in (mehdi, sofia):
        for n in range(1, 15):
            d = day(n, 8)
            if d.weekday() in (6, 0, 1, 2, 3):
                w.add(AvailabilitySlot(user_id=u.id, start_at=d, end_at=d.replace(hour=16), is_available=True))

    # ---- Scenario 1-2: requests waiting for HR
    w.request("S1_submitted", nassim, "Chargé de clientèle (Tlemcen)", E.RequestStatus.SUBMITTED, ["Tlemcen"], 1,
              "Suivre les nouveaux contrats de l'Ouest.", ["Français", "Anglais"], ["CRM maison"])
    w.request("S2_needs_clarification", karim, "Développeur polyvalent", E.RequestStatus.NEEDS_CLARIFICATION, ["Alger"], 1,
              "Développer des choses.", ["Développement"], [], "Précisez les missions et les compétences indispensables.")

    # ---- Scenario 3-4: offers waiting for the recruiter / the DRH strategy review
    w.offer("S3_offer_draft", nassim, "Chargé de clientèle (Oran)", OS.DRAFT, ["Oran"], ["Français", "Anglais"], ["CRM maison"], headcount=2)
    w.offer("S4_strategy_pending", lamia, "Responsable communication", OS.STRATEGY_PENDING, ["Alger"], ["Rédaction"], ["Outils de design"])

    # ---- Scenario 5: screening, scheduling, candidate space (offer IT, OPEN)
    o3 = w.offer("S5_pipeline", karim, "Analyste de données", OS.OPEN, ["Alger"], ["SQL", "Power BI"], ["Secteur bancaire"])
    cv_bank = "Analyste de données, 4 ans en banque (BEA). Projets de reporting bancaire sous Power BI et SQL."
    w.application("S5_received_banking", o3, "Amine Haddad", "amine@example.com", cv=cv_bank, topic="banking")
    w.application("S5_received_false_positive", o3, "Lydia Meziane", "lydia@example.com", topic="training",
                  cv="Formation de deux jours sur Power BI. Expérience en logistique, pas de projet bancaire.")
    w.application("S5_received_retail", o3, "Yacine Bouzid", "yacine.b@example.com", topic="retail",
                  cv="Vendeur puis responsable de rayon (grande distribution). Excel avancé.")
    w.application("S5_preselected_to_schedule", o3, "Nadia Cherif", "nadia@example.com", AS.PRESELECTED, topic="banking",
                  cv="Data analyst, projets de scoring crédit en banque, Power BI, Python.",
                  preselection_reason="Expérience bancaire et Power BI confirmées.", preselected_by=ines.id)
    a_prop = w.application("S5_interview_proposed", o3, "Rachid Khelifi", "rachid@example.com", AS.INTERVIEW_SCHEDULED,
                           preselection_reason="Bon profil SQL.", preselected_by=ines.id,
                           cv="Analyste BI, SQL et Power BI.", topic="banking")
    w.interview(a_prop, o3, E.InterviewType.TECHNICAL, [(mehdi, ["Architecture logicielle"])], IS.PROPOSED,
                slots=[slot(day(3, 9)), slot(day(3, 11)), slot(day(5, 9))])
    omar = w.application("S5_interview_confirmed", o3, "Omar Belkacem", "omar@example.com", AS.INTERVIEW_SCHEDULED,
                         preselection_reason="Profil complet.", preselected_by=ines.id, cv="Data engineer, SQL, Power BI.")
    clash_start = day(4, 9)
    w.interview(omar, o3, E.InterviewType.TECHNICAL, [(mehdi, ["Architecture logicielle"])], IS.CONFIRMED,
                start=clash_start, end=clash_start + timedelta(hours=1))
    clash = w.application("S5_slot_clash_409", o3, "Meriem Saadi", "meriem@example.com", AS.INTERVIEW_SCHEDULED,
                          preselection_reason="Bon profil.", preselected_by=ines.id, cv="Analyste de données junior, Power BI.")
    w.interview(clash, o3, E.InterviewType.TECHNICAL, [(mehdi, ["Architecture logicielle"])], IS.PROPOSED,
                slots=[slot(clash_start)])

    # ---- Scenario 6: ranking, divergence, transmit, double vote (offer IT, OPEN)
    o4 = w.offer("S6_decision", karim, "Développeur backend", OS.OPEN, ["Alger"], ["Python", "PostgreSQL"], ["FastAPI"])
    both = [(mehdi, ["Architecture logicielle"]), (sofia, ["Bases de données"])]
    tech = IS.COMPLETED

    def evaluated(key, name, email, scores, recs, **fields):
        a = w.application(key, o4, name, email, AS.EVALUATED, preselection_reason="Profil solide.", preselected_by=ines.id,
                          evaluated_at=NOW - timedelta(days=2), retention_expires_at=NOW + timedelta(days=363),
                          cv=f"{name} : développeur backend Python et PostgreSQL.", topic="backend", **fields)
        w.interview(a, o4, E.InterviewType.TECHNICAL, both, tech, start=day(-3, 9), end=day(-3, 10), scores=scores, recs=recs)
        w.audit(coord, "INTERVIEW_COMPLETED", "application", a.id, offer=o4, app=a, version="v1.0")
        return a
    evaluated("S6_divergent_not_transmitted", "Sofiane Brahimi", "sofiane@example.com",
              {"mehdi": {A: 18, R: 18, C: 16}, "evaluator2": {A: 10, R: 9, C: 12}}, {"mehdi": "YES", "evaluator2": "NO"},
              manager_opinion="Je ne retiens pas ce profil : trop junior.", manager_stance=E.ManagerStance.UNFAVORABLE,
              manager_opinion_by=karim.id)
    evaluated("S6_transmitted_votes_pending", "Hana Mokrani", "hana@example.com",
              {"mehdi": {A: 15, R: 16, C: 14}, "evaluator2": {A: 15, R: 14, C: 16}}, {"mehdi": "YES", "evaluator2": "YES"},
              transmitted_at=NOW - timedelta(days=1))
    evaluated("S6_drh_approved_manager_pending", "Khaled Amrani", "khaled@example.com",
              {"mehdi": {A: 17, R: 16, C: 15}, "evaluator2": {A: 16, R: 17, C: 15}}, {"mehdi": "STRONG_YES", "evaluator2": "YES"},
              transmitted_at=NOW - timedelta(days=1), drh_vote=E.FinalVote.APPROVE, drh_comment="Excellent dossier.",
              drh_voted_at=NOW - timedelta(hours=5))

    # ---- Scenario 7: closed offer => evaluator revoked; retention purge; purged => 410
    o5 = w.offer("S7_closed_offer", karim, "Architecte logiciel", OS.CLOSED, ["Alger"], ["Architecture"], [], closed=True)
    dalila = w.application("S7_closed_evaluator_403", o5, "Dalila Hamidi", "dalila@example.com", AS.FINAL_SELECTED,
                           final_outcome=E.FinalOutcome.SELECTED, evaluated_at=NOW - timedelta(days=30),
                           retention_expires_at=NOW + timedelta(days=335), cv="Architecte logiciel, 10 ans.", topic="backend")
    w.interview(dalila, o5, E.InterviewType.TECHNICAL, [(mehdi, ["Architecture logicielle"])], tech,
                start=day(-30, 9), end=day(-30, 10), scores={"mehdi": {A: 18, R: 17, C: 16}}, recs={"mehdi": "STRONG_YES"})
    w.application("S7_purge_me", o5, "Tarek Zidane", "tarek@example.com", AS.FINAL_NOT_SELECTED,
                  final_outcome=E.FinalOutcome.NOT_SELECTED, drh_vote=E.FinalVote.REJECT, manager_vote=E.FinalVote.REJECT,
                  preselection_reason="Dossier ancien", evaluated_at=NOW - timedelta(days=400),
                  retention_expires_at=NOW - timedelta(days=35), cv="Développeur Java, 6 ans.", topic="backend")
    gone = w.application("S7_already_purged_410", o5, "Zineb Lounis", "zineb@example.com", AS.FINAL_NOT_SELECTED,
                         final_outcome=E.FinalOutcome.NOT_SELECTED, evaluated_at=NOW - timedelta(days=500),
                         retention_expires_at=NOW - timedelta(days=135), is_purged=True)
    w.add(Document(application_id=gone.id, doc_type=E.DocumentType.CV, is_purged=True, purged_at=NOW - timedelta(days=100)))
    w.out["applications"]["S7_already_purged_410"]["document_id"] = str(
        s.scalar(select(Document.id).where(Document.application_id == gone.id)))

    # ---- Scenario 8: one candidate, two offers (Sarah)
    o6 = w.offer("S8_marketing_digital", lamia, "Chargé de marketing digital", OS.OPEN, ["Alger"], ["SEO", "Réseaux sociaux"], [])
    o7 = w.offer("S8_communication", lamia, "Chargé de communication", OS.OPEN, ["Alger"], ["Rédaction"], [])
    w.application("S8_sarah_marketing_preselected", o6, "Sarah Mansour", "sarah@example.com", AS.PRESELECTED,
                  preselection_reason="Bon CV marketing.", preselected_by=ines.id, topic="marketing",
                  cv="Sarah Mansour. Étudiante, stage en marketing digital (SEO, réseaux sociaux).")
    w.application("S8_sarah_communication_received", o7, "Sarah Mansour", "sarah@example.com", topic="marketing",
                  cv="Sarah Mansour. Étudiante, projets de communication (rédaction, identité visuelle).")

    # a few notifications
    w.add(Notification(user_id=w.users["samira"].id, type="REQUEST_SUBMITTED", title="Nouvelle demande",
                       body="« Chargé de clientèle (Tlemcen) » attend votre revue.", entity_type="recruitment_request",
                       entity_id=UUID(w.out["requests"]["S1_submitted"])))
    w.add(Notification(user_id=ines.id, type="OFFER_CREATED", title="Nouvelle offre", body="Offre à compléter.",
                       entity_type="job_offer", entity_id=UUID(w.out["offers"]["S3_offer_draft"]["id"])))
    w.out["ids"] = {"ines_user_id": str(ines.id), "mehdi_user_id": str(mehdi.id), "evaluator2_user_id": str(sofia.id),
                    "rag_demo": f"embedding with 1.0 at index {TOPIC['banking']} (banking) and zeros elsewhere, length {w.cfg.embedding_dim}",
                    "documents_written_to_disk": w.docs_ok}
    return w.out


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--reset", action="store_true")
    p.add_argument("--yes", action="store_true")
    args = p.parse_args()
    url = get_settings().database_url.replace("postgresql://", "postgresql+psycopg://", 1)
    engine = create_engine(url)
    with Session(engine) as s:
        if args.reset:
            if not args.yes:
                sys.exit(f"--reset erases ALL data on {engine.url.host}/{engine.url.database}. Add --yes to confirm.")
            tables = ", ".join(f'"{t.name}"' for t in Base.metadata.sorted_tables if t.name != "audit_logs")
            s.execute(text(f"TRUNCATE {tables} RESTART IDENTITY CASCADE"))
        if s.scalar(select(User.id).where(User.email == "nassim@doxa.dz")):
            sys.exit("Already seeded. Use --reset --yes to rebuild (details of the first run: seed_output.json).")
        out = seed(s)
        s.commit()
    Path("seed_output.json").write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Seeded. Password for every account: {PASSWORD}")
    print(f"Accounts: {len(out['users'])}, offers: {len(out['offers'])}, applications: {len(out['applications'])}")
    print("Details (JWTs, magic links, ids): seed_output.json")
    for k, v in out["applications"].items():
        print(f"  {k:36} {v['id']}")


if __name__ == "__main__":
    main()
