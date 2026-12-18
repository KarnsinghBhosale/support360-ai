import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Check, Clock3, ExternalLink, ShieldAlert, X } from "lucide-react";
import { Link } from "react-router";

import { EmptyPanel, ErrorPanel, LoadingPanel, SectionHeading, StatusPill } from "~/components/ui";
import { api, compactId, formatTime, type Approval } from "~/lib/api";
import { useConsole } from "./shell";

export function meta() { return [{ title: "Approval Center · Support360 AI" }]; }

export default function Approvals() {
  const { mode, setMode } = useConsole();
  const approvals = useQuery({ queryKey: ["approvals"], queryFn: api.approvals, enabled: mode === "approver" });

  if (mode !== "approver") {
    return <div className="page-stack"><section className="page-title-row"><div><span className="eyebrow">HUMAN APPROVAL GATE</span><h1>Approval Center</h1><p>High-risk actions are separated from customer identity and decided by an independent role.</p></div></section><div className="role-gate"><ShieldAlert /><span>ROLE REQUIRED</span><h2>Switch to Approver view</h2><p>Customer tokens cannot list or decide approvals. This separation is intentionally enforced.</p><button className="button button-warning" onClick={() => setMode("approver")}>Verify approver identity</button></div></div>;
  }
  return (
    <div className="page-stack">
      <section className="page-title-row"><div><span className="eyebrow">HUMAN APPROVAL GATE</span><h1>Approval Center</h1><p>Shows only the current tenant, with pending items prioritized.</p></div><div className="approval-counter"><Clock3 /><span>Pending</span><strong>{approvals.data?.items.filter((item) => item.status === "PENDING").length ?? 0}</strong></div></section>
      <section className="panel approval-queue">
        <SectionHeading eyebrow="DECISION QUEUE" title="Refund Actions" aside={<span className="source-chip">TENANT SCOPED</span>} />
        {approvals.isLoading ? <LoadingPanel label="Loading approval queue" /> : null}
        {approvals.error ? <ErrorPanel error={approvals.error} onRetry={() => approvals.refetch()} /> : null}
        {!approvals.isLoading && approvals.data?.items.length === 0 ? <EmptyPanel>No approval actions. Create a refund request in the demo first.</EmptyPanel> : null}
        <div className="approval-cards">{approvals.data?.items.map((approval) => <ApprovalCard approval={approval} key={approval.id} />)}</div>
      </section>
    </div>
  );
}

function ApprovalCard({ approval }: { approval: Approval }) {
  const queryClient = useQueryClient();
  const decide = useMutation({ mutationFn: (decision: "APPROVE" | "REJECT") => api.decideApproval(approval.id, decision, decision === "APPROVE" ? "Evidence and amount verified" : "Insufficient evidence; execution rejected"), onSuccess: async () => { await queryClient.invalidateQueries({ queryKey: ["approvals"] }); await queryClient.invalidateQueries({ queryKey: ["tickets"] }); } });
  const amount = String(approval.action_payload.amount ?? "—");
  return <article className={approval.status === "PENDING" ? "approval-card approval-pending" : "approval-card"}><div className="approval-card-head"><div><span className="mono-note">APP {compactId(approval.id)}</span><h3>{approval.subject ?? "Refund request"}</h3></div><StatusPill value={approval.status} /></div><div className="approval-amount"><span>REQUESTED EFFECT</span><strong>¥{amount}</strong><small>{approval.order_reference ?? "NO ORDER LINK"}</small></div><div className="approval-facts"><span>Requested <b>{formatTime(approval.requested_at)}</b></span><span>Action <b>{approval.action_type}</b></span><span>Idempotency <b>ONE EFFECT</b></span></div><div className="approval-card-actions"><Link className="text-link" to={`/tickets/${approval.ticket_id}`}>View evidence <ExternalLink size={14} /></Link>{approval.status === "PENDING" ? <><button className="button button-danger" onClick={() => decide.mutate("REJECT")} disabled={decide.isPending}><X size={16} />Reject</button><button className="button button-primary" onClick={() => decide.mutate("APPROVE")} disabled={decide.isPending}><Check size={16} />Approve and resume</button></> : null}</div>{decide.error ? <p className="inline-error">{decide.error.message}</p> : null}</article>;
}
