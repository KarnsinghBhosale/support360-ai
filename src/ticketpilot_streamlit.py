"""TicketPilot demo workbench rendered inside the Streamlit app.

Only the stable ``/v1`` business API is used; LangGraph checkpoints are never read here.
Identity tokens stay server-side in the Streamlit process — the browser only sees labels.
"""

import json
import os
from datetime import datetime
from typing import Any
from uuid import uuid4

import streamlit as st

from client import TicketPilotClient, TicketPilotClientError

TICKET_STATE_KEY = "ticketpilot_ticket_snapshot"
EVENTS_STATE_KEY = "ticketpilot_run_events"
TICKET_RUNS_KEY = "ticketpilot_ticket_runs"
SESSION_TICKETS_KEY = "ticketpilot_session_tickets"
LAST_REQUEST_KEY = "ticketpilot_last_request"
RETRY_RESULT_KEY = "ticketpilot_retry_result"
NOTICE_KEY = "ticketpilot_notice"
FORM_RESET_KEY = "ticketpilot_reset_form"
FOLLOWUP_RESET_KEY = "ticketpilot_reset_followup"
PREFILL_KEY = "ticketpilot_prefill"
BACKEND_INFO_KEY = "ticketpilot_backend_info"
IDENTITY_PROBES_KEY = "ticketpilot_identity_probes"

CUSTOM_IDENTITY = "Custom token..."
SOURCE_ENV = "Local .env token"
SOURCE_DOCKER = "Docker demo token"

FORM_DEFAULTS = {
    "ticketpilot_subject": "",
    "ticketpilot_message": "",
    "ticketpilot_order_reference": "",
}

ROLE_LABELS = {"CUSTOMER": "Customer", "STAFF": "Support staff", "APPROVER": "Approver", "ADMIN": "Administrator"}
STATUS_LABELS = {
    "NEW": "New",
    "PROCESSING": "Processing",
    "WAITING_INFORMATION": "Waiting for information",
    "WAITING_APPROVAL": "Waiting for approval",
    "RESOLVED": "Resolved",
    "FAILED": "Failed",
}
STATUS_COLORS = {
    "NEW": "gray",
    "PROCESSING": "blue",
    "WAITING_INFORMATION": "orange",
    "WAITING_APPROVAL": "orange",
    "RESOLVED": "green",
    "FAILED": "red",
}
STATUS_ICONS = {
    "NEW": "🆕",
    "PROCESSING": "⏳",
    "WAITING_INFORMATION": "🟡",
    "WAITING_APPROVAL": "⏸️",
    "RESOLVED": "✅",
    "FAILED": "❌",
}
RESULT_LABELS = {
    "ANSWERED": ("green", "Answered with evidence"),
    "NEEDS_INPUT": ("orange", "Customer input needed"),
    "WAITING_APPROVAL": ("orange", "Refund waiting for human approval"),
    "DEPENDENCY_FAILED": ("red", "Dependency failed; retry later"),
    "INSUFFICIENT_EVIDENCE": ("red", "Insufficient evidence; human review needed"),
    "PROCESSING_FAILED": ("red", "Processing failed"),
}
RESULT_MESSAGES = {
    "ANSWERED": (st.success, "This run was answered using order facts and policy evidence."),
    "NEEDS_INPUT": (st.info, "Not resolved: the system did not guess missing information and is waiting for the customer."),
    "WAITING_APPROVAL": (st.warning, "Not completed: the refund proposal is saved and the workflow is paused for human approval."),
    "DEPENDENCY_FAILED": (
        st.error,
        "Not resolved: an external dependency is unavailable. This is not 'order not found'; retry later.",
    ),
    "INSUFFICIENT_EVIDENCE": (st.warning, "Not resolved: no citable policy evidence was found, so the system did not invent a conclusion."),
    "PROCESSING_FAILED": (st.error, "This run failed; retry or escalate for human review."),
}
CATEGORY_LABELS = {
    "ORDER_STATUS": "Order / logistics query",
    "REFUND": "Refund request",
    "POLICY": "Policy question",
    "OTHER": "Other",
}
RISK_LABELS = {"READ_ONLY": "Read-only", "HIGH_RISK_WRITE": "High-risk write"}
PAYMENT_LABELS = {
    "PENDING": "Pending",
    "PAID": "Paid",
    "PARTIALLY_REFUNDED": "Partially refunded",
    "REFUNDED": "Fully refunded",
    "CANCELLED": "Cancelled",
}
FULFILLMENT_LABELS = {
    "PENDING": "Pending",
    "PROCESSING": "Processing",
    "SHIPPED": "Shipped",
    "DELIVERED": "Delivered",
    "CANCELLED": "Cancelled",
}
ACTOR_LABELS = {"CUSTOMER": "Customer", "AGENT": "Agent", "SYSTEM": "System", "STAFF": "Human"}
TOOL_LABELS = {
    "query_order": "Order query",
    "search_policy": "Policy retrieval",
    "execute_refund_mock": "Mock refund execution",
}
EVENT_LABELS = {
    "TICKET_CREATED": "Ticket created",
    "MESSAGE_ADDED": "Customer message added",
    "RUN_STARTED": "Processing started",
    "TICKET_TRIAGED": "Intent classified",
    "ORDER_LINKED": "Ticket linked to order",
    "TOOL_SUCCEEDED": "Tool succeeded",
    "TOOL_FAILED": "Tool failed",
    "TICKET_RESOLVED": "Ticket resolved",
    "TICKET_INFORMATION_REQUESTED": "Customer input requested",
    "DEPENDENCY_FAILED": "External dependency failed",
    "INSUFFICIENT_EVIDENCE": "Insufficient evidence",
    "RUN_FAILED": "Processing failed",
    "REFUND_APPROVAL_REQUESTED": "Refund proposal saved; awaiting human approval",
    "REFUND_APPROVAL_REPLAYED": "Same refund action replayed using the original approval",
    "APPROVAL_DECIDED": "Human approval decided",
    "APPROVAL_DECISION_REPLAYED": "Repeated approval request replayed safely",
    "REFUND_EXECUTED": "Mock refund executed",
    "REFUND_REJECTED": "Refund rejected",
    "REFUND_EXECUTION_BLOCKED": "Refund blocked after pre-execution revalidation",
}
OUTCOME_ICONS = {"STARTED": "🔵", "SUCCEEDED": "✅", "BLOCKED": "⏸️", "FAILED": "❌"}
REASONER_LABELS = {
    "llm": "Real model",
    "deterministic_demo": "Deterministic demo (no model call)",
}

