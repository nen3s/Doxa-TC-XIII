import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { listNotifications, markNotificationRead } from "@/api/notifications";
import { tokenStore } from "@/api/client";
import { mockNotifications } from "@/api/mocks";
import type { Id } from "@/api/types";

export function useNotifications(enabled = true) {
  const queryClient = useQueryClient();
  const isMockSession = (tokenStore.get() ?? "").startsWith("mock:");

  const query = useQuery({
    queryKey: ["notifications"],
    queryFn: () => (isMockSession ? Promise.resolve(mockNotifications) : listNotifications()),
    enabled,
    refetchInterval: isMockSession ? false : 15_000,
  });

  const markRead = useMutation({
    mutationFn: (id: Id) => (isMockSession ? Promise.resolve() : markNotificationRead(id)),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["notifications"] });
    },
  });

  const unreadCount = (query.data ?? []).filter((n) => !n.is_read).length;

  return {
    notifications: query.data ?? [],
    unreadCount,
    isLoading: query.isLoading,
    markRead: markRead.mutate,
  };
}
