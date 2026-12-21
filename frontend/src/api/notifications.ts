import { api, USE_MOCKS, withQuery } from "./client";
import { mockNotifications } from "./mocks";
import type { Id, Notification } from "./types";

export async function listNotifications(unreadOnly = false): Promise<Notification[]> {
  if (USE_MOCKS) return mockNotifications;
  return api.get(withQuery("/notifications", { unread_only: unreadOnly ? "true" : undefined }));
}

export async function markNotificationRead(id: Id): Promise<void> {
  if (USE_MOCKS) return;
  await api.patch(`/notifications/${id}/read`);
}