DEFAULT_IDENTITIES = [
    {
        "label": "Customer · customer-demo-01",
        "token": "demo-customer-token",
        "role": "CUSTOMER",
        "tenant_id": "tenant-demo-01",
        "actor_id": "customer-demo-01",
    },
    {
        "label": "Approver · approver-demo-01",
        "token": "demo-approver-token",
        "role": "APPROVER",
        "tenant_id": "tenant-demo-01",
        "actor_id": "approver-demo-01",
    },
    {
        "label": "Other tenant approver · tenant-demo-02",
        "token": "other-tenant-token",
        "role": "APPROVER",
        "tenant_id": "tenant-demo-02",
        "actor_id": "approver-demo-02",
    },
]

SCENARIOS = [
    {
        "key": "logistics",
        "title": "📦 Check logistics",
        "subject": "Check order logistics",
        "message": "Please check the logistics status and estimated delivery time for order TP-0009.",
        "order_reference": "TP-0009",
        "expect": "Read-only query: order tool → masked tracking → evidence-backed answer",
    },
    {
        "key": "policy",
        "title": "📖 Ask about refund policy",
        "subject": "Ask about refund policy",
        "message": "What is your refund policy? Is there a maximum refund amount?",
        "order_reference": "",
        "expect": "Policy question: retrieve and cite policy, without creating a refund",
    },
    {
        "key": "denied",
        "title": "🚫 Mention refund but do not request it",
        "subject": "Check logistics only",
        "message": "I do not need a refund. I just want to check where order TP-0013 is in transit.",
        "order_reference": "TP-0013",
        "expect": "Negated refund: classify as logistics, do not create a proposal",
    },
    {
        "key": "vague_refund",
        "title": "🌗 Partial refund without amount",
        "subject": "Request a partial refund",
        "message": "I want to request a partial refund for order TP-0013.",
        "order_reference": "TP-0013",
        "expect": "Missing amount: wait for input; do not assume full refund",
    },
    {
        "key": "refund_100",
        "title": "💴 Explicit 100 CNY refund",
        "subject": "Request a 100 CNY refund",
        "message": "Request a 100 CNY refund for order TP-0013.",
        "order_reference": "TP-0013",
        "expect": "Explicit amount: create refund proposal and wait for approval",
    },
]

FOLLOWUP_CHIPS = {
    "WAITING_INFORMATION": [
        ("Add amount: 100 CNY", "100 CNY"),
        ("Change to full refund", "I want to request a full refund."),
        ("Cancel refund", "Cancel the refund."),
    ],
    "RESOLVED": [
        ("Confirm current logistics", "Please confirm the current logistics status for order {order}."),
        ("Request 100 CNY refund", "Request a 100 CNY refund for order {order}."),
    ],
    "RESOLVED:REFUND": [
        ("Request the same amount again", "Request another 100 CNY refund for order {order}."),
        ("Confirm current logistics", "Please confirm the current logistics status for order {order}."),
    ],
    "FAILED": [("Retry the same question", "Please check the status of order {order} again.")],
}

WORKBENCH_CSS = """
<style>
[data-testid="stMainBlockContainer"], .block-container {
    max-width: 1320px;
    padding-top: 1.5rem;
}
[data-testid="stSidebar"] .stButton button { text-align: left; justify-content: flex-start; }
</style>
"""


def _error_text(error: TicketPilotClientError) -> str:
    hints = {
        "UNAUTHORIZED": "The backend did not accept this identity token. Confirm the token source matches the backend (local .env or Docker demo).",
        "FORBIDDEN": "This identity is not allowed to perform the action. Switch identity in the sidebar.",
        "RESOURCE_NOT_FOUND": "The resource is not visible to this identity. Cross-tenant and cross-customer access return 404 without revealing existence.",
        "DEPENDENCY_UNAVAILABLE": "TicketPilot is disabled or the database is unavailable.",
    }
    hint = hints.get(error.code or "")
    prefix = f"{error.code}: {error}" if error.code else str(error)
    return f"{prefix}\n\n{hint}" if hint else prefix


def _show_error(error: Exception) -> None:
    if isinstance(error, TicketPilotClientError):
        st.error(_error_text(error))
    else:
        st.error(str(error))


def _short(value: Any, length: int = 8) -> str:
    text = str(value or "")
    return text[:length] if text else "-"


def _parse_time(value: Any) -> datetime | None:
    if not isinstance(value, str) or not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def _format_time(value: Any) -> str:
    parsed = _parse_time(value)
    if parsed is None:
        return str(value or "")
    if parsed.tzinfo is not None:
        parsed = parsed.astimezone()
    return parsed.strftime("%H:%M:%S")


def _format_amount(value: Any, currency: Any = None) -> str:
    if value is None or value == "":
        return "-"
    try:
        text = f"{float(value):,.2f}"
    except (TypeError, ValueError):
        text = str(value)
    return f"{text} {currency}" if currency else text


def _badge(text: str, color: str) -> str:
    return f":{color}-badge[{text}]"


def _triage_text(details: dict[str, Any]) -> str:
    category = str(details.get("category") or "")
    risk = str(details.get("risk_level") or "")
    return f"{CATEGORY_LABELS.get(category, category)} · {RISK_LABELS.get(risk, risk)}"


