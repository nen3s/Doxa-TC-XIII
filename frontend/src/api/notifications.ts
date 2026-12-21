import { api, USE_MOCKS, withQuery } from "./client";
import { delay, mockDb } from "./mockStore";
import type { Id, Notification } from "./types";

export async function listNotifications(unreadOnly = false): Promise<Notification[]> {
  if (USE_MOCKS) {
    await delay(80);
    return mockDb.notifications
      .filter((n) => (unreadOnly ? !n.is_read : true))
      .map((n) => ({ ...n }));
  }
  return api.get(withQuery("/notifications", { unread_only: unreadOnly ? "true" : undefined }));
}

export async function markNotificationRead(id: Id): Promise<void> {
  if (USE_MOCKS) {
    const n = mockDb.notifications.find((item) => item.id === id);
    if (n) n.is_read = true;
    return;
  }
  await api.patch(`/notifications/${id}/read`);
}
