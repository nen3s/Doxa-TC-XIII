// Interactive in-memory mock store used when VITE_USE_MOCKS=true.
// Every mutation persists across role switches during a browser session so the
// full 9-step recruitment flow can be exercised end-to-end without Docker/Python.
import type {
  AIResponse,
  Application,
  AuditLog,
  Criterion,
  DocumentItem,
  Evaluation,
  FinalDecision,
  Interview,
  JobOffer,
  JobOfferDetail,
  Notification,
  RankedCandidate,
  RecruitmentRequest,
  User,
} from "./types";
import type { Role } from "./enums";

const now = () => new Date().toISOString();
const plusDays = (days: number, hour = 10, min = 0) => {
  const d = new Date();
  d.setDate(d.getDate() + days);
  d.setHours(hour, min, 0, 0);
  return d.toISOString();
};
const minusDays = (days: number) => {
  const d = new Date();
  d.setDate(d.getDate() - days);
  return d.toISOString();
};

export const DEMO_USERS: Record<Exclude<Role, "CANDIDATE">, User> = {
  MANAGER: {
    id: "u-manager",
    email: "karim.boudiaf@doxa.dz",
    full_name: "Karim Boudiaf",
    role: "MANAGER",
    department: "Ingénierie & Data",
    title: "Dir. Ingénierie",
    skills: [],
  },
  DRH: {
    id: "u-drh",
    email: "nadia.benali@doxa.dz",
    full_name: "Nadia Benali",
    role: "DRH",
    department: "Ressources Humaines",
    title: "Directrice RH",
    skills: [],
  },
  RECRUITER: {
    id: "u-recruiter",
    email: "ines.mansouri@doxa.dz",
    full_name: "Inès Mansouri",
    role: "RECRUITER",
    department: "Acquisition de talents",
    title: "Recruteuse senior",
    skills: [],
  },
  INTERNAL_EVALUATOR: {
    id: "u-coord",
    email: "sofiane.khelifi@doxa.dz",
    full_name: "Sofiane Khelifi",
    role: "INTERNAL_EVALUATOR",
    department: "Ressources Humaines",
    title: "Évaluateur interne",
    skills: ["Entretien RH", "Culture Doxa"],
  },
  OPERATIONAL_EVALUATOR: {
    id: "u-mehdi",
    email: "mehdi.rahmani@doxa.dz",
    full_name: "Mehdi Rahmani",
    role: "OPERATIONAL_EVALUATOR",
    department: "Ingénierie & Data",
    title: "Lead Architecte",
    skills: ["Architecture", "Power BI", "SQL", "Cloud AWS"],
  },
};

export const ALL_MOCK_USERS: User[] = [
  ...Object.values(DEMO_USERS),
  {
    id: "u-samira",
    email: "samira.hadj@doxa.dz",
    full_name: "Samira Hadj",
    role: "OPERATIONAL_EVALUATOR",
    department: "Ingénierie & Data",
    title: "Data Engineer Senior",
    skills: ["Bases de données", "SQL", "Python", "ETL"],
  },
  {
    id: "u-youssef",
    email: "youssef.kaci@doxa.dz",
    full_name: "Youssef Kaci",
    role: "OPERATIONAL_EVALUATOR",
    department: "Sécurité & Infra",
    title: "Ingénieur Cybersécurité",
    skills: ["Cloud AWS", "Kubernetes", "Sécurité"],
  },
];

export interface MockState {
  requests: RecruitmentRequest[];
  offers: JobOfferDetail[];
  applications: Application[];
  documents: DocumentItem[];
  interviews: Interview[];
  evaluations: Evaluation[];
  decisions: Record<string, FinalDecision>;
  auditLogs: AuditLog[];
  notifications: Notification[];
  candidateMagicMap: Record<string, string>; // token -> application_id
  takenSlots: string[]; // slot_ids reserved concurrently (to test 409)
  pendingActions: Record<string, AIResponse["proposed_action"]>;
  seq: number;
}

const defaultCriteria = (prefix: string): Criterion[] => [
  { id: `${prefix}-c1`, label: "Architecture & conception technique", category: "TECH", weight: 35, max_score: 20 },
  { id: `${prefix}-c2`, label: "Expérience Power BI / secteur bancaire", category: "MUST_HAVE", weight: 30, max_score: 20 },
  { id: `${prefix}-c3`, label: "Raisonnement & résolution de problèmes", category: "REASONING", weight: 20, max_score: 20 },
  { id: `${prefix}-c4`, label: "Communication & travail d'équipe", category: "SOFT", weight: 15, max_score: 20 },
];