# --- identities -----------------------------------------------------------------


def _env_identities() -> list[dict[str, Any]]:
    raw = os.getenv("TICKETPILOT_AUTH_TOKENS")
    if not raw:
        return []
    try:
        mapping = json.loads(raw)
    except ValueError:
        return []
    if not isinstance(mapping, dict):
        return []
    identities: list[dict[str, Any]] = []
    tenants = {str(entry.get("tenant_id")) for entry in mapping.values() if isinstance(entry, dict)}
    for token, entry in mapping.items():
        if not isinstance(entry, dict):
            continue
        role = str(entry.get("role", ""))
        actor = str(entry.get("actor_id", ""))
        tenant = str(entry.get("tenant_id", ""))
        label = f"{ROLE_LABELS.get(role, role)} · {actor}"
        if len(tenants) > 1:
            label += f" · {tenant}"
        identities.append(
            {
                "label": label,
                "token": str(token),
                "role": role,
                "tenant_id": tenant,
                "actor_id": actor,
            }
        )
    return identities


def _default_source(client: TicketPilotClient, env_identities: list[dict[str, Any]]) -> str:
    # Pick whichever token set the running backend actually accepts, so a demo never
    # starts on a 401 just because a local and a Docker backend swapped places on 8080.
    if _probe_identity(client, env_identities[0]["token"]) == "ok":
        return SOURCE_ENV
    if _probe_identity(client, DEFAULT_IDENTITIES[0]["token"]) == "ok":
        return SOURCE_DOCKER
    return SOURCE_ENV


def _select_identity(client: TicketPilotClient) -> dict[str, Any] | None:
    env_identities = _env_identities()
    if env_identities:
        options = [SOURCE_ENV, SOURCE_DOCKER]
        source = st.radio(
            "Token source",
            options,
            index=options.index(_default_source(client, env_identities)),
            horizontal=True,
            key="ticketpilot_identity_source",
            help="Local `run_service.py` reads tokens from .env; the Docker demo backend uses demo-*-token values.",
        )
        identities = env_identities if source == SOURCE_ENV else DEFAULT_IDENTITIES
    else:
        identities = DEFAULT_IDENTITIES
    labels = [item["label"] for item in identities] + [CUSTOM_IDENTITY]
    chosen = st.selectbox("Demo identity", labels, key="ticketpilot_identity")
    if chosen == CUSTOM_IDENTITY:
        token = st.text_input(
            "Custom token",
            type="password",
            key="ticketpilot_custom_token",
            help="Enter a token configured in the backend's TICKETPILOT_AUTH_TOKENS setting.",
        )
        if not token:
            return None
        return {"label": CUSTOM_IDENTITY, "token": token, "role": None}
    for item in identities:
        if item["label"] == chosen:
            return item
    return None


def _probe_identity(client: TicketPilotClient, token: str) -> Any:
    probes = st.session_state.setdefault(IDENTITY_PROBES_KEY, {})
    if token not in probes:
        probes[token] = client.probe_identity(token)
    return probes[token]


def _render_identity_status(client: TicketPilotClient, identity: dict[str, Any] | None) -> None:
    if identity is None:
        st.info("Select or enter an identity token.")
        return
    role = identity.get("role")
    if role:
        st.caption(
            f"Role **{ROLE_LABELS.get(role, role)}** · Tenant `{identity.get('tenant_id', '-')}` · "
            f"Actor `{identity.get('actor_id', '-')}`"
        )
    probe = _probe_identity(client, identity["token"])
    if probe == "ok":
        st.caption("✅ Backend accepted this identity")
    elif probe == "unauthorized":
        st.error(
            "❌ The backend rejected this token (401). Local `.env` tokens work only with the local backend; "
            "`demo-*-token` values work only with the Docker demo backend. Switch the token source."
        )
    elif probe == "unreachable":
        st.error("⚠️ Cannot connect to the backend. Confirm the service is running on port 8080.")
    elif probe == "forbidden":
        st.warning("⚠️ The token is valid, but this role cannot read tickets.")
    if st.button("Recheck identity", key="ticketpilot_reprobe"):
        st.session_state.pop(IDENTITY_PROBES_KEY, None)
        st.rerun()


# --- session state helpers ------------------------------------------------------


def _ticket_runs(ticket_id: str) -> list[str]:
    runs = st.session_state.setdefault(TICKET_RUNS_KEY, {})
    return runs.setdefault(ticket_id, [])


def _remember_run(ticket_id: str, run_id: Any) -> None:
    if isinstance(run_id, str) and run_id not in _ticket_runs(ticket_id):
        _ticket_runs(ticket_id).append(run_id)


def _remember_ticket(ticket: dict[str, Any]) -> None:
    st.session_state[TICKET_STATE_KEY] = ticket
    ticket_id = str(ticket.get("id", ""))
    for message in ticket.get("messages", []) or []:
        if isinstance(message, dict):
            _remember_run(ticket_id, message.get("run_id"))
    tickets = st.session_state.setdefault(SESSION_TICKETS_KEY, {})
    tickets[ticket_id] = {
        "subject": ticket.get("subject", ""),
        "status": ticket.get("status", ""),
        "processing_result": ticket.get("processing_result"),
        "order_reference": ticket.get("order_reference"),
    }


def _remember_run_result(result: dict[str, Any]) -> str:
    ticket = result.get("ticket")
    ticket_id = str(ticket.get("id", "")) if isinstance(ticket, dict) else ""
    _remember_run(ticket_id, result.get("run_id"))
    return ticket_id


