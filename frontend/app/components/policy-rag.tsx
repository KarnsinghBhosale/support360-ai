import type { Message, RunEvent } from "~/lib/api";

const strategies: Record<string, string> = {
  keyword: "Keyword retrieval",
  bm25: "BM25 lexical retrieval",
  dense: "BGE vector retrieval",
  hybrid: "BM25 + BGE → RRF fusion",
  rerank: "BM25 + BGE → RRF fusion → Cross-Encoder reranking",
};

export function PolicyRag({ events, messages, runId, loading, failed }: {
  events: RunEvent[];
  messages: Message[];
  runId?: string | null;
  loading: boolean;
  failed: boolean;
}) {
  const retrieval = [...events].reverse().find(event => event.run_id === runId && event.tool_name === "search_policy");
  const details = retrieval?.details;
  const citations = messages.filter(message => runId && message.run_id === runId && message.role === "AGENT").flatMap(message => message.citations);
  const unique = [...new Map(citations.map(citation => [citation.chunk_id ?? citation.source_id, citation])).values()];
  const strategy = String(details?.retrieval_strategy ?? "");
  const status = loading ? "Loading run records" : failed ? "Failed to load run records" : !retrieval ? "No policy retrieval record for this run" : details?.error_code === "DEPENDENCY_TIMEOUT" ? "Retrieval service timed out" : Number(details?.evidence_count) === 0 ? "No usable policy evidence retrieved" : "Policy evidence retrieved";
  return <section className="panel context-card" aria-label="After-sales policy RAG">
    <span className="eyebrow">POLICY RAG</span><h2>Policy-Retrieval-Augmented Answer</h2>
    <p>{status}</p>
    {details && <dl>
      <div><dt>Retrieval strategy</dt><dd>{strategies[strategy] ?? (strategy || "Not recorded")}</dd></div>
      <div><dt>Evidence retrieved</dt><dd>{String(details.evidence_count ?? "Not recorded")}</dd></div>
      <div><dt>Retrieval time (including cache wait)</dt><dd>{String(details.duration_ms ?? "Not recorded")} ms</dd></div>
      <div><dt>Embedding</dt><dd>{String(details.embedding_model ?? "Not used")}</dd></div>
      <div><dt>Reranker</dt><dd>{String(details.reranker_model ?? "Not used")}</dd></div>
      <div><dt>Corpus version</dt><dd>{String(details.corpus_id ?? "Not recorded")}</dd></div>
    </dl>}
    <p className="muted-copy">Process: filter policies by tenant and effective version → retrieve passages → provide evidence to the answerer → validate citation IDs. Demo mode uses a deterministic answerer; LLM mode generates answers with a model.</p>
    <details><summary>View policy text cited in this answer ({unique.length})</summary>
      {unique.length ? unique.map(citation => <article key={citation.chunk_id ?? citation.source_id}>
        <h3>{citation.title}</h3><p>{citation.excerpt ?? "No source text was provided for this citation"}</p>
        <small>{citation.chunk_id ?? citation.source_id} · {citation.policy_version ?? "Version not recorded"}{citation.effective_at ? ` · Effective ${citation.effective_at}` : ""}</small>
      </article>) : <p>No citation-backed answer is available for this run; retrieved evidence does not mean an answer was generated.</p>}
    </details>
  </section>;
}