function createInitialState(): MockState {
  return {
    seq: 100,
    requests: [
      {
        id: "req-1",
        requester_id: "u-manager",
        requester_name: "Karim Boudiaf",
        department: "Ingénierie & Data",
        title: "Analyste Data Senior (BI Bancaire)",
        reason: "WORKLOAD",
        workload_context: "Nouveau programme de reporting réglementaire pour 4 banques partenaires.",
        locations: ["Alger", "Oran"],
        headcount: 2,
        target_date: "2027-02-28",
        missions:
          "Concevoir et maintenir des tableaux de bord Power BI réglementaires, modéliser les flux de données bancaires et accompagner les équipes métier.",
        must_have_skills: ["Power BI", "SQL avancé", "Modélisation BI", "Secteur bancaire"],
        learnable_skills: ["Azure Synapse", "dbt"],
        proposed_criteria: defaultCriteria("o1").map(({ id: _id, ...rest }) => rest),
        status: "APPROVED",
        drh_comment: "Besoin validé. Grille figée v1.0 et fiche transmise au recrutement.",
        offer_id: "off-1",
        created_at: minusDays(24),
        updated_at: minusDays(21),
      },
      {
        id: "req-2",
        requester_id: "u-manager",
        requester_name: "Karim Boudiaf",
        department: "Ingénierie & Data",
        title: "Ingénieur Cloud & Sécurité",
        reason: "DEPARTURE",
        replaced_person: "Tarek Meziane",
        locations: ["Alger"],
        headcount: 1,
        target_date: "2027-03-15",
        missions: "Piloter l'infrastructure AWS, renforcer la sécurité applicative et automatiser le CI/CD.",
        must_have_skills: ["Cloud AWS", "Kubernetes", "IAM / Sécurité"],
        learnable_skills: ["Terraform avancé"],
        proposed_criteria: [
          { label: "Sécurité Cloud & IAM", category: "MUST_HAVE", weight: 40, max_score: 20 },
          { label: "Architecture AWS / Kubernetes", category: "TECH", weight: 35, max_score: 20 },
          { label: "Diagnostic d'incidents", category: "REASONING", weight: 25, max_score: 20 },
        ],
        status: "NEEDS_CLARIFICATION",
        drh_comment:
          "Merci de préciser le niveau de séniorité attendu (3 ou 5 ans ?) et si l'astreinte week-end est obligatoire avant validation.",
        offer_id: null,
        created_at: minusDays(6),
        updated_at: minusDays(2),
      },
      {
        id: "req-3",
        requester_id: "u-manager",
        requester_name: "Karim Boudiaf",
        department: "Ingénierie & Data",
        title: "Développeur Backend Python",
        reason: "CREATION",
        locations: ["Oran", "Tlemcen"],
        headcount: 2,
        target_date: "2027-04-30",
        missions: "Développer les API FastAPI du cœur produit, garantir la qualité et la performance PostgreSQL.",
        must_have_skills: ["Python", "FastAPI", "PostgreSQL"],
        learnable_skills: ["pgvector", "Docker"],
        proposed_criteria: [
          { label: "Maîtrise Python & FastAPI", category: "TECH", weight: 40, max_score: 20 },
          { label: "Modélisation SQL / PostgreSQL", category: "MUST_HAVE", weight: 30, max_score: 20 },
          { label: "Rigueur & tests", category: "REASONING", weight: 30, max_score: 20 },
        ],
        status: "SUBMITTED",
        drh_comment: null,
        offer_id: null,
        created_at: minusDays(3),
        updated_at: minusDays(3),
      },
      {
        id: "req-4",
        requester_id: "u-manager",
        requester_name: "Karim Boudiaf",
        department: "Ingénierie & Data",
        title: "Architecte Solutions (Archive 2025)",
        reason: "CREATION",
        locations: ["Alger"],
        headcount: 1,
        target_date: "2025-09-01",
        missions: "Définition de l'architecture cible SI.",
        must_have_skills: ["Architecture"],
        learnable_skills: [],
        proposed_criteria: [
          { label: "Architecture", category: "TECH", weight: 100, max_score: 20 },
        ],
        status: "APPROVED",
        drh_comment: "Validé et clôturé en 2025.",
        offer_id: "off-closed",
        created_at: minusDays(420),
        updated_at: minusDays(390),
      },
    ],
    offers: [
      {
        id: "off-1",
        request_id: "req-1",
        recruiter_id: "u-recruiter",
        department: "Ingénierie & Data",
        status: "OPEN",
        current_version: {
          id: "v-1-1",
          offer_id: "off-1",
          version_number: "v1.1",
          title: "Analyste Data Senior (BI Bancaire)",
          description:
            "Rejoignez l'équipe Data de Doxa pour concevoir des tableaux de bord Power BI réglementaires destinés à nos partenaires bancaires.",
          locations: ["Alger", "Oran"],
          qualifications: "Bac+5 Data/Info, 4+ ans d'expérience Power BI en environnement bancaire, SQL avancé.",
          conditions: "CDI · Hybride 2j/semaine · Mutuelle premium",
          is_frozen: true,
          created_by: "u-recruiter",
          created_at: minusDays(18),
        },
        versions: [
          {
            id: "v-1-0",
            offer_id: "off-1",
            version_number: "v1.0",
            title: "Analyste Data Senior (BI Bancaire)",
            description: "Brouillon initial généré à la validation du besoin par la DRH.",
            locations: ["Alger", "Oran"],
            qualifications: "Power BI, SQL avancé, Modélisation BI, Secteur bancaire",
            conditions: "CDI",
            is_frozen: true,
            created_by: "u-drh",
            created_at: minusDays(21),
          },
          {
            id: "v-1-1",
            offer_id: "off-1",
            version_number: "v1.1",
            title: "Analyste Data Senior (BI Bancaire)",
            description:
              "Rejoignez l'équipe Data de Doxa pour concevoir des tableaux de bord Power BI réglementaires destinés à nos partenaires bancaires.",
            locations: ["Alger", "Oran"],
            qualifications: "Bac+5 Data/Info, 4+ ans d'expérience Power BI en environnement bancaire, SQL avancé.",
            conditions: "CDI · Hybride 2j/semaine · Mutuelle premium",
            is_frozen: true,
            created_by: "u-recruiter",
            created_at: minusDays(18),
          },
        ],
        strategy_channels: ["INTERNAL", "JOBBOARD", "NETWORK"],
        strategy_notes: "Priorité à la mobilité interne puis sourcing ciblé profils banque/BI sur LinkedIn.",
        strategy_status: "APPROVED",
        strategy_validated_by: "u-drh",
        strategy_drh_comment: "Stratégie approuvée — diffusion interne uniquement.",
        grid_validated_by: "u-drh",
        grid_frozen_at: minusDays(21),
        closed_by: null,
        closed_at: null,
        created_at: minusDays(21),
        criteria: defaultCriteria("o1"),
        has_alert: true,
      },
      {
        id: "off-2",
        request_id: "req-2",
        recruiter_id: "u-recruiter",
        department: "Ingénierie & Data",
        status: "STRATEGY_PENDING",
        current_version: {
          id: "v-2-0",
          offer_id: "off-2",
          version_number: "v1.0",
          title: "Chef de Projet Data (Stratégie en attente)",
          description: "Coordination des projets analytiques multi-sites et gouvernance des indicateurs.",
          locations: ["Alger"],
          qualifications: "3+ ans en pilotage data, SQL, gestion parties prenantes.",
          conditions: "CDI · Présentiel / Hybride",
          is_frozen: false,
          created_by: "u-recruiter",
          created_at: minusDays(4),
        },
        versions: [
          {
            id: "v-2-0",
            offer_id: "off-2",
            version_number: "v1.0",
            title: "Chef de Projet Data (Stratégie en attente)",
            description: "Coordination des projets analytiques multi-sites et gouvernance des indicateurs.",
            locations: ["Alger"],
            qualifications: "3+ ans en pilotage data, SQL, gestion parties prenantes.",
            conditions: "CDI · Présentiel / Hybride",
            is_frozen: false,
            created_by: "u-recruiter",
            created_at: minusDays(4),
          },
        ],
        strategy_channels: ["INTERNAL", "AGENCY"],
        strategy_notes: "Marché tendu : recours ponctuel à un cabinet spécialisé data si mobilité interne insuffisante.",
        strategy_status: "PROPOSED",
        strategy_validated_by: null,
        strategy_drh_comment: null,
        grid_validated_by: "u-drh",
        grid_frozen_at: minusDays(4),
        closed_by: null,
        closed_at: null,
        created_at: minusDays(5),
        criteria: [
          { id: "o2-c1", label: "Pilotage & gouvernance", category: "MUST_HAVE", weight: 50, max_score: 20 },
          { id: "o2-c2", label: "Culture data & SQL", category: "TECH", weight: 50, max_score: 20 },
        ],
        has_alert: false,
      },
      {
        id: "off-closed",
        request_id: "req-4",
        recruiter_id: "u-recruiter",
        department: "Ingénierie & Data",
        status: "CLOSED",
        current_version: {
          id: "v-3-0",
          offer_id: "off-closed",
          version_number: "v1.0",
          title: "Architecte Solutions (Clôturée)",
          description: "Campagne 2025 clôturée par le recruteur. Accès évaluateurs opérationnels révoqué.",
          locations: ["Alger"],
          qualifications: "Architecture SI, Cloud",
          conditions: "CDI",
          is_frozen: true,
          created_by: "u-recruiter",
          created_at: minusDays(410),
        },
        versions: [
          {
            id: "v-3-0",
            offer_id: "off-closed",
            version_number: "v1.0",
            title: "Architecte Solutions (Clôturée)",
            description: "Campagne 2025 clôturée par le recruteur. Accès évaluateurs opérationnels révoqué.",
            locations: ["Alger"],
            qualifications: "Architecture SI, Cloud",
            conditions: "CDI",
            is_frozen: true,
            created_by: "u-recruiter",
            created_at: minusDays(410),
          },
        ],
        strategy_channels: ["INTERNAL", "NETWORK"],
        strategy_notes: "Recrutement finalisé.",
        strategy_status: "APPROVED",
        strategy_validated_by: "u-drh",
        strategy_drh_comment: "OK",
        grid_validated_by: "u-drh",
        grid_frozen_at: minusDays(410),
        closed_by: "u-recruiter",
        closed_at: minusDays(385),
        created_at: minusDays(410),
        criteria: [
          { id: "o3-c1", label: "Architecture", category: "TECH", weight: 100, max_score: 20 },
        ],
        has_alert: false,
      },
    ],
    applications: [
      {
        id: "app-amine",
        offer_id: "off-1",
        offer_title: "Analyste Data Senior (BI Bancaire)",
        candidate: {
          id: "c-amine",
          full_name: "Amine Touati",
          email: "amine.touati@mail.dz",
          phone: "+213 550 11 22 33",
        },
        status: "EVALUATED",
        preselection_reason: "4 ans d'expérience Power BI en environnement bancaire réglementaire.",
        manager_opinion: "Profil technique solide mais doutes sur le pilotage des comités métier.",
        manager_stance: "UNFAVORABLE",
        manager_opinion_requested: true,
        created_at: minusDays(15),
        evaluated_at: minusDays(2),
        retention_expires_at: plusDays(363),
        transmitted_at: minusDays(1),
        final_outcome: "PENDING",
      },
      {
        id: "app-sarah-1",
        offer_id: "off-1",
        offer_title: "Analyste Data Senior (BI Bancaire)",
        candidate: {
          id: "c-sarah",
          full_name: "Sarah Benmerabet",
          email: "sarah.benmerabet@mail.dz",
          phone: "+213 551 44 55 66",
        },
        status: "INTERVIEW_SCHEDULED",
        preselection_reason: "Excellent parcours analytique et maîtrise SQL/Power BI.",
        manager_opinion: null,
        manager_stance: null,
        created_at: minusDays(14),
        evaluated_at: null,
        retention_expires_at: null,
        transmitted_at: null,
        final_outcome: "PENDING",
        other_offer_count: 1,
      },
      {
        id: "app-sarah-2",
        offer_id: "off-2",
        offer_title: "Chef de Projet Data (Stratégie en attente)",
        candidate: {
          id: "c-sarah",
          full_name: "Sarah Benmerabet",
          email: "sarah.benmerabet@mail.dz",
          phone: "+213 551 44 55 66",
        },
        status: "RECEIVED",
        created_at: minusDays(3),
        evaluated_at: null,
        retention_expires_at: null,
        transmitted_at: null,
        final_outcome: "PENDING",
        other_offer_count: 1,
      },
      {
        id: "app-yacine",
        offer_id: "off-1",
        offer_title: "Analyste Data Senior (BI Bancaire)",
        candidate: {
          id: "c-yacine",
          full_name: "Yacine Medjdoub",
          email: "yacine.m@mail.dz",
          phone: "+213 552 88 99 00",
        },
        status: "RECEIVED",
        created_at: minusDays(10),
        evaluated_at: null,
        retention_expires_at: null,
        transmitted_at: null,
        final_outcome: "PENDING",
      },
      {
        id: "app-lina",
        offer_id: "off-1",
        offer_title: "Analyste Data Senior (BI Bancaire)",
        candidate: {
          id: "c-lina",
          full_name: "Lina Cherif",
          email: "lina.cherif@mail.dz",
          phone: "+213 553 20 30 40",
        },
        status: "PRESELECTED",
        preselection_reason: "Solide expérience ETL & dashboards financiers chez CPA.",
        created_at: minusDays(9),
        evaluated_at: null,
        retention_expires_at: null,
        transmitted_at: null,
        final_outcome: "PENDING",
      },
      {
        id: "app-ryad",
        offer_id: "off-1",
        offer_title: "Analyste Data Senior (BI Bancaire)",
        candidate: {
          id: "c-ryad",
          full_name: "Ryad Saidi",
          email: "ryad.saidi@mail.dz",
          phone: "+213 554 12 34 56",
        },
        status: "COMPLEMENT_REQUESTED",
        preselection_reason: "Bon profil SQL, expérience banque à approfondir.",
        created_at: minusDays(12),
        evaluated_at: minusDays(4),
        retention_expires_at: plusDays(361),
        transmitted_at: minusDays(3),
        final_outcome: "COMPLEMENT",
      },
      {
        id: "app-omar-purged",
        offer_id: "off-closed",
        offer_title: "Architecte Solutions (Clôturée)",
        candidate: {
          id: "c-omar",
          full_name: "Candidat purgé (> 1 an)",
          email: "purged@doxa.local",
        },
        status: "FINAL_NOT_SELECTED",
        created_at: minusDays(405),
        evaluated_at: minusDays(395),
        retention_expires_at: minusDays(30),
        transmitted_at: minusDays(392),
        final_outcome: "NOT_SELECTED",
        is_purged: true,
      },
    ],
    documents: [
      {
        id: "doc-amine-cv",
        application_id: "app-amine",
        doc_type: "CV",
        filename: "CV_Amine_Touati_2026.pdf",
        mime_type: "application/pdf",
        extracted_text:
          "EXPÉRIENCE PROFESSIONNELLE\n2022 – 2026 · Analyste BI Senior — Banque Maghreb Invest (Alger)\nConception et mise en production de 14 tableaux de bord Power BI réglementaires (bâlois, liquidité LCR, encours crédit). Modélisation en étoile sur SQL Server & PostgreSQL.\n\n2019 – 2022 · Data Analyst — Assurance Atlas\nAutomatisation des reportings financiers mensuels sous SQL & Python.\n\nFORMATION\nMaster Data Science — USTHB (2019).",
        uploaded_at: minusDays(15),
      },
      {
        id: "doc-amine-lm",
        application_id: "app-amine",
        doc_type: "COVER_LETTER",
        filename: "Lettre_Motivation_Amine.pdf",
        mime_type: "application/pdf",
        extracted_text:
          "Passionné par la donnée bancaire, je souhaite mettre mes 4 années d'expérience Power BI au service des projets stratégiques de Doxa.",
        uploaded_at: minusDays(15),
      },
      {
        id: "doc-sarah-cv",
        application_id: "app-sarah-1",
        doc_type: "CV",
        filename: "CV_Sarah_Benmerabet.pdf",
        mime_type: "application/pdf",
        extracted_text:
          "EXPÉRIENCE PROFESSIONNELLE\n2023 – 2026 · Chargée BI — FinTech Algérie\nTableaux de bord Power BI de suivi des paiements et risque fraude. Pipelines SQL quotidiens.\n\n2021 – 2023 · Analyste Junior — Banque Nationale\nExtraction SQL et contrôle qualité des données clients.",
        uploaded_at: minusDays(14),
      },
      {
        id: "doc-yacine-cv",
        application_id: "app-yacine",
        doc_type: "CV",
        filename: "CV_Yacine_Medjdoub.pdf",
        mime_type: "application/pdf",
        extracted_text:
          "EXPÉRIENCE PROFESSIONNELLE\n2023 – 2026 · Chargé Marketing Digital — E-com DZ\nSuivi campagnes Google Ads & Excel.\n\nFORMATION COURTE\nBootcamp Découverte Power BI (2 jours) — Avril 2026.\nAucune expérience projet bancaire documentée.",
        uploaded_at: minusDays(10),
      },
      {
        id: "doc-lina-cv",
        application_id: "app-lina",
        doc_type: "CV",
        filename: "CV_Lina_Cherif.pdf",
        mime_type: "application/pdf",
        extracted_text:
          "EXPÉRIENCE PROFESSIONNELLE\n2021 – 2026 · Ingénieure BI / ETL — Crédit Populaire\nRefonte de l'entrepôt décisionnel et déploiement Power BI pour la direction des risques.",
        uploaded_at: minusDays(9),
      },
    ],
    interviews: [
      {
        id: "iv-sarah",
        application_id: "app-sarah-1",
        offer_id: "off-1",
        offer_title: "Analyste Data Senior (BI Bancaire)",
        candidate_name: "Sarah Benmerabet",
        offer_version_id: "v-1-1",
        interview_type: "TECHNICAL",
        status: "PROPOSED",
        start_at: null,
        end_at: null,
        proposed_slots: [
          { slot_id: "slot-1", start_at: plusDays(2, 10, 0), end_at: plusDays(2, 11, 0) },
          { slot_id: "slot-2", start_at: plusDays(2, 14, 30), end_at: plusDays(2, 15, 30) },
          { slot_id: "slot-3", start_at: plusDays(3, 9, 30), end_at: plusDays(3, 10, 30) },
          { slot_id: "slot-4", start_at: plusDays(4, 11, 0), end_at: plusDays(4, 12, 0) },
        ],
        candidate_constraint_text: null,
        location_or_link: "Visioconférence Meet (lien envoyé après confirmation)",
        candidate_instructions: "Préparez un exemple concret de tableau de bord Power BI livré en production.",
        rescheduled_from_id: null,
        evaluators: [
          {
            evaluator_id: "u-mehdi",
            evaluator_name: "Mehdi Rahmani",
            assigned_skills: ["Architecture", "Power BI"],
            status: "ASSIGNED",
          },
        ],
      },
      {
        id: "iv-amine",
        application_id: "app-amine",
        offer_id: "off-1",
        offer_title: "Analyste Data Senior (BI Bancaire)",
        candidate_name: "Amine Touati",
        offer_version_id: "v-1-1",
        interview_type: "TECHNICAL",
        status: "COMPLETED",
        start_at: minusDays(2),
        end_at: minusDays(2),
        proposed_slots: [],
        candidate_constraint_text: null,
        location_or_link: "Salle Atlas — Alger",
        candidate_instructions: "Présentation architecture BI (15 min).",
        rescheduled_from_id: null,
        evaluators: [
          {
            evaluator_id: "u-mehdi",
            evaluator_name: "Mehdi Rahmani",
            assigned_skills: ["Architecture", "Power BI"],
            status: "COMPLETED",
          },
          {
            evaluator_id: "u-samira",
            evaluator_name: "Samira Hadj",
            assigned_skills: ["Bases de données", "SQL"],
            status: "COMPLETED",
          },
        ],
      },
      {
        id: "iv-ryad",
        application_id: "app-ryad",
        offer_id: "off-1",
        offer_title: "Analyste Data Senior (BI Bancaire)",
        candidate_name: "Ryad Saidi",
        offer_version_id: "v-1-1",
        interview_type: "PRACTICAL_TEST",
        status: "CANCELLED_EVALUATOR",
        start_at: plusDays(1, 14, 0),
        end_at: plusDays(1, 15, 0),
        proposed_slots: [],
        candidate_constraint_text: null,
        location_or_link: "Visioconférence Doxa",
        candidate_instructions: "Étude de cas modélisation bancaire.",
        rescheduled_from_id: null,
        evaluators: [
          {
            evaluator_id: "u-mehdi",
            evaluator_name: "Mehdi Rahmani",
            assigned_skills: ["Architecture", "Power BI"],
            status: "DECLINED",
          },
        ],
      },
    ],
    evaluations: [
      {
        id: "ev-sarah-mehdi",
        interview_id: "iv-sarah",
        evaluator_id: "u-mehdi",
        evaluator_name: "Mehdi Rahmani",
        offer_version_id: "v-1-1",
        assigned_skills: ["Architecture", "Power BI"],
        status: "ASSIGNED",
        ai_suggested_questions: [
          {
            skill: "Power BI",
            question: "Comment avez-vous structuré le modèle de données de vos dashboards de risque fraude pour garantir des temps de réponse < 2s ?",
            what_to_look_for: "Modèle en étoile, mesures DAX optimisées, incrémental refresh.",
          },
          {
            skill: "Architecture",
            question: "Quels contrôles qualité mettez-vous entre les extractions SQL quotidiennes et la couche de restitution ?",
            what_to_look_for: "Tests automatisés, journalisation des écarts, alerting.",
          },
          {
            skill: "Secteur bancaire",
            question: "Comment gérez-vous la confidentialité et le RLS (Row-Level Security) pour différents profils bancaires ?",
            what_to_look_for: "Maîtrise RLS Power BI, principe de moindre privilège.",
          },
        ],
        overall_comment: null,
        recommendation: null,
        submitted_at: null,
        scores: [],
      },
      {
        id: "ev-amine-mehdi",
        interview_id: "iv-amine",
        evaluator_id: "u-mehdi",
        evaluator_name: "Mehdi Rahmani",
        offer_version_id: "v-1-1",
        assigned_skills: ["Architecture", "Power BI"],
        status: "SUBMITTED",
        ai_suggested_questions: [],
        overall_comment: "Excellente maîtrise de l'architecture BI bancaire et du raisonnement technique. Très autonome sur Power BI.",
        recommendation: "STRONG_YES",
        submitted_at: minusDays(2),
        scores: [
          { criterion_id: "o1-c1", score: 18, comment: "Architecture en étoile exemplaire." },
          { criterion_id: "o1-c2", score: 19, comment: "4 ans de reporting bâlois concret." },
          { criterion_id: "o1-c3", score: 17, comment: "Raisonnement rigoureux." },
          { criterion_id: "o1-c4", score: 16, comment: "Clair et structuré." },
        ],
      },
      {
        id: "ev-amine-samira",
        interview_id: "iv-amine",
        evaluator_id: "u-samira",
        evaluator_name: "Samira Hadj",
        offer_version_id: "v-1-1",
        assigned_skills: ["Bases de données", "SQL"],
        status: "SUBMITTED",
        ai_suggested_questions: [],
        overall_comment: "Bon niveau SQL mais réponses hésitantes sur l'optimisation des requêtes complexes et le travail en transverse.",
        recommendation: "MAYBE",
        submitted_at: minusDays(2),
        scores: [
          { criterion_id: "o1-c1", score: 13, comment: "Correct sans plus sur la partie ETL." },
          { criterion_id: "o1-c2", score: 14, comment: "Bien sur le métier." },
          { criterion_id: "o1-c3", score: 12, comment: "Hésitant sur les index." },
          { criterion_id: "o1-c4", score: 13, comment: "Réservé." },
        ],
      },
    ],
    decisions: {
      "app-amine": {
        application_id: "app-amine",
        drh_vote: "PENDING",
        drh_comment: null,
        drh_voted_at: null,
        manager_vote: "REJECT",
        manager_comment: "Réserve sur l'aisance en comité métier ; je recommande de vérifier avec un complément.",
        manager_voted_at: minusDays(1),
        final_outcome: "PENDING",
        decision_recorded_by: null,
        decision_recorded_at: null,
      },
    },
    auditLogs: [
      {
        id: "log-1",
        actor_id: "u-manager",
        actor_name: "Karim Boudiaf",
        actor_role: "MANAGER",
        action: "REQUEST_SUBMITTED",
        entity_type: "recruitment_request",
        entity_id: "req-1",
        offer_id: "off-1",
        application_id: null,
        offer_version: null,
        reason: null,
        created_at: minusDays(24),
      },
      {
        id: "log-2",
        actor_id: "u-drh",
        actor_name: "Nadia Benali",
        actor_role: "DRH",
        action: "REQUEST_APPROVED_GRID_FROZEN",
        entity_type: "job_offer",
        entity_id: "off-1",
        offer_id: "off-1",
        application_id: null,
        offer_version: "v1.0",
        reason: "Critères figés automatiquement à l'approbation.",
        created_at: minusDays(21),
      },
      {
        id: "log-3",
        actor_id: "u-recruiter",
        actor_name: "Inès Mansouri",
        actor_role: "RECRUITER",
        action: "OFFER_VERSION_CREATED",
        entity_type: "job_offer_version",
        entity_id: "v-1-1",
        offer_id: "off-1",
        application_id: null,
        offer_version: "v1.1",
        reason: "Précision des conditions hybrides.",
        created_at: minusDays(18),
      },
      {
        id: "log-4",
        actor_id: "u-mehdi",
        actor_name: "Mehdi Rahmani",
        actor_role: "OPERATIONAL_EVALUATOR",
        action: "EVALUATOR_UNAVAILABILITY",
        entity_type: "availability_slot",
        entity_id: "av-1",
        offer_id: "off-1",
        application_id: "app-ryad",
        offer_version: "v1.1",
        reason: "Incident production client prioritaire.",
        created_at: minusDays(1),
      },
      {
        id: "log-5",
        actor_id: "u-recruiter",
        actor_name: "Inès Mansouri",
        actor_role: "RECRUITER",
        action: "OFFER_CLOSED",
        entity_type: "job_offer",
        entity_id: "off-closed",
        offer_id: "off-closed",
        application_id: null,
        offer_version: "v1.0",
        reason: "Campagne 2025 clôturée — accès évaluateurs révoqué.",
        created_at: minusDays(385),
      },
      {
        id: "log-6",
        actor_id: "u-drh",
        actor_name: "Nadia Benali",
        actor_role: "DRH",
        action: "RETENTION_PURGE",
        entity_type: "application",
        entity_id: "app-omar-purged",
        offer_id: "off-closed",
        application_id: "app-omar-purged",
        offer_version: "v1.0",
        reason: "Expiration de la rétention légale (1 an).",
        created_at: minusDays(29),
      },
    ],
    notifications: [
      {
        id: "notif-1",
        type: "REQUEST_CLARIFICATION",
        title: "Précisions demandées (≠ refusée)",
        body: "DRH attend le niveau de séniorité pour « Ingénieur Cloud & Sécurité ».",
        entity_type: "request",
        entity_id: "req-2",
        is_read: false,
        created_at: minusDays(2),
      },
      {
        id: "notif-2",
        type: "INTERVIEW_CANCELLED_EVALUATOR",
        title: "Désistement évaluateur signalé",
        body: "Mehdi Rahmani a signalé son indisponibilité pour l'entretien de Ryad Saidi.",
        entity_type: "interview",
        entity_id: "iv-ryad",
        is_read: false,
        created_at: minusDays(1),
      },
      {
        id: "notif-3",
        type: "DIVERGENCE_DETECTED",
        title: "Divergence détectée — Amine Touati",
        body: "Score officiel 15.6/20 mais avis Manager défavorable.",
        entity_type: "application",
        entity_id: "app-amine",
        is_read: false,
        created_at: minusDays(1),
      },
    ],
    candidateMagicMap: {
      "demo-sarah": "app-sarah-1",
      "demo-purged": "app-omar-purged",
    },
    takenSlots: ["slot-4"], // Allows testing 409 Conflict live on the 4th slot!
    pendingActions: {},
  };
}

