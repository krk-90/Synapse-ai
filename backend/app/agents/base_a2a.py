"""Shared A2A 1.0 server builder and client helper using a2a-sdk."""

import asyncio
from abc import ABC, abstractmethod
import json
import logging
from typing import Any
import uuid

from a2a.client import ClientConfig, create_client
from a2a.server.agent_execution import AgentExecutor, RequestContext
from a2a.server.events import EventQueue
from a2a.server.request_handlers import DefaultRequestHandler
from a2a.server.routes import create_agent_card_routes, create_jsonrpc_routes
from a2a.server.tasks import InMemoryTaskStore, TaskUpdater
from a2a.types import (
    AgentCapabilities,
    AgentCard,
    AgentInterface,
    AgentSkill,
    Message,
    Part,
    Role,
    SendMessageRequest,
    Task,
    TaskState,
    TaskStatus,
)
from a2a.utils import TransportProtocol
from fastapi import FastAPI
from google.protobuf.json_format import MessageToDict, ParseDict
from google.protobuf.struct_pb2 import Value
import httpx

logger = logging.getLogger(__name__)


def dict_to_value(data: dict[str, Any]) -> Value:
    """Convert a JSON-serializable dict into a protobuf Value."""
    return ParseDict(data, Value())


def extract_request_payload(context: RequestContext) -> dict[str, Any]:
    """Extract JSON payload from A2A message parts."""
    if context.message:
        for part in context.message.parts:
            if part.HasField("data"):
                raw = MessageToDict(part.data)
                if isinstance(raw, dict):
                    return raw
            if part.text:
                try:
                    parsed = json.loads(part.text)
                    if isinstance(parsed, dict):
                        return parsed
                except json.JSONDecodeError:
                    pass
    raw_text = context.get_user_input()
    if raw_text:
        try:
            parsed = json.loads(raw_text)
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError:
            return {"text": raw_text}
    return {}


class BaseSynapseExecutor(AgentExecutor, ABC):
    """Base A2A 1.0 AgentExecutor handling task lifecycle and structured artifacts."""

    agent_name: str = "synapse-agent"

    @abstractmethod
    async def run_task(
        self, payload: dict[str, Any], task_id: str, context_id: str
    ) -> dict[str, Any]:
        """Execute domain task and return JSON-serializable result dict."""

    async def execute(self, context: RequestContext, event_queue: EventQueue) -> None:
        if context.current_task is None:
            await event_queue.enqueue_event(
                Task(
                    id=context.task_id,
                    context_id=context.context_id,
                    status=TaskStatus(state=TaskState.TASK_STATE_SUBMITTED),
                    history=[context.message] if context.message else [],
                )
            )

        updater = TaskUpdater(event_queue, context.task_id, context.context_id)
        await updater.start_work()

        try:
            payload = extract_request_payload(context)
            result = await self.run_task(payload, context.task_id, context.context_id)
            await updater.add_artifact(
                [Part(data=dict_to_value(result))],
                name=f"{self.agent_name}-result",
            )
            await updater.complete()
        except Exception as exc:
            logger.exception("Agent %s failed task %s", self.agent_name, context.task_id)
            err_msg = updater.new_agent_message([Part(text=str(exc))])
            await updater.failed(message=err_msg)

    async def cancel(self, context: RequestContext, event_queue: EventQueue) -> None:
        updater = TaskUpdater(event_queue, context.task_id, context.context_id)
        await updater.cancel()


def build_agent_card(
    *,
    name: str,
    description: str,
    agent_url: str,
    skills: list[AgentSkill],
) -> AgentCard:
    """Create an A2A 1.0 compliant AgentCard."""
    normalized_url = agent_url.rstrip("/") + "/"
    return AgentCard(
        name=name,
        description=description,
        version="1.0.0",
        supported_interfaces=[
            AgentInterface(
                url=normalized_url,
                protocol_binding=TransportProtocol.JSONRPC,
                protocol_version="1.0",
            )
        ],
        default_input_modes=["application/json", "text/plain"],
        default_output_modes=["application/json"],
        capabilities=AgentCapabilities(streaming=False, push_notifications=False),
        skills=skills,
    )


def build_agent_subapp(card: AgentCard, executor: AgentExecutor) -> FastAPI:
    """Build a mountable FastAPI sub-application exposing A2A AgentCard and JSON-RPC routes."""
    subapp = FastAPI(title=card.name, version=card.version)
    handler = DefaultRequestHandler(
        agent_executor=executor,
        task_store=InMemoryTaskStore(),
        agent_card=card,
    )
    subapp.routes.extend(create_agent_card_routes(agent_card=card))
    subapp.routes.extend(create_jsonrpc_routes(request_handler=handler, rpc_url="/"))
    return subapp


async def call_a2a_agent(
    agent_base_url: str,
    *,
    context_id: str,
    payload: dict[str, Any],
    timeout_seconds: float = 25.0,
    httpx_client: httpx.AsyncClient | None = None,
) -> tuple[str, str, dict[str, Any]]:
    """Send a structured A2A 1.0 SendMessageRequest and return (task_id, state, data)."""

    async def _execute_call(client_http: httpx.AsyncClient) -> tuple[str, str, dict[str, Any]]:
        a2a_client = await create_client(
            agent_base_url.rstrip("/"),
            client_config=ClientConfig(streaming=False, httpx_client=client_http),
        )
        req = SendMessageRequest(
            message=Message(
                message_id=str(uuid.uuid4()),
                context_id=context_id,
                role=Role.ROLE_USER,
                parts=[Part(data=dict_to_value(payload))],
            )
        )
        task_id = str(uuid.uuid4())
        task_state = "unknown"
        artifact_data: dict[str, Any] = {}
        error_text: str | None = None

        async for event in a2a_client.send_message(req):
            if event.HasField("task"):
                task = event.task
                task_id = task.id or task_id
                task_state = TaskState.Name(task.status.state)
                if task.status.HasField("message"):
                    error_text = " ".join(
                        p.text for p in task.status.message.parts if p.text
                    ).strip()
                for artifact in task.artifacts:
                    for part in artifact.parts:
                        if part.HasField("data"):
                            parsed = MessageToDict(part.data)
                            if isinstance(parsed, dict):
                                artifact_data = parsed
            elif event.HasField("message"):
                for part in event.message.parts:
                    if part.HasField("data"):
                        parsed = MessageToDict(part.data)
                        if isinstance(parsed, dict):
                            artifact_data = parsed

        if task_state == "TASK_STATE_FAILED":
            raise RuntimeError(error_text or f"A2A task {task_id} failed.")
        return task_id, task_state, artifact_data

    async def _run() -> tuple[str, str, dict[str, Any]]:
        if httpx_client is not None:
            return await _execute_call(httpx_client)
        async with httpx.AsyncClient(timeout=timeout_seconds) as owned_client:
            return await _execute_call(owned_client)

    return await asyncio.wait_for(_run(), timeout=timeout_seconds)
