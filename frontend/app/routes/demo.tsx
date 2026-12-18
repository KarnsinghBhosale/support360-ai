import { useMutation } from "@tanstack/react-query";
import { ArrowRight, CheckCircle2, Copy, Database, Fingerprint, Play, RotateCcw, ShieldCheck, Stamp } from "lucide-react";
import { useEffect, useState } from "react";
import { Link } from "react-router";

import { api, compactId } from "~/lib/api";

export function meta() { return [{ title: "Demo · Support360 AI" }]; }

const steps = [
  { icon: Database, label: "Read facts", text: "Orders are read from the database; policies are retrieved through RAG and supplied as answer context." },
  { icon: ShieldCheck, label: "Route risk", text: "Read-only queries answer directly; refunds enter a deterministic approval boundary." },
  { icon: Stamp, label: "Human approval", text: "Interrupt waits are persisted and workflows resume from a checkpoint after a decision." },
  { icon: Fingerprint, label: "Idempotent actions", text: "A retry of the same request is safe; a new request uses a new action key." },
];

export default function Demo() {
  const [scenario, setScenario] = useState<"logistics" | "refund" | "policy">("logistics");
  const [idempotencyKey, setIdempotencyKey] = useState("");
  useEffect(() => setIdempotencyKey(crypto.randomUUID()), []);
  const mutation = useMutation({ mutationFn: () => api.createTicket(scenario === "policy" ? { subject: "Policy RAG demo", message: "What are the policy conditions for returns within seven days?" } : scenario === "logistics" ? { subject: "Logistics query demo", message: "When will my order TP-0009 arrive?", order_reference: "TP-0009" } : { subject: "Refund approval demo", message: "I want a refund of 20 CNY for order TP-0013", order_reference: "TP-0013" }, idempotencyKey) });
  const selectScenario = (next: "logistics" | "refund" | "policy") => { setScenario(next); setIdempotencyKey(crypto.randomUUID()); mutation.reset(); };
  const retry = () => mutation.mutate();
  return (
    <div className="page-stack demo-page">
      <section className="demo-hero"><div><span className="eyebrow">INTERVIEW FLIGHT PLAN · 5 MINUTES</span><h1>Do not just explain the architecture,<br /><em>let the system prove it.</em></h1><p>Choose a scenario and show how the Agent completes work within database boundaries.</p></div><div className="demo-duration"><span>DEMO WINDOW</span><strong>05:00</strong><small>From business question to database evidence</small></div></section>
      <div className="demo-layout">
        <section className="panel demo-console">
          <div className="scenario-switch"><button className={scenario === "logistics" ? "active" : ""} disabled={mutation.isPending} onClick={() => selectScenario("logistics")}>Read-only logistics</button><button className={scenario === "refund" ? "active" : ""} disabled={mutation.isPending} onClick={() => selectScenario("refund")}>Refund approval</button><button className={scenario === "policy" ? "active" : ""} disabled={mutation.isPending} onClick={() => selectScenario("policy")}>Policy RAG</button></div>
          <div className="demo-command"><span>REQUEST</span><p>{scenario === "policy" ? "What are the policy conditions for returns within seven days?" : scenario === "logistics" ? "When will my order TP-0009 arrive?" : "I want a refund of 20 CNY for order TP-0013"}</p><small>{scenario === "policy" ? "POLICY RAG · NO ORDER REQUIRED" : `ORDER · ${scenario === "logistics" ? "TP-0009" : "TP-0013"}`}</small></div>
          <div className="key-strip"><Fingerprint size={16} /><div><span>IDEMPOTENCY-KEY</span><code>{idempotencyKey}</code></div><Copy size={15} /></div>
          {!mutation.data ? <button className="launch-button" onClick={() => mutation.mutate()} disabled={mutation.isPending || !idempotencyKey}><Play />{mutation.isPending ? "Agent is executing..." : "Start this demo"}<ArrowRight /></button> : <div className="demo-result"><CheckCircle2 /><div><span>RUN COMPLETED / PAUSED SAFELY</span><h3>{mutation.data.ticket.processing_result?.replaceAll("_", " ") ?? mutation.data.ticket.status}</h3><p>Ticket {compactId(mutation.data.ticket.id)} · Run {compactId(mutation.data.run_id)}</p></div><Link className="button button-primary" to={`/tickets/${mutation.data.ticket.id}`}>Open execution runway</Link></div>}
          {mutation.data ? <button className="retry-proof" onClick={retry} disabled={mutation.isPending}><RotateCcw size={15} />Retry with the same key: return the same ticket/run without repeating execution</button> : null}
          {mutation.error ? <p className="inline-error">{mutation.error.message}</p> : null}
        </section>
        <aside className="demo-script"><span className="eyebrow">TALK TRACK</span><h2>Four key points</h2>{steps.map(({ icon: Icon, label, text }, index) => <div className="script-step" key={label}><span>{String(index + 1).padStart(2, "0")}</span><Icon /><div><strong>{label}</strong><p>{text}</p></div></div>)}</aside>
      </div>
    </div>
  );
}
