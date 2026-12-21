import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { listNotifications, markNotificationRead } from "@/api/notifications";

export function useNotifications(enabled = true) {
  const queryClient = useQueryClient();

  const query = useQuery({
    queryKey: ["notifications"],
    queryFn: () => listNotifications(false),
    enabled,
    refetchInterval: 15_000,
    staleTime: 10_000,
  });

  const markRead = useMutation({
    mutationFn: markNotificationRead,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["notifications"] });
    },
  });

  const items = query.data ?? [];
  const unreadCount = items.filter((n) => !n.is_read).length;

  return { ...query, items, unreadCount, markRead: markRead.mutate };
}
