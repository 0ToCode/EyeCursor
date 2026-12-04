"""Request dependencies: access to the agent and the authentication / origin checks."""
from __future__ import annotations

from fastapi import Depends, Request

from ..services.agent import Agent, AgentError


def get_agent(request: Request) -> Agent:
    return request.app.state.agent


def client_key(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def require_auth(request: Request, agent: Agent = Depends(get_agent)) -> Agent:
    origin = request.headers.get("origin")
    if not agent.origins.is_allowed(origin):
        raise AgentError("forbidden_origin", f"The origin {origin!r} is not allowed to use this agent. "
                                             "Restart the agent with --allow-origin <dashboard URL>.", 403)
    key = client_key(request)
    if agent.limiter.blocked(key):
        raise AgentError("rate_limited", "Too many wrong tokens. Wait a minute and try again.", 429)
    scheme, _, token = request.headers.get("authorization", "").partition(" ")
    if scheme.lower() != "bearer" or not agent.auth.verify(token.strip()):
        agent.limiter.failure(key)
        raise AgentError("unauthorized", "Missing or wrong pairing token.", 401)
    agent.limiter.success(key)
    return agent