def _sync_ticket(client: TicketPilotClient, token: str, ticket_id: str) -> None:
    ticket = client.get_ticket(token, ticket_id)
    _remember_ticket(ticket)
    events = st.session_state.setdefault(EVENTS_STATE_KEY, {})
    for run_id in list(_ticket_runs(ticket_id)):
        try:
            response = client.get_run_events(token, run_id)
        except TicketPilotClientError:
            continue
        run_events = response.get("events", []) if isinstance(response, dict) else []
        events[run_id] = run_events if isinstance(run_events, list) else []


def _merged_events(ticket_id: str) -> list[dict[str, Any]]:
    events = st.session_state.get(EVENTS_STATE_KEY, {})
    merged: list[tuple[Any, int, dict[str, Any]]] = []
    order = 0
    for run_id in _ticket_runs(ticket_id):
        for event in events.get(run_id, []):
            if isinstance(event, dict):
                parsed = _parse_time(event.get("occurred_at"))
                merged.append((parsed.timestamp() if parsed else 0.0, order, event))
                order += 1
    merged.sort(key=lambda item: (item[0], item[1]))
    return [item[2] for item in merged]


def _current_ticket() -> dict[str, Any] | None:
    ticket = st.session_state.get(TICKET_STATE_KEY)
    return ticket if isinstance(ticket, dict) else None


def _open_ticket(client: TicketPilotClient, token: str, ticket_id: str) -> None:
    try:
        with st.spinner("Loading ticket and audit timeline..."):
            _sync_ticket(client, token, ticket_id)
        st.session_state.pop(RETRY_RESULT_KEY, None)
        st.rerun()
    except TicketPilotClientError as error:
        _show_error(error)


# --- sidebar --------------------------------------------------------------------


def _render_backend_info(client: TicketPilotClient, base_url: str) -> None:
    info = st.session_state.get(BACKEND_INFO_KEY)
    if info is None:
        try:
            info = client.get_info()
        except TicketPilotClientError:
            info = {}
        st.session_state[BACKEND_INFO_KEY] = info
    model = info.get("default_model", "Unknown") if isinstance(info, dict) else "Unknown"
    mode = info.get("ticketpilot_reasoner_mode") if isinstance(info, dict) else None
    mode_label = REASONER_LABELS.get(str(mode), str(mode) if mode else "Unknown")
    st.caption(f"Backend `{base_url}`")
    st.caption(f"Model `{model}` · Reasoner {mode_label}")


def _render_sidebar(client: TicketPilotClient, base_url: str) -> dict[str, Any] | None:
    with st.sidebar:
        st.markdown("### 🎫 Support360 AI Workbench")
        st.caption("Demo environment · synthetic data · mock refunds · identity switching is local demo access, not production authentication.")

        st.markdown("**Demo identity**")
        identity = _select_identity(client)
        _render_identity_status(client, identity)

        st.markdown("**Demo scenarios**")
        st.caption("Select a scenario to prefill the new-ticket form, then choose 'Create and run'.")
        for scenario in SCENARIOS:
            if st.button(
                scenario["title"],
                key=f"ticketpilot_scenario_{scenario['key']}",
                help=scenario["expect"],
                width="stretch",
            ):
                st.session_state[PREFILL_KEY] = {
                    "ticketpilot_subject": scenario["subject"],
                    "ticketpilot_message": scenario["message"],
                    "ticketpilot_order_reference": scenario["order_reference"],
                }
                st.session_state.pop(TICKET_STATE_KEY, None)
                st.session_state.pop(RETRY_RESULT_KEY, None)
                st.rerun()
        if st.button("＋ Blank new ticket", key="ticketpilot_new_blank", width="stretch"):
            st.session_state[FORM_RESET_KEY] = True
            st.session_state.pop(TICKET_STATE_KEY, None)
            st.session_state.pop(RETRY_RESULT_KEY, None)
            st.rerun()

        st.markdown("**Tickets in this session**")
        tickets = st.session_state.get(SESSION_TICKETS_KEY, {})
        current = _current_ticket()
        current_id = str(current.get("id")) if current else None
        if not tickets:
            st.caption("No tickets yet. Select a scenario to begin.")
        for ticket_id, summary in reversed(list(tickets.items())):
            status = summary.get("status", "")
            label = f"{STATUS_ICONS.get(status, '•')} {summary.get('subject') or ticket_id[:8]}"
            if st.button(
                label,
                key=f"ticketpilot_open_{ticket_id}",
                type="primary" if ticket_id == current_id else "secondary",
                help=f"{STATUS_LABELS.get(status, status)} · Ticket {ticket_id[:8]}",
                width="stretch",
            ):
                if identity is None:
                    st.error("Select an identity first.")
                else:
                    _open_ticket(client, identity["token"], ticket_id)
        with st.expander("Open by ticket ID"):
            ticket_id = st.text_input("Ticket ID", key="ticketpilot_lookup_ticket_id")
            if st.button("Open ticket", key="ticketpilot_refresh_ticket"):
                if identity is None or not ticket_id:
                    st.error("Identity and ticket ID are required.")
                else:
                    _open_ticket(client, identity["token"], ticket_id.strip())

        with st.expander("What this page demonstrates"):
            st.markdown(
                "- **Entry isolation**: exposes only `/v1`; cross-tenant access returns 404\n"
                "- **Intent boundaries**: mentioning a refund is not requesting it; missing amount is not full refund\n"
                "- **Run ownership**: one ticket has only one active run at a time\n"
                "- **Two idempotency layers**: retries reuse the run; a new message is a new action\n"
                "- **Result semantics**: distinguishes answered, input needed, approval, dependency failure, and insufficient evidence"
            )
        _render_backend_info(client, base_url)
    return identity


# --- main area: ticket header, chat, context ------------------------------------


