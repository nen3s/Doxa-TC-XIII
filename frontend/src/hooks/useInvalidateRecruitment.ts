import { useCallback } from "react";
import { useQueryClient } from "@tanstack/react-query";

export function useInvalidateRecruitment() {
  const queryClient = useQueryClient();

  return useCallback(() => {
    const keys = [
      ["requests"],
      ["offers"],
      ["offer"],
      ["applications"],
      ["application"],
      ["interviews"],
      ["evaluations"],
      ["ranking"],
      ["audit"],
      ["notifications"],
      ["candidate"],
    ];
    for (const queryKey of keys) {
      queryClient.invalidateQueries({ queryKey });
    }
  }, [queryClient]);
}
