import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, Bot, Box, CheckCircle2, Clock3, Database, Send, ShieldCheck, UserRound } from "lucide-react";
import { type FormEvent, useMemo, useState } from "react";
import { Link, useParams } from "react-router";

import { ErrorPanel, LoadingPanel, StatusPill } from "~/components/ui";
import { PolicyRag } from "~/components/policy-rag";
import { api, compactId, formatTime, type RunEvent } from "~/lib/api";
import { useConsole } from "./shell";

export function meta() { return [{ title: "Ticket Details · Support360 AI" }]; }

const runwayStages = [
  { key: "request", label: "Request", match: (event: RunEvent) => event.event_type.includes("TICKET") || event.event_type.includes("MESSAGE") },
  { key: "reason", label: "Reason", match: (event: RunEvent) => event.node_name?.includes("classif") || event.event_type.includes("CLASSIF") },
  { key: "tool", label: "Tool", match: (event: RunEvent) => Boolean(event.tool_name) },
  { key: "action", label: "Action", match: (event: RunEvent) => event.event_type.includes("REFUND_REQUEST") },
  { key: "approval", label: "Approval", match: (event: RunEvent) => event.event_type.includes("APPROV") },
  { key: "effect", label: "Effect", match: (event: RunEvent) => event.event_type.includes("EXECUTED") || event.event_type.includes("RESOLVED") },
];

export default function TicketDetailPage() {
  const { ticketId = "" } = useParams();
  const { mode } = useConsole();
  const detail = useQuery({ queryKey: ["ticket", mode, ticketId], queryFn: () => api.ticket(mode, ticketId), enabled: Boolean(ticketId) });
  const runId = useMemo(() => [...(detail.data?.messages ?? [])].reverse().find((item) => item.run_id)?.run_id, [detail.data]);
  const events = useQuery({ queryKey: ["events", mode, runId], queryFn: () => api.runEvents(mode, runId!), enabled: Boolean(runId) });

  if (detail.isLoading) return <LoadingPanel label="Loading ticket, order, and approval facts" />;
  if (detail.error) return <ErrorPanel error={detail.error} onRetry={() => detail.refetch()} />;
  const ticket = detail.data!;

  return (
    <div className="page-stack">
      <Link className="back-link" to="/tickets"><ArrowLeft size={16} />Back to ticket queue</Link>
      <section className="ticket-hero">
        <div><span className="eyebrow">TICKET {compactId(ticket.id)}</span><h1>{ticket.subject}</h1><div className="ticket-meta"><StatusPill value={ticket.processing_result ?? ticket.status} /><span>{ticket.order_reference ?? "No linked order"}</span><span>Updated {formatTime(ticket.updated_at)}</span></div></div>
        <div className="risk-stamp"><ShieldCheck /><span>RISK POSTURE</span><strong>{ticket.risk_level?.replaceAll("_", " ") ?? "PENDING"}</strong></div>
      </section>

      <section className="runway panel">
        <div className="runway-head"><div><span className="eyebrow">EXECUTION RUNWAY</span><h2>Execution Runway</h2></div><span className="mono-note">RUN {runId ? compactId(runId) : "not assigned"}</span></div>
        <div className="runway-track">
          {runwayStages.map((stage, index) => {
            const event = events.data?.events.find(stage.match);
            const current = !event && runwayStages.slice(0, index).every((item) => events.data?.events.some(item.match));
            return <div className={event ? "runway-stage stage-done" : current ? "runway-stage stage-current" : "runway-stage"} key={stage.key}><span>{event ? <CheckCircle2 /> : index + 1}</span><strong>{stage.label}</strong><small>{event?.event_type.replaceAll("_", " ") ?? (current ? "awaiting signal" : "not reached")}</small></div>;
          })}
        </div>
      </section>

      <RuntimeDetails events={events.data?.events ?? []} />
      <PolicyRag events={events.data?.events ?? []} messages={ticket.messages} runId={runId} loading={events.isLoading} failed={events.isError} />

      <div className="workspace-grid">
        <section className="panel conversation-panel">
          <div className="panel-title"><div><span className="eyebrow">CONVERSATION</span><h2>Customer and Agent</h2></div><span>{ticket.messages.length} messages</span></div>
          <div className="messages">
            {ticket.messages.map((message) => <article className={`message message-${message.role.toLowerCase()}`} key={message.id}><div className="message-avatar">{message.role === "AGENT" ? <Bot /> : <UserRound />}</div><div><header><strong>{message.role === "AGENT" ? "Support360 AI Agent" : "Customer"}</strong><time>{formatTime(message.created_at)}</time></header><p>{message.content}</p>{message.citations.length ? <div className="citations">{message.citations.map((citation) => <details key={citation.chunk_id ?? citation.source_id}><summary><Database size={13} />{citation.title} · {citation.policy_version ?? "v1"}</summary><p>{citation.excerpt}</p><small>{citation.chunk_id ?? citation.source_id}{citation.effective_at ? ` · Effective ${formatTime(citation.effective_at)}` : ""}</small></details>)}</div> : null}</div></article>)}
          </div>
          {mode === "customer" ? <MessageComposer ticketId={ticket.id} /> : null}
        </section>

        <aside className="context-stack">
          <section className="panel context-card"><span className="eyebrow">ORDER CONTEXT</span><h3><Box size={18} />{ticket.order?.order_reference ?? "No linked order"}</h3>{ticket.order ? <dl><div><dt>Fulfillment</dt><dd>{ticket.order.fulfillment_status}</dd></div><div><dt>Payment</dt><dd>{ticket.order.payment_status}</dd></div><div><dt>Paid</dt><dd>¥{ticket.order.paid_amount}</dd></div><div><dt>Refundable</dt><dd>¥{ticket.order.refundable_amount}</dd></div><div><dt>Carrier</dt><dd>{ticket.order.carrier ?? "—"}</dd></div><div><dt>Tracking</dt><dd>{ticket.order.tracking_number_masked ?? "—"}</dd></div></dl> : <p className="muted-copy">The Agent will read order facts after an order reference is provided.</p>}</section>
          <section className={ticket.pending_approval ? "panel approval-signal" : "panel quiet-signal"}><span className="eyebrow">HUMAN GATE</span>{ticket.pending_approval ? <><Clock3 /><h3>Awaiting human approval</h3><strong>¥{String(ticket.pending_approval.action_payload.amount ?? "—")}</strong><Link className="button button-warning" to="/approvals">Go to approval center</Link></> : <><CheckCircle2 /><h3>No human intervention needed</h3><p>Read-only queries and low-risk answers can be completed by the Agent.</p></>}</section>
        </aside>
      </div>
    </div>
  );
}