export const mockDb: MockState = createInitialState();

export function nextId(prefix: string) {
  mockDb.seq += 1;
  return `${prefix}-${mockDb.seq}`;
}

export function pushAudit(
  actor: Pick<User, "id" | "full_name" | "role">,
  action: string,
  entity_type: string,
  entity_id: string,
  extra?: Partial<AuditLog>
) {
  mockDb.auditLogs.unshift({
    id: nextId("log"),
    actor_id: actor.id,
    actor_name: actor.full_name,
    actor_role: actor.role,
    action,
    entity_type,
    entity_id,
    offer_id: extra?.offer_id ?? null,
    application_id: extra?.application_id ?? null,
    offer_version: extra?.offer_version ?? null,
    reason: extra?.reason ?? null,
    meta: extra?.meta,
    created_at: now(),
  });
}

export function pushNotif(type: string, title: string, body: string, entity_type: string, entity_id: string) {
  mockDb.notifications.unshift({
    id: nextId("notif"),
    type,
    title,
    body,
    entity_type,
    entity_id,
    is_read: false,
    created_at: now(),
  });
}

export function enrichOffer(offer: JobOfferDetail): JobOffer {
  const apps = mockDb.applications.filter((a) => a.offer_id === offer.id && !a.is_purged);
  const hasCancel = mockDb.interviews.some(
    (iv) => iv.offer_id === offer.id && (iv.status === "CANCELLED_EVALUATOR" || iv.status === "RESCHEDULE_REQUESTED")
  );
  return {
    id: offer.id,
    request_id: offer.request_id,
    recruiter_id: offer.recruiter_id,
    department: offer.department,
    status: offer.status,
    current_version: offer.current_version,
    strategy_channels: offer.strategy_channels,
    strategy_status: offer.strategy_status,
    grid_validated_by: offer.grid_validated_by,
    grid_frozen_at: offer.grid_frozen_at,
    closed_by: offer.closed_by,
    closed_at: offer.closed_at,
    created_at: offer.created_at,
    counts: {
      received: apps.filter((a) => a.status === "RECEIVED").length,
      preselected: apps.filter((a) => a.status === "PRESELECTED").length,
      interview_scheduled: apps.filter((a) => a.status === "INTERVIEW_SCHEDULED").length,
      evaluated: apps.filter((a) => a.status === "EVALUATED" || a.status === "COMPLEMENT_REQUESTED").length,
      rejected: apps.filter((a) => a.status === "REJECTED").length,
    },
    has_alert: hasCancel,
  };
}