def _render_header(ticket: dict[str, Any]) -> None:
    status = str(ticket.get("status", ""))
    result = ticket.get("processing_result")
    badges = [_badge(STATUS_LABELS.get(status, status or "-"), STATUS_COLORS.get(status, "gray"))]
    if result in RESULT_LABELS:
        color, label = RESULT_LABELS[result]
        badges.append(_badge(label, color))
    category = ticket.get("category")
    if category:
        badges.append(_badge(CATEGORY_LABELS.get(category, category), "blue"))
    risk = ticket.get("risk_level")
    if risk:
        badges.append(
            _badge(RISK_LABELS.get(risk, risk), "red" if risk == "HIGH_RISK_WRITE" else "gray")
        )
    st.markdown(f"### {ticket.get('subject', 'Ticket')}")
    st.markdown(" ".join(badges))
    if result in RESULT_MESSAGES:
        renderer, message = RESULT_MESSAGES[result]
        renderer(message)
    elif status == "PROCESSING":
        st.info("The ticket is processing.")


def _render_citations(citations: Any) -> None:
    if not isinstance(citations, list) or not citations:
        return
    for citation in citations:
        if not isinstance(citation, dict):
            continue
        title = citation.get("title") or citation.get("source_id") or "Policy evidence"
        with st.expander(f"📎 Policy evidence: {title}"):
            if citation.get("excerpt"):
                st.write(citation["excerpt"])
            st.caption(
                f"Source `{citation.get('source_id', '-')}` · Chunk `{citation.get('chunk_id', '-')}`"
            )


def _render_conversation(ticket: dict[str, Any]) -> None:
    messages = ticket.get("messages")
    if not isinstance(messages, list) or not messages:
        st.caption("No messages.")
        return
    for message in messages:
        if not isinstance(message, dict):
            continue
        role = str(message.get("role", ""))
        is_customer = role == "CUSTOMER"
        with st.chat_message("user" if is_customer else "assistant"):
            st.markdown(message.get("content", ""))
            meta = [_format_time(message.get("created_at"))]
            if message.get("run_id"):
                meta.append(f"run `{_short(message['run_id'])}`")
            st.caption(" · ".join(item for item in meta if item))
            if not is_customer:
                _render_citations(message.get("citations"))


def _followup_chips(ticket: dict[str, Any]) -> None:
    status = str(ticket.get("status", ""))
    chips = FOLLOWUP_CHIPS.get(f"{status}:{ticket.get('category')}") or FOLLOWUP_CHIPS.get(status)
    if not chips:
        return
    order = ticket.get("order_reference") or "TP-0013"
    columns = st.columns(len(chips))
    for column, (title, template) in zip(columns, chips, strict=True):
        if column.button(title, key=f"ticketpilot_chip_{title}", width="stretch"):
            st.session_state["ticketpilot_followup_message"] = template.format(order=order)


def _render_retry_result() -> None:
    result = st.session_state.get(RETRY_RESULT_KEY)
    if not isinstance(result, dict):
        return
    kind = "Create ticket" if result.get("kind") == "create" else "Add message"
    if result.get("same_run"):
        st.success(
            f"Idempotency verified: replaying '{kind}' with the same Idempotency-Key and body "
            f"returned the same run `{_short(result.get('run_id'))}`; "
            "the workflow was not executed again and no duplicate message, approval, or refund was created.",
            icon="🔁",
        )
    else:
        st.warning(
            f"Replaying '{kind}' returned a different run: `{_short(result.get('previous_run_id'))}` → "
            f"`{_short(result.get('run_id'))}`. Confirm the request body matches the previous request."
        )


def _replay_last_request(client: TicketPilotClient, token: str) -> None:
    last = st.session_state.get(LAST_REQUEST_KEY)
    if not isinstance(last, dict):
        st.error("There is no replayable request in this session.")
        return
    try:
        with st.spinner("Replaying the last request with its original Idempotency-Key..."):
            if last["kind"] == "create":
                result = client.create_ticket(
                    token,
                    subject=last["payload"]["subject"],
                    message=last["payload"]["message"],
                    idempotency_key=last["idempotency_key"],
                    order_reference=last["payload"].get("order_reference"),
                )
            else:
                result = client.add_message(
                    token,
                    last["ticket_id"],
                    message=last["payload"]["message"],
                    idempotency_key=last["idempotency_key"],
                )
            ticket_id = _remember_run_result(result)
            _sync_ticket(client, token, ticket_id or last["ticket_id"])
        st.session_state[RETRY_RESULT_KEY] = {
            "kind": last["kind"],
            "same_run": result.get("run_id") == last.get("run_id"),
            "run_id": result.get("run_id"),
            "previous_run_id": last.get("run_id"),
        }
        st.rerun()
    except (KeyError, TicketPilotClientError) as error:
        _show_error(error)


def _render_followup(
    client: TicketPilotClient, identity: dict[str, Any], ticket: dict[str, Any]
) -> None:
    token = identity["token"]
    status = str(ticket.get("status", ""))
    ticket_id = str(ticket.get("id", ""))
    st.markdown("**Continue conversation**")
    if status == "WAITING_APPROVAL":
        st.info("The ticket is waiting for human approval. Follow-up messages are unavailable until it resumes.")
    elif status == "PROCESSING":
        st.info("The ticket is processing. Refresh later.")
    elif identity.get("role") == "APPROVER":
        st.info("Approvers cannot send customer messages. Switch to the customer identity in the sidebar.")
    else:
        _followup_chips(ticket)
        st.session_state.setdefault("ticketpilot_followup_message", "")
        message = st.text_area(
            "Follow-up message",
            key="ticketpilot_followup_message",
            placeholder="Example: 100 CNY / Cancel the refund / Request another 100 CNY refund",
            label_visibility="collapsed",
        )
        st.caption("Each send generates a new Idempotency-Key; only one active run is allowed per ticket at a time.")
        send, retry = st.columns(2)
        if send.button(
            "Send and run", key="ticketpilot_add_message", type="primary", width="stretch"
        ):
            if not message:
                st.error("The follow-up message cannot be empty.")
            else:
                key = f"ui-msg-{uuid4()}"
                try:
                    with st.spinner("Adding the message and starting a new run on the original thread..."):
                        result = client.add_message(
                            token, ticket_id, message=message, idempotency_key=key
                        )
                        _remember_run_result(result)
                        _sync_ticket(client, token, ticket_id)
                    st.session_state[LAST_REQUEST_KEY] = {
                        "kind": "message",
                        "ticket_id": ticket_id,
                        "payload": {"message": message},
                        "idempotency_key": key,
                        "run_id": result.get("run_id"),
                    }
                    st.session_state.pop(RETRY_RESULT_KEY, None)
                    st.session_state[FOLLOWUP_RESET_KEY] = True
                    st.session_state[NOTICE_KEY] = "Message added; the new run is complete."
                    st.rerun()
                except (KeyError, TicketPilotClientError) as error:
                    _show_error(error)
        if retry.button(
            "🔁 Retry last request",
            key="ticketpilot_retry_last",
            help="Simulate a lost response by repeating the last request with the same Idempotency-Key and body.",
            width="stretch",
        ):
            _replay_last_request(client, token)


