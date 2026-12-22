"""Replays the seeded scenarios against the live API code. Run after seeding: python -m app.scripts.smoke_seed"""
import asyncio, json
from datetime import UTC, datetime, timedelta
from httpx import ASGITransport, AsyncClient
from app.main import app

S = json.load(open("seed_output.json", encoding="utf-8"))
H = lambda who: {"Authorization": "Bearer " + S["users"][who + "@doxa.dz"]["jwt"]}
APP = lambda k: S["applications"][k]["id"]
OFFER = lambda k: S["offers"][k]["id"]
results = []

async def main():
    async with AsyncClient(transport=ASGITransport(app=app, raise_app_exceptions=False), base_url="http://t/api/v1") as c:
        async def check(name, resp, status, code=None, show=None):
            ok = resp.status_code == status and (code is None or resp.json().get("code") == code)
            results.append(ok)
            extra = show(resp.json()) if show and resp.status_code < 400 else ""
            print(("PASS " if ok else "FAIL "), name, resp.status_code, "" if ok else resp.text[:200], extra)
        P, G = c.post, c.get
        await check("1 DRH approves S1 request", await P(f"/requests/{S['requests']['S1_submitted']}/review", headers=H("samira"),
            json={"decision": "APPROVED", "comment": "OK", "recruiter_id": S["ids"]["ines_user_id"]}), 200)
        await check("2 Manager sees clarification request", await G(f"/requests/{S['requests']['S2_needs_clarification']}", headers=H("karim")), 200)
        await check("3 Recruiter proposes strategy", await P(f"/offers/{OFFER('S3_offer_draft')}/strategy", headers=H("ines"),
            json={"channels": ["INTERNAL", "JOBBOARD"], "notes": "test"}), 201)
        await check("4 DRH approves strategy", await P(f"/offers/{OFFER('S4_strategy_pending')}/strategy/review", headers=H("samira"),
            json={"decision": "APPROVED", "comment": "ok"}), 200)
        await check("5a Recruiter preselects", await P(f"/applications/{APP('S5_received_banking')}/preselect", headers=H("ines"),
            json={"decision": "PRESELECTED", "reason": "Banque + Power BI"}), 200)
        await check("5b Recruiter search by name (q=Amine)", await G(f"/offers/{OFFER('S5_pipeline')}/applications?q=Amine", headers=H("ines")), 200,
                    show=lambda j: f"-> {j.get('total', len(j.get('items', [])))} result(s)")
        st = datetime.now(UTC).replace(minute=0, second=0, microsecond=0) + timedelta(days=9)
        rng = [{"start_at": (st + timedelta(hours=h)).isoformat(), "end_at": (st + timedelta(hours=h + 1)).isoformat()} for h in (0, 2, 4)]
        await check("5c Coordinator schedules interview", await P("/interviews", headers=H("coord"), json={
            "application_id": APP("S5_preselected_to_schedule"), "interview_type": "TECHNICAL",
            "evaluator_assignments": [{"evaluator_id": S["ids"]["mehdi_user_id"], "assigned_skills": ["Architecture"]}],
            "proposed_slots": rng, "location_or_link": "Salle B2", "candidate_instructions": "Pièce d'identité"}), 201)
        tok = S["applications"]["S5_interview_proposed"]["magic_token"]
        space = await G(f"/candidate/magic/{tok}", headers={})
        await check("5d Candidate opens magic link", space, 200)
        iv = space.json()["interviews"][0] if "interviews" in space.json() else space.json()["applications"][0]["interviews"][0]
        sid = iv["proposed_slots"][0]["slot_id"]
        await check("5e Candidate selects slot", await P(f"/candidate/magic/{tok}/select-slot", json={"interview_id": iv["id"], "slot_id": sid}), 200)
        t2 = S["applications"]["S5_slot_clash_409"]["magic_token"]
        sp2 = (await G(f"/candidate/magic/{t2}")).json()
        iv2 = sp2["interviews"][0] if "interviews" in sp2 else sp2["applications"][0]["interviews"][0]
        await check("5f Double booking => 409", await P(f"/candidate/magic/{t2}/select-slot",
            json={"interview_id": iv2["id"], "slot_id": iv2["proposed_slots"][0]["slot_id"]}), 409, "SLOT_UNAVAILABLE")
        await check("6a Ranking flags divergence", await G(f"/offers/{OFFER('S6_decision')}/ranking", headers=H("ines")), 200,
                    show=lambda j: "-> " + str([(x.get("candidate_name"), x.get("official_score"), x.get("has_divergence")) for x in j.get("candidates", [])]))
        await check("6b Recruiter transmits divergent application", await P(f"/applications/{APP('S6_divergent_not_transmitted')}/transmit-to-drh", headers=H("ines")), 200)
        await check("6c Hana: DRH requests complement", await P(f"/applications/{APP('S6_transmitted_votes_pending')}/final-decision/vote",
            headers=H("samira"), json={"vote": "REQUEST_COMPLEMENT", "comment": "Un avis de plus"}), 200)
        await check("6d Khaled: manager approves => SELECTED", await P(f"/applications/{APP('S6_drh_approved_manager_pending')}/final-decision/vote",
            headers=H("karim"), json={"vote": "APPROVE", "comment": "Oui"}), 200,
            show=lambda j: "-> " + str(j.get("final_outcome")))
        await check("7a Evaluator on closed offer => 403", await G(f"/applications/{APP('S7_closed_evaluator_403')}", headers=H("mehdi")), 403, "OFFER_CLOSED_ACCESS_REVOKED")
        await check("7b Other manager cannot see IT dossier", await G(f"/applications/{APP('S6_transmitted_votes_pending')}", headers=H("nassim")), 403)
        await check("7c Unassigned evaluator => 403", await G(f"/applications/{APP('S5_interview_confirmed')}", headers=H("evaluator3")), 403)
        await check("7d Purge", await P("/admin/retention/purge", headers=H("samira")), 200, show=lambda j: "-> " + json.dumps(j)[:120])
        await check("7e Purged application => 410", await G(f"/applications/{APP('S7_purge_me')}", headers=H("samira")), 410)
        await check("7f Purged document => 410", await G(f"/documents/{S['applications']['S7_already_purged_410']['document_id']}/download", headers=H("samira")), 410)
        await check("8 Audit trail of an offer", await G(f"/audit-logs?offer_id={OFFER('S6_decision')}", headers=H("samira")), 200)
        await check("9 Free slots for both evaluators", await G(f"/availability/slots?evaluator_ids={S['ids']['mehdi_user_id']},{S['ids']['evaluator2_user_id']}"
            f"&date_from={datetime.now(UTC).strftime('%Y-%m-%dT%H:%M:%SZ')}&date_to={(datetime.now(UTC)+timedelta(days=10)).strftime('%Y-%m-%dT%H:%M:%SZ')}&duration_min=60", headers=H("coord")), 200,
            show=lambda j: f"-> {len(j)} slots")
    print(f"\n{sum(results)}/{len(results)} checks passed")
asyncio.run(main())
