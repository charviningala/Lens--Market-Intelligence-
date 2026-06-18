import { useEffect, useState } from "react";
import { PieChart, Pie, Cell, Tooltip, ResponsiveContainer } from "recharts";
import { api } from "../lib/api";
import { SOURCE_LABELS } from "../lib/utils";

const COLORS = ["#00D4FF", "#FFB000", "#7C5CFC", "#34D399", "#F472B6"];

// Small donut chart showing how today's signals are distributed across
// sources — lets you eyeball balance without reading scraper logs.
export default function SourceBalance() {
  const [data, setData] = useState(null);

  useEffect(() => {
    api.getStats().then(stats => {
      const bySource = stats.by_source || {};
      const rows = Object.entries(bySource)
        .filter(([, count]) => count > 0)
        .map(([source, count]) => ({
          name: SOURCE_LABELS[source] || source,
          value: count,
        }));
      setData(rows);
    });
  }, []);

  if (data === null) {
    return null;
  }

  if (data.length === 0) {
    return (
      <div className="card" style={{ padding: 16 }}>
        <h3 style={{ marginBottom: 8, fontSize: 14, fontWeight: 600 }}>Today's Source Balance</h3>
        <p className="page-subtitle" style={{ margin: 0 }}>No signals collected yet today.</p>
      </div>
    );
  }

  return (
    <div className="card" style={{ padding: 16 }}>
      <h3 style={{ marginBottom: 12, fontSize: 14, fontWeight: 600 }}>Today's Source Balance</h3>
      <ResponsiveContainer width="100%" height={220}>
        <PieChart>
          <Pie data={data} dataKey="value" nameKey="name" cx="50%" cy="50%" outerRadius={80} label>
            {data.map((_, i) => (
              <Cell key={i} fill={COLORS[i % COLORS.length]} />
            ))}
          </Pie>
          <Tooltip />
        </PieChart>
      </ResponsiveContainer>
    </div>
  );
}