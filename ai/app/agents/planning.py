"""Construit une proposition d'entretiens à partir des seules données du Backend.

Aucune écriture ici : le résultat est stocké puis exécuté après confirmation humaine.
"""
from datetime import UTC, datetime, timedelta, timezone

from ..resolver import candidate_name, chosen_evaluators, evaluators, norm, offer_title

LOCAL_TZ = timezone(timedelta(hours=1))  # shortcut: heure d'Alger, sans heure d'été ; zoneinfo si Doxa s'étend.
DAYS = ("lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche")
ACTIVE = ("PROPOSED", "CONFIRMED", "RESCHEDULE_REQUESTED")
MIN_SLOTS = 3  # le Backend exige 3 à 5 créneaux par entretien
MAX_WINDOW_DAYS = 31
GENERIC_WORDS = {"de", "des", "du", "la", "le", "les", "et", "en", "a", "l", "d", "competences", "techniques",
                 "outils", "donnees", "gestion", "conception", "resolution", "problemes"}


def parse_dt(value) -> datetime | None:
    if not isinstance(value, datetime):
        if not isinstance(value, str) or not value.strip():
            return None
        try:
            value = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
        except ValueError:
            return None
    return value if value.tzinfo else value.replace(tzinfo=LOCAL_TZ)


def window(params) -> tuple[datetime, datetime]:
    """Période visée, à partir des dates extraites ou du jour cité."""
    now = datetime.now(LOCAL_TZ)
    start, end = parse_dt(params.get("date_from")), parse_dt(params.get("date_to"))
    if not start:
        text = norm(params.get("date_range") or "")
        midnight = now.replace(hour=0, minute=0, second=0, microsecond=0)
        day = next((i for i, name in enumerate(DAYS) if name in text), None)
        if day is not None:
            delta = (day - now.weekday()) % 7
            start = midnight + timedelta(days=7 if delta == 0 and now.hour >= 18 else delta)
        elif "demain" in text:
            start = midnight + timedelta(days=1)
        elif "aujourd" in text:
            start = midnight
        if start:
            end = end or start + timedelta(days=1)
        else:
            start = now
    end = end or start + timedelta(days=7)
    if end <= start:
        end = start + timedelta(days=1)
    return start.astimezone(UTC), end.astimezone(UTC)


def slot_label(start, end=None) -> str:
    start, end = parse_dt(start), parse_dt(end)
    if not start:
        return "—"
    start = start.astimezone(LOCAL_TZ)
    label = f"{DAYS[start.weekday()]} {start:%d/%m %H:%M}"
    return f"{label}–{end.astimezone(LOCAL_TZ):%H:%M}" if end else label


def covers(evaluator: dict, skill: str) -> bool:
    """Vrai si une compétence déclarée partage un mot significatif avec la compétence demandée."""
    wanted = set(norm(skill).split()) - GENERIC_WORDS
    return any(wanted & set(norm(own).split()) for own in evaluator.get("skills") or [])


def describe(evaluator: dict) -> str:
    return f"{evaluator['full_name']} ({', '.join(evaluator.get('skills') or []) or 'aucune compétence déclarée'})"


def pick_evaluators(people: list[dict], skills: list[str]) -> dict[str, list[str]]:
    """Deux évaluateurs au plus, chacun avec les compétences qu'il couvre et qu'un autre ne couvre pas déjà."""
    remaining, chosen = list(skills), {}
    while remaining and len(chosen) < 2:
        best = max(people, key=lambda p: sum(covers(p, s) for s in remaining), default=None)
        covered = [s for s in remaining if best and covers(best, s)]
        if not covered:
            break
        chosen[str(best["id"])] = covered
        remaining = [s for s in remaining if s not in covered]
    return chosen


def overlaps(a_start, a_end, b_start, b_end) -> bool:
    return a_start < b_end and a_end > b_start


