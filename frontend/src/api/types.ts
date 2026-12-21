// Friendly names for the backend contract. schema.d.ts is generated: do not edit it.
import type { components } from "./schema";

type S = components["schemas"];

export type User = S["UserOut"];
export type Token = S["TokenOut"];
export type RecruitmentRequest = S["RequestOut"];
export type NewRequest = S["RequestIn"];
export type RequestPatch = S["RequestPatch"];
export type Criterion = S["CriterionIn"];
export type Grid = S["GridOut"];
export type Strategy = S["StrategyOut"];
export type Ranking = S["RankingOut"];
export type ManagerStance = S["ManagerStance"];
export type FinalDecision = S["FinalDecisionOut"];
export type Application = S["ApplicationOut"];
export type AuditLog = S["AuditLogOut"];
export type Notification = S["NotificationOut"];

export type Id = string;

export interface Page<T> {
  items: T[];
  total: number;
  page: number;
  size: number;
}
