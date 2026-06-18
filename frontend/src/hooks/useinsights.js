import { useState, useEffect, useCallback } from "react";
import { fetchInsights, fetchStats, openStream } from "../lib/api";

export function useInsights() {
  const [insights, setInsights]   = useState([]);
  const [stats, setStats]         = useState(null);
  const [loading, setLoading]     = useState(true);
  const [newIds, setNewIds]        = useState(new Set());

  const load = useCallback(async () => {
    try {
      const [data, s] = await Promise.all([fetchInsights({ limit: 100 }), fetchStats()]);
      setInsights(data);
      setStats(s);
    } catch (e) {
      console.error("useInsights load error:", e);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
    const es = openStream((incoming) => {
      setInsights((prev) => {
        if (prev.some((x) => x.id === incoming.id)) return prev;
        setNewIds((ids) => new Set([...ids, incoming.id]));
        setTimeout(() => {
          setNewIds((ids) => {
            const next = new Set(ids);
            next.delete(incoming.id);
            return next;
          });
        }, 3000);
        return [incoming, ...prev];
      });
      // refresh stats when new signal arrives
      fetchStats().then(setStats).catch(() => {});
    });
    return () => es.close();
  }, [load]);

  return { insights, stats, loading, newIds, reload: load };
}