def _render_progress(ticket: dict[str, Any], events: list[dict[str, Any]]) -> None:
    # Show the latest customer turn: an approval-resume run has no TICKET_TRIAGED event,
    # so everything after the last triage belongs to the same turn.
    triage_runs = [event for event in events if event.get("event_type") == "TICKET_TRIAGED"]
    scope = events
    if triage_runs:
        last_run = triage_runs[-1].get("run_id")
        started = next(
            (index for index, event in enumerate(events) if event.get("run_id") == last_run), 0
        )
        scope = events[started:]
    by_key: dict[str, dict[str, Any]] = {}
    for event in scope:
        key = str(event.get("event_type", ""))
        if key in {"TOOL_SUCCEEDED", "TOOL_FAILED"} and event.get("tool_name"):
            key = f"{key}:{event['tool_name']}"
        by_key[key] = event

    lines: list[str] = []
    triage = by_key.get("TICKET_TRIAGED")
    if triage:
        lines.append(f"✅ **Understand intent** · {_triage_text(triage.get('details') or {})}")
    else:
        lines.append("⬜ **Understand intent**")

    order_ok = by_key.get("TOOL_SUCCEEDED:query_order")
    order_failed = by_key.get("TOOL_FAILED:query_order")
    if order_ok:
        found = (order_ok.get("details") or {}).get("found")
        lines.append(
            f"✅ **Query order** · {'Order found' if found else 'Order not found'}"
            f"{' · ' + ticket['order_reference'] if ticket.get('order_reference') else ''}"
        )
    elif order_failed:
        lines.append("❌ **Query order** · Order service timed out; order status was not confirmed")
    else:
        lines.append("⚪ **Query order** · Not needed or order reference missing")

    policy_ok = by_key.get("TOOL_SUCCEEDED:search_policy")
    policy_failed = by_key.get("TOOL_FAILED:search_policy")
    if policy_ok:
        count = (policy_ok.get("details") or {}).get("evidence_count", 0)
        lines.append(f"✅ **Retrieve policy** · {count} citable passages")
    elif policy_failed:
        lines.append("❌ **Retrieve policy** · Policy retrieval timed out")
    else:
        lines.append("⚪ **Retrieve policy** · Not run in this turn")

    status = str(ticket.get("status", ""))
    if by_key.get("REFUND_EXECUTED"):
        details = by_key["REFUND_EXECUTED"].get("details") or {}
        lines.append(
            f"✅ **Human approval** · Approved and executed mock refund {_format_amount(details.get('amount'))}"
            f"; remaining refundable {_format_amount(details.get('remaining_refundable'))}"
        )
    elif by_key.get("REFUND_REJECTED"):
        lines.append("🚫 **Human approval** · Rejected; no refund executed")
    elif by_key.get("REFUND_EXECUTION_BLOCKED"):
        lines.append("❌ **Human approval** · Approved, but pre-execution revalidation failed; refund blocked")
    elif status == "WAITING_APPROVAL" or by_key.get("REFUND_APPROVAL_REQUESTED"):
        payload = (ticket.get("pending_approval") or {}).get("action_payload") or {}
        lines.append(
            f"⏸️ **Human approval** · Waiting for approval {_format_amount(payload.get('amount'), payload.get('currency'))}"
        )
    else:
        lines.append("⚪ **Human approval** · Read-only request requires no approval")

    result = ticket.get("processing_result")
    if result in RESULT_LABELS:
        icon = STATUS_ICONS.get(status, "•")
        lines.append(f"{icon} **Result** · {RESULT_LABELS[result][1]}")
    else:
        lines.append(f"⬜ **Result** · {STATUS_LABELS.get(status, status or '-')}")

    st.markdown("**Processing progress**")
    st.markdown("\n".join(f"{line}  " for line in lines))


def _render_order(ticket: dict[str, Any]) -> None:
    order = ticket.get("order")
    st.markdown("**Order (masked)**")
    if not isinstance(order, dict):
        st.caption("This ticket is not linked to an order.")
        return
    currency = order.get("currency") or ""
    left, right = st.columns(2)
    left.metric(f"Paid ({currency})", _format_amount(order.get("paid_amount")))
    right.metric(f"Currently refundable ({currency})", _format_amount(order.get("refundable_amount")))
    payment = str(order.get("payment_status", ""))
    fulfillment = str(order.get("fulfillment_status", ""))
    st.caption(
        f"`{order.get('order_reference', '-')}` · {PAYMENT_LABELS.get(payment, payment)} · "
        f"{FULFILLMENT_LABELS.get(fulfillment, fulfillment)}"
        + (f" · {order['carrier']}" if order.get("carrier") else "")
        + (
            f" · Tracking `{order['tracking_number_masked']}`"
            if order.get("tracking_number_masked")
            else ""
        )
    )
    if order.get("estimated_delivery_at"):
        st.caption(f"Estimated delivery {str(order['estimated_delivery_at'])[:10]} (estimate, not a guarantee)")


