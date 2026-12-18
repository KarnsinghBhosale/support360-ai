# Support360 AI

Support360 AI is a multi-tenant after-sales support platform for order and delivery questions, policy retrieval, and human-approved refunds. It combines an English-language React operations console, a LangGraph workflow, a FastAPI service, and PostgreSQL-backed business controls.

`React · TypeScript · FastAPI · LangGraph · PostgreSQL · Redis · Docker Compose`

## Product preview

![Support360 AI operations dashboard](media/support360-ai-overview.png)

## Capabilities

| Capability | Behavior |
| --- | --- |
| Order and delivery queries | Answers from tenant-scoped order facts and masks tracking details |
| Policy retrieval | Retrieves applicable policy passages and cites its sources |
| Multi-turn requests | Requests missing order details or refund amounts without guessing |
| Refund approvals | Pauses for a human decision, rechecks the order, then executes a mock refund |
| Tenant and role isolation | Restricts access by tenant, customer ownership, and role |
| Idempotent execution | Safely retries requests without duplicating tickets, approvals, or refunds |
| Operations console | Shows tickets, approvals, results, execution events, and workload summaries |
| Optional retrieval cache | Uses Redis with tenant and version isolation, with direct-retrieval fallback |

## How it works

```mermaid
flowchart TD
    UI["Support360 AI console"] --> API["FastAPI: identity and business commands"]
    API --> G["LangGraph: classify, query orders, retrieve policies"]
    G --> R["Evidence-backed answer or request for information"]
    G --> A["Refund proposal: pause for human approval"]
    A --> V["Resume workflow and recheck order facts"]
    V --> F["Execute mock refund"]
    API <--> DB[("PostgreSQL: orders, tickets, approvals, and audit")]
    G <--> DB
    G --> C["Policy retrieval with optional Redis cache"]
```

Ticket status and processing result are tracked separately. Missing customer input, insufficient evidence, dependency failures, and completed answers remain distinguishable.

## Quickstart

The demo requires Docker Desktop with Docker Compose. Create a local environment file and set BM25 retrieval to avoid downloading embedding models:

```powershell
Copy-Item .env.example .env
```

Add this line to `.env`:

```dotenv
TICKETPILOT_RETRIEVAL_STRATEGY=bm25
```

Start the demo:

```powershell
docker compose -f compose.yaml -f docker/compose.ticketpilot-demo.yaml up -d --build
```

Open the applications:

- Operations console: <http://localhost:3000>
- API health: <http://localhost:8080/health>
- Support workbench: <http://localhost:8501>

The demo uses synthetic data and a deterministic reasoner; no model API key is required. Refunds are mock actions. Never commit `.env` or real credentials. Real-model setup is documented in [`.env.example`](.env.example).

To stop the demo:

```powershell
docker compose -f compose.yaml -f docker/compose.ticketpilot-demo.yaml down
```

## Verification

```powershell
uv sync --frozen --extra retrieval
uv run pytest
uv run pytest tests/ticketpilot --run-docker
uv run python scripts/ticketpilot_demo.py
```

PostgreSQL and API integration checks require the demo stack. The frontend can be checked with:

```powershell
Set-Location frontend
npm ci
npm run typecheck
npm test
npm run build
```

## Validation results

| Workload | Result |
| --- | --- |
| Synthetic history load | 1,000,000 orders and 3,246,760 related rows across 12 tenants; 21 cross-table checks passed |
| Concurrent retry checks | 100 identical creates produced one ticket/run; 100 identical approvals executed one mock refund |
| HTTP read workload | 5,000/5,000 successful responses; local peak about 199 requests/s at concurrency 20 |
| Intent and slot evaluation | 101/120 strict matches (84.17%) on a Chinese-language diagnostic set |
| Targeted schema regression | 44/45 strict matches (97.78%) on a separate 45-case regression set |
| Automated checks | Default Python: 325 passed, 44 skipped; PostgreSQL: 147 passed; frontend: 4 tests passed |

The model evaluation used `qwen3.7-flash`. A strict match requires intent, order reference, amount, and full-refund flag to agree. The 45-case result is a targeted regression, not a new score for all 120 cases. HTTP read measurements exclude model calls and writes. Test selections overlap and should not be added together.

## License and attribution

Support360 AI builds on the MIT-licensed [agent-service-toolkit](https://github.com/JoshuaC215/agent-service-toolkit). Its service and checkpoint infrastructure support the tenant-scoped repositories, approval controls, idempotency, retrieval, and operations console in this project. The upstream copyright notice is retained in [LICENSE](LICENSE).
