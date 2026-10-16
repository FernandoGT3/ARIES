import {
  createContext,
  useContext,
  useEffect,
  useState,
  type ReactNode,
} from "react";
import {
  QueryClient,
  QueryCache,
  QueryClientProvider,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";
import { useLocation, useNavigate } from "react-router-dom";
import type { Kind } from "../services/contracts";
import { api } from "../services/api";

export const kindNames: Record<Kind, string> = {
  HISTORICAL_S35: "Histórico · S35",
  PROSPECTIVE_S37: "Prospectivo · S37-P",
};
const SourceContext = createContext<{
  kind: Kind;
  change: (kind: Kind) => void;
  changing: boolean;
} | null>(null);
export function createQueryClient() {
  const cache: QueryCache = new QueryCache({
    onError(error, failed) {
      // Uma falha de revalidação invalida conteúdo em memória da mesma origem,
      // inclusive o detalhe que forneceu a referência de uma evidência bloqueada.
      for (const query of cache.findAll({ queryKey: [failed.queryKey[0]] })) {
        if (query !== failed)
          void query.cancel({ silent: true, revert: false });
        query.setState({
          data: undefined,
          dataUpdatedAt: 0,
          error,
          status: "error",
        });
      }
    },
  });
  return new QueryClient({
    queryCache: cache,
    defaultOptions: {
      queries: {
        retry: false,
        gcTime: 0,
        staleTime: 0,
        refetchOnWindowFocus: "always",
        refetchOnReconnect: false,
      },
    },
  });
}
export function DataProvider({ children }: { children: ReactNode }) {
  const [client] = useState(createQueryClient);
  return <QueryClientProvider client={client}>{children}</QueryClientProvider>;
}
export function SourceProvider({ children }: { children: ReactNode }) {
  const [kind, setKind] = useState<Kind>("PROSPECTIVE_S37");
  const [changing, setChanging] = useState(false);
  const location = useLocation();
  const client = useQueryClient();
  const navigate = useNavigate();
  useEffect(() => {
    if (changing && location.pathname === "/") setChanging(false);
  }, [changing, location.pathname]);
  function change(next: Kind) {
    if (next === kind) return;
    setChanging(true);
    void client.cancelQueries();
    client.clear();
    setKind(next);
    navigate("/");
  }
  return (
    <SourceContext.Provider value={{ kind, change, changing }}>
      {children}
    </SourceContext.Provider>
  );
}
export function useSource() {
  const value = useContext(SourceContext);
  if (!value) throw new Error("SourceProvider ausente");
  return value;
}
export function useOverview() {
  const { kind } = useSource();
  return useQuery({
    queryKey: [kind, "overview"],
    queryFn: ({ signal }) => api.overview(kind, signal),
  });
}
