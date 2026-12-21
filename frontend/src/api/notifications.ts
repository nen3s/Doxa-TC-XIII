import { api, USE_MOCKS, withQuery } from "./client";
import { mockNotifications } from "./mocks";
import type { Id, Notification } from "./types";

export async function listNotifications(unreadOnly = false): Promise<Notification[]> {
  if (USE_MOCKS) return mockNotifications;
  return api.get<Notification[]>(withQuery("/notifications", { unread_only: unreadOnly }));
}

export async function markNotificationRead(id: Id): Promise<void> {
  if (USE_MOCKS) return;
  await api.patch(`/notifications/${id}/read`);
}