function RuntimeDetails({ events }: { events: RunEvent[] }) {
  const summary = events.find((event) => event.event_type === "RUN_TELEMETRY")?.details;
  const retrieval = events.find((event) => event.tool_name === "search_policy")?.details;
  if (!summary) return null;
  return <section className="panel context-card runtime-card">
    <span className="eyebrow">RUN METRICS</span><h3>Execution Details</h3>
    <dl><div><dt>Run duration</dt><dd>{Number(summary.duration_ms) / 1000} s</dd></div>
      <div><dt>Model calls (including retries)</dt><dd>{String(summary.model_calls)}</dd></div>
      <div><dt>Input / output tokens</dt><dd>{summary.usage_complete ? `${summary.input_tokens} / ${summary.output_tokens}` : "Provider did not return complete usage"}</dd></div>
      <div><dt>Estimated cost</dt><dd>Pricing not configured</dd></div>
      <div><dt>Policy retrieval</dt><dd>{String(retrieval?.retrieval_strategy ?? "legacy")}</dd></div>
      {Number(summary.policy_cache_requests) > 0 && <div><dt>Redis cache hits</dt><dd>{String(summary.policy_cache_hits)} / {String(summary.policy_cache_requests)}</dd></div>}
    </dl>
    <details><summary>View step durations and outcomes</summary><dl>{events.filter((event) => event.event_type === "MODEL_CALL" || event.event_type === "POLICY_CACHE" || event.tool_name).map((event) => <div key={event.id}><dt>{event.event_type === "POLICY_CACHE" ? "Redis cache" : event.tool_name ?? event.node_name} {event.details.attempt ? `#${event.details.attempt}` : ""}</dt><dd>{String(event.details.duration_ms ?? "—")} ms · {event.outcome}{event.details.cache_status ? ` · ${event.details.cache_status}` : ""}{event.details.cache_write_status ? ` / ${event.details.cache_write_status}` : ""}</dd></div>)}</dl></details>
  </section>;
}

function MessageComposer({ ticketId }: { ticketId: string }) {
  const [message, setMessage] = useState("");
  const queryClient = useQueryClient();
  const mutation = useMutation({ mutationFn: () => api.addMessage(ticketId, message, crypto.randomUUID()), onSuccess: async () => { setMessage(""); await queryClient.invalidateQueries({ queryKey: ["ticket"] }); } });
  const submit = (event: FormEvent) => { event.preventDefault(); if (message.trim()) mutation.mutate(); };
  return <form className="message-composer" onSubmit={submit}><textarea value={message} onChange={(event) => setMessage(event.target.value)} placeholder="Add an order number, refund amount, or follow-up..." /><button aria-label="Send message" disabled={mutation.isPending}><Send size={18} /></button></form>;
}