def _render_approval(
    client: TicketPilotClient,
    identity: dict[str, Any],
    ticket: dict[str, Any],
    events: list[dict[str, Any]],
) -> None:
    approval = ticket.get("pending_approval")
    if not isinstance(approval, dict):
        executed = [
            event
            for event in events
            if event.get("event_type")
            in {"REFUND_EXECUTED", "REFUND_REJECTED", "REFUND_EXECUTION_BLOCKED"}
        ]
        if executed:
            last = executed[-1]
            details = last.get("details") or {}
            st.markdown("**Most recent refund action**")
            if last.get("event_type") == "REFUND_EXECUTED":
                st.success(
                    f"Mock refund executed {_format_amount(details.get('amount'))}; "
                    f"remaining refundable {_format_amount(details.get('remaining_refundable'))}. "
                    "The same action will not execute twice."
                )
            elif last.get("event_type") == "REFUND_REJECTED":
                st.info("The refund was rejected by a human approver; the order balance did not change.")
            else:
                st.error("Approved, but order facts changed during pre-execution revalidation; the refund was blocked.")
        return

    payload = approval.get("action_payload") or {}
    st.markdown("**Refund action awaiting approval**")
    with st.container(border=True):
        currency = payload.get("currency") or ""
        amount_col, balance_col = st.columns(2)
        amount_col.metric(f"Requested amount ({currency})", _format_amount(payload.get("amount")))
        order = ticket.get("order") or {}
        balance_col.metric(
            f"Currently refundable ({currency})", _format_amount(order.get("refundable_amount"))
        )
        st.caption(
            f"Order `{payload.get('order_reference', '-')}` · action `{_short(payload.get('action_id'))}` · "
            f"approval `{_short(approval.get('id'))}` · requested {_format_time(approval.get('requested_at'))}"
        )
        role = identity.get("role")
        if role in {"CUSTOMER", "STAFF"}:
            st.info(
                f"The current identity is {ROLE_LABELS.get(role, role)} and cannot approve."
                " Switch to the Approver identity in the sidebar to approve or reject."
            )
            return
        reason = st.text_input(
            "Approval reason",
            value="Human review: amount is within refundable balance and order status allows a refund",
            key="ticketpilot_approval_reason",
        )
        approve, reject = st.columns(2)
        decision = None
        if approve.button(
            "Approve and resume", key="ticketpilot_approve", type="primary", width="stretch"
        ):
            decision = "APPROVE"
        if reject.button("Reject", key="ticketpilot_reject", width="stretch"):
            decision = "REJECT"
        if decision is None:
            return
        if not reason:
            st.error("An approval reason is required.")
            return
        try:
            with st.spinner("Saving the approval decision and resuming from the LangGraph checkpoint..."):
                result = client.decide_approval(
                    identity["token"], str(approval["id"]), decision=decision, reason=reason
                )
                ticket_id = _remember_run_result(result) or str(ticket.get("id", ""))
                _sync_ticket(client, identity["token"], ticket_id)
            st.session_state[NOTICE_KEY] = (
                "Approval submitted; workflow resumed and executed."
                if decision == "APPROVE"
                else "Approval rejected; workflow resumed and closed the refund action."
            )
            st.rerun()
        except (KeyError, TicketPilotClientError) as error:
            _show_error(error)


def _event_summary(event: dict[str, Any]) -> str:
    details = event.get("details") or {}
    event_type = str(event.get("event_type", ""))
    tool = TOOL_LABELS.get(str(event.get("tool_name", "")), event.get("tool_name"))
    if event_type == "TICKET_TRIAGED":
        return _triage_text(details)
    if event_type in {"TOOL_SUCCEEDED", "TOOL_FAILED"}:
        parts = [str(tool)] if tool else []
        if "found" in details:
            parts.append("Order found" if details.get("found") else "Order not found")
        if "evidence_count" in details:
            parts.append(f"{details['evidence_count']} passages")
        if details.get("error_code"):
            parts.append(str(details["error_code"]))
        if details.get("duration_ms") is not None:
            parts.append(f"{details['duration_ms']} ms")
        return " · ".join(parts)
    if event_type in {"REFUND_APPROVAL_REQUESTED", "REFUND_APPROVAL_REPLAYED"}:
        return (
            f"Amount {_format_amount(details.get('amount'), details.get('currency'))} · "
            f"action `{_short(details.get('action_id'))}`"
        )
    if event_type == "REFUND_EXECUTED":
        return (
            f"Refund {_format_amount(details.get('amount'))} · "
            f"remaining refundable {_format_amount(details.get('remaining_refundable'))}"
        )
    if event_type == "APPROVAL_DECIDED":
        return f"{details.get('decision', '')} · {details.get('reason', '')}"
    if event_type in {"DEPENDENCY_FAILED", "INSUFFICIENT_EVIDENCE"}:
        return str(details.get("error_code", ""))
    if event_type == "TICKET_CREATED":
        return "Order specified" if details.get("order_linked") else "No order specified"
    if event_type == "TICKET_RESOLVED":
        return f"{details.get('citation_count', 0)} policy citations"
    if event_type in {"MESSAGE_ADDED", "RUN_STARTED", "TICKET_INFORMATION_REQUESTED"}:
        return ""
    return " · ".join(f"{key}={value}" for key, value in list(details.items())[:3])