class Planner:
    def __init__(self, api, user, params: dict, choose):
        self.api, self.user, self.params, self.choose = api, user, params, choose
        self.duration = int(params.get("duration_min") or 60)
        self.start, self.end = window(params)
        next_hour = datetime.now(UTC).replace(minute=0, second=0, microsecond=0) + timedelta(hours=1)
        if not (params.get("date_from") or params.get("date_range")):
            # Sans période demandée, on commence demain : le candidat doit avoir le temps de répondre.
            self.start = (datetime.now(LOCAL_TZ) + timedelta(days=1)).replace(
                hour=0, minute=0, second=0, microsecond=0).astimezone(UTC)
        self.start = max(self.start, next_hour)
        self.end = min(self.end, self.start + timedelta(days=MAX_WINDOW_DAYS))
        self.wider_end = min(self.end + timedelta(days=7), self.start + timedelta(days=MAX_WINDOW_DAYS))
        self.source = (parse_dt(params.get("source_from")), parse_dt(params.get("source_to")))
        self.taken: list[tuple[set[str], datetime, datetime]] = []
        self.offers: dict[str, dict] = {}
        self.days: dict[tuple, list[dict]] = {}
        self.rows: list[dict] = []
        self.notes: list[str] = []
        self.commits: list[dict] = []
        self.reschedules: list[dict] = []

    async def load(self):
        self.people = await evaluators(self.api, self.user)
        self.by_id = {str(p["id"]): p for p in self.people}
        self.forced = await chosen_evaluators(self.api, self.user, self.params.get("with_evaluator_names") or [])

    async def offer(self, offer_id: str) -> dict:
        if offer_id not in self.offers:
            self.offers[offer_id] = await self.api.get(self.user, f"/offers/{offer_id}")
        return self.offers[offer_id]

    def names(self, ids) -> str:
        return ", ".join(self.by_id.get(i, {}).get("full_name", "évaluateur inconnu") for i in ids)

    async def free_slots(self, ids: list[str], constraint: str | None, end: datetime) -> list[dict]:
        """Créneaux libres pour tous les évaluateurs, jour par jour (le Backend en renvoie 10 par appel)."""
        found: list[dict] = []
        absent = self.params.get("evaluator_id")
        day = self.start
        while day < end:
            stop = min((day.astimezone(LOCAL_TZ) + timedelta(days=1)).replace(
                hour=0, minute=0, second=0, microsecond=0).astimezone(UTC), end)
            if stop - day >= timedelta(minutes=self.duration):
                key = (*ids, day, stop)
                if key not in self.days:
                    self.days[key] = await self.api.get(
                        self.user, "/availability/slots", evaluator_ids=",".join(ids),
                        date_from=day.isoformat(), date_to=stop.isoformat(), duration_min=self.duration,
                    )
                found += self.days[key]
            day = stop
        usable = []
        for slot in found:
            start, stop = parse_dt(slot["start_at"]), parse_dt(slot["end_at"])
            if any(who & set(ids) and overlaps(start, stop, a, b) for who, a, b in self.taken):
                continue
            if absent in ids and all(self.source) and overlaps(start, stop, *self.source):
                continue
            usable.append({"id": f"c{len(usable) + 1}", "start_at": slot["start_at"], "end_at": slot["end_at"]})
        if constraint and usable:
            kept = await self.choose(
                constraint, [{"id": s["id"], "creneau": slot_label(s["start_at"], s["end_at"])} for s in usable]
            )
            usable = [s for s in usable if s["id"] in kept]
        return usable

    @staticmethod
    def spread(slots: list[dict]) -> list[dict]:
        """Trois créneaux répartis sur des jours différents quand c'est possible."""
        rank: dict = {}
        order = []
        for slot in slots:
            day = parse_dt(slot["start_at"]).astimezone(LOCAL_TZ).date()
            rank[day] = rank.get(day, 0) + 1
            order.append((rank[day], slot["start_at"], slot))
        return sorted((s for _, _, s in sorted(order, key=lambda o: o[:2])[:MIN_SLOTS]), key=lambda s: s["start_at"])

    async def reserve(self, options: list[dict[str, list[str]]], constraint: str | None):
        """Essaie chaque équipe sur la période, puis sur une période élargie de 7 jours."""
        for end in dict.fromkeys((self.end, self.wider_end)):
            for team in options:
                slots = self.spread(await self.free_slots(list(team), constraint, end))
                if len(slots) == MIN_SLOTS:
                    for slot in slots:
                        self.taken.append((set(team), parse_dt(slot["start_at"]), parse_dt(slot["end_at"])))
                    return team, [{"start_at": s["start_at"], "end_at": s["end_at"]} for s in slots], end > self.end
        return None, [], False

    def add_row(self, name, title, before, team, slots, extra=""):
        times = " ou ".join(slot_label(s["start_at"], s["end_at"]) for s in slots)
        self.rows.append({
            "label": f"{name} — {title}",
            "before": before,
            "after": f"{times} ; avec {self.names(team)}{extra}",
        })

    def details(self) -> dict:
        return {
            "location_or_link": self.params.get("location_or_link")
            or "Lieu ou lien communiqué par l'évaluateur interne",
            "candidate_instructions": self.params.get("candidate_instructions")
            or "Choisissez le créneau qui vous convient parmi les propositions.",
        }

    # ── Nouveaux entretiens ─────────────────────────────────────────────

    async def plan(self) -> str | None:
        ids = self.params.get("application_ids") or []
        if ids:
            applications = [await self.api.get(self.user, f"/applications/{i}") for i in ids]
        else:
            page = await self.api.get(
                self.user, f"/offers/{self.params['offer_id']}/applications", status="PRESELECTED", size=100
            )
            applications = page["items"]
        if not applications:
            title = offer_title(await self.offer(self.params["offer_id"]))
            return f"Aucun candidat présélectionné n'attend d'entretien pour « {title} »."

        busy = {
            str(iv["application_id"])
            for iv in await self.api.get(self.user, "/interviews") if iv["status"] in ACTIVE
        }
        for application in applications:
            app_id, name = str(application["id"]), candidate_name(application)
            if application["status"] not in ("PRESELECTED", "COMPLEMENT_REQUESTED", "INTERVIEW_SCHEDULED"):
                self.notes.append(f"{name} : la candidature n'est pas à l'étape des entretiens.")
                continue
            if app_id in busy:
                self.notes.append(f"{name} a déjà un entretien en cours : demandez plutôt une reprogrammation.")
                continue
            offer = await self.offer(str(application["offer_id"]))
            title = offer_title(offer)
            asked = self.params.get("required_skills") or []
            skills = asked or await self.offer_skills(offer)
            if self.forced:
                team = {i: [s for s in skills if covers(self.by_id[i], s)] or skills for i in self.forced}
            else:
                team = pick_evaluators(self.people, skills)
            covered = {s for i in team for s in skills if covers(self.by_id[i], s)}
            required = asked or self.must_have(offer)
            missing = [s for s in required if s not in covered]
            if not team:
                return (
                    f"Aucun évaluateur n'a déclaré ces compétences : {', '.join(skills)}. "
                    f"Évaluateurs connus : {' ; '.join(describe(p) for p in self.people)}. "
                    "Avec qui voulez-vous planifier ?"
                )
            if missing:
                self.notes.append(f"« {title} » : aucun évaluateur retenu n'a déclaré {', '.join(missing)}.")
            chosen, slots, widened = await self.reserve([team], self.params.get("candidate_constraint"))
            if not chosen:
                self.notes.append(f"{name} : moins de {MIN_SLOTS} créneaux libres avec {self.names(team)}.")
                continue
            if widened:
                self.notes.append(f"{name} : période élargie de 7 jours, faute de créneaux.")
            self.add_row(name, title, "Aucun entretien", chosen, slots)
            self.commit_item(app_id, self.params.get("interview_type"), chosen, slots, self.details())
        return None

    @staticmethod
    def must_have(offer: dict) -> list[str]:
        qualifications = (offer.get("current_version") or {}).get("qualifications") or ""
        return [s.strip() for s in qualifications.replace(";", ",").replace("\n", ",").split(",") if s.strip()]

    async def offer_skills(self, offer: dict) -> list[str]:
        grid = await self.api.get(self.user, f"/offers/{offer['id']}/grid")
        return list(dict.fromkeys(self.must_have(offer) + [c["label"] for c in grid.get("criteria", [])]))

    def commit_item(self, app_id, interview_type, team, slots, details):
        kind = str(interview_type or "").upper()
        self.commits.append({
            "application_id": app_id,
            "interview_type": kind if kind in ("HR", "TECHNICAL", "PRACTICAL_TEST", "MANAGER") else "TECHNICAL",
            "evaluator_assignments": [{"evaluator_id": i, "assigned_skills": s} for i, s in team.items()],
            "proposed_slots": slots,
            **details,
        })

    # ── Entretiens à déplacer ───────────────────────────────────────────

    async def targets(self) -> list[dict]:
        interviews = await self.api.get(self.user, "/interviews", offer_id=self.params.get("offer_id"))
        # Seul le dernier entretien d'une candidature compte : les précédents ont déjà été remplacés.
        latest = {str(iv["application_id"]): iv for iv in reversed(interviews)}
        found = [iv for iv in latest.values() if iv["status"] in (*ACTIVE, "CANCELLED_EVALUATOR")]
        if self.params.get("interview_id"):
            return [iv for iv in found if str(iv["id"]) == self.params["interview_id"]]
        if self.params.get("application_ids"):
            found = [iv for iv in found if str(iv["application_id"]) in self.params["application_ids"]]
        absent = self.params.get("evaluator_id")
        if absent:
            found = [iv for iv in found if absent in [str(e["evaluator_id"]) for e in iv["evaluators"]]]
        if all(self.source):
            def planned(iv):
                times = [(iv["start_at"], iv["end_at"])] if iv.get("start_at") else [
                    (s["start_at"], s["end_at"]) for s in iv["proposed_slots"]]
                return any(overlaps(parse_dt(a), parse_dt(b), *self.source) for a, b in times)
            found = [iv for iv in found if planned(iv)]
        elif not self.params.get("application_ids"):
            waiting = [iv for iv in found if iv["status"] in ("CANCELLED_EVALUATOR", "RESCHEDULE_REQUESTED")]
            if waiting and len(waiting) < len(found):
                self.notes.append("Seuls les entretiens annulés ou à reporter sont proposés ; les autres restent inchangés.")
            found = waiting or found
        return found

    def replacements(self, iv: dict) -> list[dict[str, list[str]]]:
        """Équipes possibles pour un entretien annulé : la même, puis un remplaçant compétent."""
        team = {str(e["evaluator_id"]): e["assigned_skills"] for e in iv["evaluators"]}
        skills = list(dict.fromkeys(s for own in team.values() for s in own))
        if self.forced:
            return [{i: [s for s in skills if covers(self.by_id[i], s)] or skills for i in self.forced}]
        options = [team]
        absent = self.params.get("evaluator_id")
        for leaving in [absent] if absent in team else list(team):
            for person in self.people:
                covered = [s for s in team[leaving] if covers(person, s)]
                if str(person["id"]) not in team and covered:
                    options.append({**{i: s for i, s in team.items() if i != leaving}, str(person["id"]): covered})
        return options

    async def reschedule(self) -> str | None:
        interviews = await self.targets()
        if not interviews:
            return "Aucun entretien à déplacer ne correspond à cette demande."
        for iv in interviews:
            application = await self.api.get(self.user, f"/applications/{iv['application_id']}")
            name = candidate_name(application)
            title = offer_title(await self.offer(str(application["offer_id"])))
            team = {str(e["evaluator_id"]): e["assigned_skills"] for e in iv["evaluators"]}
            cancelled = iv["status"] == "CANCELLED_EVALUATOR"
            if self.forced and not cancelled and set(self.forced) != set(team):
                self.notes.append(
                    f"{name} : l'entretien est encore actif avec {self.names(team)}. Changer d'évaluateur "
                    "n'est possible qu'après son désistement : il doit d'abord signaler son indisponibilité."
                )
                continue
            constraint = self.params.get("candidate_constraint") or iv.get("candidate_constraint_text")
            chosen, slots, widened = await self.reserve(self.replacements(iv) if cancelled else [team], constraint)
            before = slot_label(iv.get("start_at"), iv.get("end_at")) if iv.get("start_at") else "Créneaux proposés"
            before += f" ; avec {self.names(team)}" + (" (désisté)" if cancelled else "")
            if not chosen:
                skills = ", ".join(dict.fromkeys(s for own in team.values() for s in own))
                hint = (
                    f" Aucun autre évaluateur disponible n'a déclaré {skills}. Évaluateurs : "
                    f"{' ; '.join(describe(p) for p in self.people if str(p['id']) not in team)}. "
                    "Vous pouvez en désigner un, par exemple « avec … »."
                ) if cancelled else ""
                self.notes.append(f"{name} : moins de {MIN_SLOTS} créneaux libres avec {self.names(team)}.{hint}")
                continue
            if widened:
                self.notes.append(f"{name} : période élargie de 7 jours, faute de créneaux.")
            self.add_row(name, title, before, chosen, slots, " (remplaçant)" if set(chosen) != set(team) else "")
            details = {
                "location_or_link": self.params.get("location_or_link") or iv["location_or_link"],
                "candidate_instructions": self.params.get("candidate_instructions") or iv["candidate_instructions"],
            }
            if cancelled:
                self.commit_item(str(iv["application_id"]), iv["interview_type"], chosen, slots, details)
            else:
                self.reschedules.append({
                    "interview_id": str(iv["id"]),
                    "label": name,
                    "body": {
                        "proposed_slots": slots,
                        "reason": self.params.get("reason") or "Reprogrammation demandée par l'évaluateur interne",
                        **details,
                    },
                })
        return None

    async def result(self) -> dict:
        out: dict = {"slots": self.rows, "notes": self.notes}
        if self.commits:
            # Cet appel fournit le jeton exigé par scheduling/commit ; les créneaux et évaluateurs retenus sont les nôtres.
            token = await self.api.post(self.user, "/ai-tools/scheduling/propose", {
                "application_ids": [c["application_id"] for c in self.commits],
                "required_skills": [],
                "date_from": self.start.isoformat(),
                "date_to": self.wider_end.isoformat(),
                "duration_min": self.duration,
            })
            out["commit"] = {"confirmation_token": token["confirmation_token"], "proposals": self.commits}
            out["expires_at"] = parse_dt(token["expires_at"]).timestamp()
        if self.reschedules:
            out["reschedules"] = self.reschedules
        if not self.rows:
            out["clarification"] = " ".join(self.notes) or "Aucun créneau compatible n'a été trouvé."
        return out


async def build(api, user, params: dict, choose) -> dict:
    planner = Planner(api, user, params, choose)
    await planner.load()
    problem = await (planner.plan() if params["intent"] == "PLAN" else planner.reschedule())
    if problem:
        return {"slots": [], "clarification": problem}
    return await planner.result()