export function computeMockRanking(offerId: string): RankedCandidate[] {
  const offer = mockDb.offers.find((o) => o.id === offerId);
  if (!offer) return [];
  const apps = mockDb.applications.filter(
    (a) =>
      a.offer_id === offerId &&
      !a.is_purged &&
      ["EVALUATED", "COMPLEMENT_REQUESTED", "FINAL_SELECTED", "FINAL_NOT_SELECTED"].includes(a.status)
  );
  return apps
    .map((app): RankedCandidate => {
      const appIvs = mockDb.interviews.filter((iv) => iv.application_id === app.id);
      const evals = mockDb.evaluations.filter(
        (ev) => appIvs.some((iv) => iv.id === ev.interview_id) && ev.status === "SUBMITTED"
      );
      const rankedEvals = evals.map((ev) => {
        const total = ev.scores.reduce((acc, s) => {
          const crit = offer.criteria.find((c) => c.id === s.criterion_id);
          if (!crit) return acc;
          return acc + (s.score / crit.max_score) * crit.weight;
        }, 0);
        return {
          evaluator_name: ev.evaluator_name ?? "Évaluateur",
          score: Math.round((total / 5) * 10) / 10, // normalized /20
          recommendation: ev.recommendation ?? "MAYBE",
          overall_comment: ev.overall_comment ?? "",
        };
      });
      const scores = rankedEvals.map((e) => e.score);
      const official = scores.length
        ? Math.round((scores.reduce((a, b) => a + b, 0) / scores.length) * 10) / 10
        : 0;
      const spread = scores.length >= 2 ? Math.round((Math.max(...scores) - Math.min(...scores)) * 10) / 10 : 0;
      const decision = mockDb.decisions[app.id];
      const reasons: string[] = [];
      if (spread >= 4) reasons.push(`Écart de ${spread} pts entre évaluateurs`);
      if (
        (decision?.manager_vote === "REJECT" || app.manager_stance === "UNFAVORABLE") &&
        rankedEvals.some((e) => e.recommendation === "STRONG_YES" || e.recommendation === "YES")
      ) {
        reasons.push("Évaluation technique favorable vs avis Manager réservé/défavorable");
      }
      return {
        application_id: app.id,
        candidate_name: app.candidate.full_name,
        status: app.status,
        official_score: official,
        score_spread: spread,
        has_divergence: reasons.length > 0,
        divergence_reasons: reasons,
        evaluations: rankedEvals,
        manager_vote: decision?.manager_vote ?? "PENDING",
        drh_vote: decision?.drh_vote ?? "PENDING",
        manager_comment: decision?.manager_comment ?? app.manager_opinion,
        drh_comment: decision?.drh_comment ?? null,
        final_outcome: decision?.final_outcome ?? app.final_outcome ?? "PENDING",
      };
    })
    .sort((a, b) => b.official_score - a.official_score);
}

export function getActiveMockUser(): User {
  const raw = sessionStorage.getItem("doxa_token") ?? "";
  const role = raw.replace("mock:", "") as Exclude<Role, "CANDIDATE">;
  return DEMO_USERS[role] ?? DEMO_USERS.MANAGER;
}

export function delay(ms = 180) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}
