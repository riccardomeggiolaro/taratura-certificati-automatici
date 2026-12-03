import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "./client";
import type { Page } from "./types";

export interface ListParams {
  offset?: number;
  limit?: number;
  q?: string;
  order_by?: string;
  [filter: string]: string | number | undefined;
}

export function useList<T>(resource: string, params: ListParams = {}, enabled = true) {
  return useQuery({
    queryKey: [resource, "list", params],
    queryFn: async () => (await api.get<Page<T>>(`/${resource}`, { params })).data,
    placeholderData: keepPreviousData,
    enabled,
  });
}

export function useEntity<T>(resource: string, id: string | undefined) {
  return useQuery({
    queryKey: [resource, "detail", id],
    queryFn: async () => (await api.get<T>(`/${resource}/${id}`)).data,
    enabled: !!id,
  });
}

/** Mutazione generica: invalida la cache della risorsa al termine. */
export function useApiMutation<TBody, TResult = unknown>(
  resource: string,
  fn: (body: TBody) => Promise<TResult>,
) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: fn,
    onSuccess: () => qc.invalidateQueries({ queryKey: [resource] }),
  });
}
