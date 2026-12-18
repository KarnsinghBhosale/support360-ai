import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowRight, Filter, Plus, Search } from "lucide-react";
import { type FormEvent, useMemo, useState } from "react";
import { Link, useNavigate } from "react-router";

import { EmptyPanel, ErrorPanel, LoadingPanel, SectionHeading, StatusPill } from "~/components/ui";
import { api, compactId, formatTime } from "~/lib/api";
import { useConsole } from "./shell";

export function meta() { return [{ title: "Ticket Workspace · Support360 AI" }]; }

export default function Tickets() {
  const { mode } = useConsole();
  const [query, setQuery] = useState("");
  const [showCreate, setShowCreate] = useState(false);
  const tickets = useQuery({ queryKey: ["tickets", mode], queryFn: () => api.tickets(mode) });
  const filtered = useMemo(() => {
    const needle = query.toLowerCase();
    return (tickets.data?.items ?? []).filter((ticket) =>
      [ticket.subject, ticket.order_reference, ticket.id, ticket.status].some((value) => value?.toLowerCase().includes(needle)),
    );
  }, [query, tickets.data]);

  return (
    <div className="page-stack">
      <section className="page-title-row">
        <div><span className="eyebrow">TICKET OPERATIONS</span><h1>Ticket Workspace</h1><p>Business facts, Agent conclusions, and approval status stay in one context.</p></div>
        {mode === "customer" ? <button className="button button-primary" onClick={() => setShowCreate((value) => !value)}><Plus size={17} />Create ticket</button> : null}
      </section>

      {showCreate ? <CreateTicketCard onClose={() => setShowCreate(false)} /> : null}

      <section className="panel table-panel">
        <SectionHeading eyebrow="LIVE QUEUE" title={mode === "customer" ? "My Tickets" : "Tenant Tickets"} aside={<span className="queue-count">{filtered.length} visible</span>} />
        <div className="table-tools">
          <label className="search-field"><Search size={17} /><input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Search subject, order, or ticket ID" /></label>
          <button className="icon-button" title="Filters are available in a later server-cursor phase"><Filter size={17} /></button>
        </div>
        {tickets.isLoading ? <LoadingPanel label="Loading tenant tickets" /> : null}
        {tickets.error ? <ErrorPanel error={tickets.error} onRetry={() => tickets.refetch()} /> : null}
        {!tickets.isLoading && !tickets.error && filtered.length === 0 ? <EmptyPanel>No matching tickets. Create a logistics query or switch demo identity.</EmptyPanel> : null}
        {filtered.length ? (
          <div className="ticket-table">
            <div className="table-row table-header"><span>Ticket</span><span>Order</span><span>Result</span><span>Risk</span><span>Updated</span><span /></div>
            {filtered.map((ticket) => (
              <Link className="table-row" to={`/tickets/${ticket.id}`} key={ticket.id}>
                <span className="ticket-subject"><strong>{ticket.subject}</strong><small>{compactId(ticket.id)}</small></span>
                <span className="mono-cell">{ticket.order_reference ?? "UNLINKED"}</span>
                <span><StatusPill value={ticket.processing_result ?? ticket.status} /></span>
                <span className="risk-cell">{ticket.risk_level?.replaceAll("_", " ") ?? "—"}</span>
                <span>{formatTime(ticket.updated_at)}</span>
                <span><ArrowRight size={17} /></span>
              </Link>
            ))}
          </div>
        ) : null}
      </section>
    </div>
  );
}

function CreateTicketCard({ onClose }: { onClose: () => void }) {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [subject, setSubject] = useState("Check order logistics");
  const [message, setMessage] = useState("When will my order arrive?");
  const [order, setOrder] = useState("TP-0009");
  const mutation = useMutation({
    mutationFn: () => api.createTicket({ subject, message, order_reference: order || undefined }, crypto.randomUUID()),
    onSuccess: async (result) => {
      await queryClient.invalidateQueries({ queryKey: ["tickets"] });
      navigate(`/tickets/${result.ticket.id}`);
    },
  });
  const submit = (event: FormEvent) => { event.preventDefault(); mutation.mutate(); };
  return (
    <form className="panel create-card" onSubmit={submit}>
      <SectionHeading eyebrow="NEW REQUEST" title="Create and run an Agent ticket" aside={<button type="button" className="text-button" onClick={onClose}>Collapse</button>} />
      <div className="form-grid">
        <label><span>Subject</span><input value={subject} onChange={(e) => setSubject(e.target.value)} required /></label>
        <label><span>Order reference</span><input value={order} onChange={(e) => setOrder(e.target.value)} /></label>
        <label className="form-wide"><span>Customer message</span><textarea value={message} onChange={(e) => setMessage(e.target.value)} required /></label>
      </div>
      <div className="form-actions"><span className="form-error">{mutation.error?.message}</span><button className="button button-primary" disabled={mutation.isPending}>{mutation.isPending ? "Agent running…" : "Create and run"}<ArrowRight size={17} /></button></div>
    </form>
  );
}