def _render_timeline(events: list[dict[str, Any]]) -> None:
    st.markdown("**Audit timeline**")
    if not events:
        st.caption("No audit events.")
        return
    with st.container(border=True):
        for event in events:
            event_type = str(event.get("event_type", "UNKNOWN"))
            outcome = str(event.get("outcome", ""))
            icon = OUTCOME_ICONS.get(outcome, "•")
            label = EVENT_LABELS.get(event_type, event_type)
            summary = _event_summary(event)
            actor = ACTOR_LABELS.get(str(event.get("actor_type", "")), event.get("actor_type", ""))
            meta = [_format_time(event.get("occurred_at")), str(actor)]
            if event.get("actor_id"):
                meta.append(str(event["actor_id"]))
            if event.get("run_id"):
                meta.append(f"run {_short(event['run_id'])}")
            st.markdown(f"{icon} **{label}** `{event_type}`" + (f" · {summary}" if summary else ""))
            st.caption(" · ".join(item for item in meta if item))
    with st.expander("View raw audit JSON"):
        st.json(events, expanded=False)


def _render_developer_details(ticket: dict[str, Any]) -> None:
    ticket_id = str(ticket.get("id", ""))
    with st.expander("Developer details (IDs and idempotency)"):
        approval = ticket.get("pending_approval") or {}
        payload = approval.get("action_payload") or {}
        last = st.session_state.get(LAST_REQUEST_KEY) or {}
        st.markdown(
            f"- Ticket `{ticket_id}`\n"
            f"- Thread `{ticket.get('thread_id', '-')}`\n"
            f"- Order `{ticket.get('order_reference') or '-'}`\n"
            f"- Runs `{'`, `'.join(_ticket_runs(ticket_id)) or '-'}`\n"
            f"- Approval `{approval.get('id', '-')}` · Action `{payload.get('action_id', '-')}`\n"
            f"- Previous request Idempotency-Key `{last.get('idempotency_key', '-')}`"
        )
        st.caption(
            "Idempotency-Key identifies an HTTP request; run_id identifies an execution; "
            "action_id identifies a business action."
        )


def _render_create_form(
    client: TicketPilotClient, identity: dict[str, Any] | None, expanded: bool
) -> None:
    with st.expander("＋ New ticket", expanded=expanded):
        for key, default in FORM_DEFAULTS.items():
            st.session_state.setdefault(key, default)
        subject = st.text_input("Subject", key="ticketpilot_subject", placeholder="Example: Check order logistics")
        message = st.text_area(
            "Customer message",
            key="ticketpilot_message",
            placeholder="Example: Check the logistics status and estimated delivery for order TP-0009.",
        )
        order_reference = st.text_input(
            "Order reference (optional)",
            key="ticketpilot_order_reference",
            placeholder="TP-0009",
            help="The demo customer customer-demo-01 can access TP-0001, TP-0005, TP-0009, TP-0013, TP-0017, and related orders.",
        )
        st.caption("The create request receives an automatic Idempotency-Key. Use 'Retry last request' to verify idempotency.")
        if st.button("Create and run", key="ticketpilot_create", type="primary"):
            if identity is None:
                st.error("Select an identity in the sidebar first.")
            elif not subject or not message:
                st.error("Subject and customer message are required.")
            else:
                key = f"ui-create-{uuid4()}"
                try:
                    with st.spinner("Creating the ticket and running the Support360 AI workflow..."):
                        result = client.create_ticket(
                            identity["token"],
                            subject=subject,
                            message=message,
                            idempotency_key=key,
                            order_reference=order_reference or None,
                        )
                        ticket_id = _remember_run_result(result)
                        _sync_ticket(client, identity["token"], ticket_id)
                    st.session_state[LAST_REQUEST_KEY] = {
                        "kind": "create",
                        "ticket_id": ticket_id,
                        "payload": {
                            "subject": subject,
                            "message": message,
                            "order_reference": order_reference or None,
                        },
                        "idempotency_key": key,
                        "run_id": result.get("run_id"),
                    }
                    st.session_state.pop(RETRY_RESULT_KEY, None)
                    st.session_state[FORM_RESET_KEY] = True
                    st.session_state[NOTICE_KEY] = "Ticket created and processed."
                    st.rerun()
                except (KeyError, TicketPilotClientError) as error:
                    _show_error(error)


def _apply_pending_state() -> None:
    if st.session_state.pop(FORM_RESET_KEY, False):
        st.session_state.update(FORM_DEFAULTS)
    if st.session_state.pop(FOLLOWUP_RESET_KEY, False):
        st.session_state["ticketpilot_followup_message"] = ""
    prefill = st.session_state.pop(PREFILL_KEY, None)
    if isinstance(prefill, dict):
        st.session_state.update(prefill)


def render_ticketpilot_console(base_url: str) -> None:
    _apply_pending_state()
    st.html(WORKBENCH_CSS)
    client = TicketPilotClient(base_url)
    identity = _render_sidebar(client, base_url)

    st.subheader("🎫 Support360 AI After-Sales Workbench")
    st.caption(
        "The model interprets language; deterministic code, database rules, and human approval "
        "control permissions, state, and side effects. Ticket facts and audit events come from PostgreSQL; "
        "this page calls only the `/v1` business API."
    )
    notice = st.session_state.pop(NOTICE_KEY, None)
    if notice:
        st.success(notice)

    ticket = _current_ticket()
    _render_create_form(client, identity, expanded=ticket is None)
    if ticket is None:
        st.info(
            "Select a demo scenario on the left or fill out a new ticket. After creation, this area shows conversation, processing progress, approvals, and audit events."
        )
        return
    if identity is None:
        st.warning("Select an identity in the sidebar before continuing with the current ticket.")
        return

    ticket_id = str(ticket.get("id", ""))
    events = _merged_events(ticket_id)
    _render_header(ticket)
    _render_retry_result()
    chat_col, context_col = st.columns([7, 5], gap="large")
    with chat_col:
        st.markdown("**Conversation**")
        _render_conversation(ticket)
        st.divider()
        _render_followup(client, identity, ticket)
    with context_col:
        with st.container(border=True):
            _render_progress(ticket, events)
        with st.container(border=True):
            _render_order(ticket)
        _render_approval(client, identity, ticket, events)
        _render_timeline(events)
        _render_developer_details(ticket)
