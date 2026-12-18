import { useQuery } from "@tanstack/react-query";
import { ArrowUpRight, CheckCircle2, Clock3, Database, Layers3, ShieldCheck } from "lucide-react";
import { Area, AreaChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Link } from "react-router";

import { ErrorPanel, LoadingPanel, SectionHeading } from "~/components/ui";
import { api, formatNumber } from "~/lib/api";
import { useConsole } from "./shell";

export function meta() {
  return [{ title: "Operations Overview · TicketPilot" }];
}

export default function Overview() {
  const { mode } = useConsole();
  const dashboard = useQuery({
    queryKey: ["dashboard", mode],
    queryFn: () => api.dashboard(mode),
  });

  if (dashboard.isLoading) return <LoadingPanel label="Summarizing the business dashboard" />;
  if (dashboard.error) return <ErrorPanel error={dashboard.error} onRetry={() => dashboard.refetch()} />;

  const data = dashboard.data!;
  const dataset = data.datasets[0];
  const totalRows = dataset?.total_rows ?? 0;
  const resolved = data.refund_funnel.find((item) => item.status === "EXECUTED")?.approval_count ?? 0;
  const pending = data.refund_funnel.find((item) => item.status === "PENDING")?.approval_count ?? 0;

  return (
    <div className="page-stack">
      <section className="hero-grid">
        <div className="hero-copy">
          <span className="eyebrow">AI AFTER-SALES OPERATIONS / STATUS</span>
          <h1>See how the Agent decides,<br /><em>and where its boundaries begin.</em></h1>
          <p>Ticket facts come from PostgreSQL; the model interprets requests, while deterministic code enforces permissions, amounts, approvals, and idempotency.</p>
          <div className="hero-actions">
            <Link className="button button-primary" to="/demo">Start demo <ArrowUpRight size={17} /></Link>
            <Link className="button button-quiet" to="/tickets">Open ticket queue</Link>
          </div>
        </div>
        <div className="dataset-radar">
          <div className="radar-orbit orbit-one" />
          <div className="radar-orbit orbit-two" />
          <div className="radar-sweep" />
          <div className="radar-core">
            <span>VERIFIED ROWS</span>
            <strong>{totalRows ? `${(totalRows / 1_000_000).toFixed(2)}M` : "—"}</strong>
            <small>{dataset?.dataset_id ?? "Waiting for dataset evidence"}</small>
          </div>
          <span className="radar-blip blip-one" />
          <span className="radar-blip blip-two" />
        </div>
      </section>

      <section className="metric-row" aria-label="Key metrics">
        <Metric label="Verified related rows" value={formatNumber(totalRows)} note="Stored in PostgreSQL 16" icon={<Database />} />
        <Metric label="Historical tickets" value={formatNumber(dataset?.row_counts.tickets ?? 0)} note="12 tenants · 730 days" icon={<Layers3 />} />
        <Metric label="Refunds executed" value={formatNumber(resolved)} note="SYNTHETIC_HISTORY" icon={<CheckCircle2 />} />
        <Metric label="Awaiting approval" value={formatNumber(pending)} note="Current funnel state" icon={<Clock3 />} warn />
      </section>

      <div className="content-grid content-grid-wide">
        <section className="panel chart-panel">
          <SectionHeading eyebrow="VOLUME RADAR · LAST 30 DAYS" title="Historical Ticket Volume" aside={<span className="source-chip">SYNTHETIC_HISTORY</span>} />
          <div className="chart-wrap">
            {data.daily_volume.length ? (
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={data.daily_volume} margin={{ top: 12, right: 8, left: -18, bottom: 0 }}>
                  <defs>
                    <linearGradient id="ticketArea" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="0%" stopColor="#0f8b8d" stopOpacity={0.3} />
                      <stop offset="100%" stopColor="#0f8b8d" stopOpacity={0} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid stroke="#dce5e7" strokeDasharray="3 6" vertical={false} />
                  <XAxis dataKey="day" tickFormatter={(value) => value.slice(5)} tick={{ fill: "#6b778c", fontSize: 11 }} axisLine={false} tickLine={false} />
                  <YAxis tick={{ fill: "#6b778c", fontSize: 11 }} axisLine={false} tickLine={false} />
                  <Tooltip contentStyle={{ border: "1px solid #cbd8da", borderRadius: 4, fontFamily: "IBM Plex Mono", fontSize: 12 }} />
                  <Area type="monotone" dataKey="created_count" stroke="#0f8b8d" strokeWidth={2.5} fill="url(#ticketArea)" name="Tickets created" />
                  <Area type="monotone" dataKey="refund_count" stroke="#f2a900" strokeWidth={1.5} fill="transparent" name="Refund requests" />
                </AreaChart>
              </ResponsiveContainer>
            ) : <div className="chart-empty"><div><strong>History and demo databases are kept separate</strong><span>The figures above come from {dataset?.evidence_source ?? "versioned evidence"}; once the history database is mounted, this chart will read 30-day aggregates.</span></div></div>}
          </div>
          <div className="chart-legend"><span><i className="legend-created" />Tickets created</span><span><i className="legend-refund" />Refund requests</span></div>
        </section>

        <section className="panel posture-panel">
          <SectionHeading eyebrow="GUARDRAIL POSTURE" title="Safety Boundaries" />
          <ul className="posture-list">
            <li><ShieldCheck /><div><strong>Tenant boundaries enforced in SQL</strong><span>Missing and unauthorized resources both return 404 without revealing object existence.</span></div></li>
            <li><ShieldCheck /><div><strong>High-risk actions require approval</strong><span>LangGraph interrupts persist while the workflow waits for an approval decision.</span></div></li>
            <li><ShieldCheck /><div><strong>Retries never repeat refunds</strong><span>Request keys, action keys, and database state protect business side effects.</span></div></li>
          </ul>
          <div className="posture-score">
            <span>DEMO READINESS</span><strong>04/04</strong><small>isolation · evidence · approval · idempotency</small>
          </div>
        </section>
      </div>

      <section className="panel dataset-ledger">
        <SectionHeading eyebrow="DATASET LEDGER" title="Data Evidence Ledger" aside={<span className="mono-note">{dataset?.evidence_source ?? "NO EVIDENCE"} · {dataset?.loaded_at?.slice(0, 10) ?? "—"}</span>} />
        <div className="ledger-grid">
          {Object.entries(dataset?.row_counts ?? {}).map(([label, value]) => (
            <div key={label}><span>{label.replaceAll("_", " ")}</span><strong>{formatNumber(value)}</strong></div>
          ))}
        </div>
      </section>
    </div>
  );
}

function Metric({ label, value, note, icon, warn = false }: { label: string; value: string; note: string; icon: React.ReactNode; warn?: boolean }) {
  return (
    <article className={warn ? "metric-card metric-warn" : "metric-card"}>
      <div className="metric-icon">{icon}</div><span>{label}</span><strong>{value}</strong><small>{note}</small>
    </article>
  );
}
