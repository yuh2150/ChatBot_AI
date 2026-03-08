import asyncio
import json
import traceback
from collections.abc import AsyncGenerator
from typing import TYPE_CHECKING, Any

import uvicorn
from copilotkit import CopilotKitRemoteEndpoint, LangGraphAgent
from copilotkit.integrations.fastapi import add_fastapi_endpoint
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from langgraph.types import Command
from sse_starlette.sse import EventSourceResponse

# Import the agent loader
from api.agent.loader import list_available_agents, load_agent
from api.utils import (
    checkpoint_event,
    custom_event,
    format_state_snapshot,
    interrupt_event,
    message_chunk_event,
    stream_update_event,
)

if TYPE_CHECKING:
    from langchain_core.runnables import RunnableConfig

# Load the default agent
deep_research_agent = load_agent("deep_research")

# Load example agent
react_agent = load_agent("react_agent")
ai_researcher_agent = load_agent("ai_researcher")
# Track active connections
active_connections: dict[str, asyncio.Event] = {}

app = FastAPI(
    title="LangGraph API", description="API for LangGraph interactions", version="0.1.0"
)
sdk = CopilotKitRemoteEndpoint(
    agents=[
        LangGraphAgent(
            name="deep_research",  # the name of your agent defined in langgraph.json
            description="A deep research agent that can be used to research a topic",
            graph=deep_research_agent,  # the graph object from your langgraph import
        ),
        LangGraphAgent(
            name="react_agent",
            description="A react agent that can be used to build a react app",
            graph=react_agent,
        ),
        LangGraphAgent(
            name="ai_researcher",
            description="A ai researcher agent that can be used to research a topic",
            graph=ai_researcher_agent,
        ),
    ],
)
add_fastapi_endpoint(app, sdk, "/copilotkit", use_thread_pool=False)


# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, replace with specific origins
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/agents")
async def list_agents():
    """Endpoint returning a list of available agents."""
    return list_available_agents()


@app.get("/state")
async def state(thread_id: str | None = None, agent: str | None = Query(None)):
    """Endpoint returning current graph state."""
    if not thread_id:
        raise HTTPException(status_code=400, detail="thread_id is required")

    # Load the specified agent if provided
    current_graph = load_agent(agent) if agent else deep_research_agent
    if not current_graph:
        raise HTTPException(status_code=404, detail=f"Agent '{agent}' not found")

    config: RunnableConfig = {"configurable": {"thread_id": thread_id}}

    state = await current_graph.aget_state(config)
    return format_state_snapshot(state)


@app.get("/history")
async def history(thread_id: str | None = None, agent: str | None = Query(None)):
    """Endpoint returning complete state history. Used for restoring graph."""
    if not thread_id:
        raise HTTPException(status_code=400, detail="thread_id is required")

    # Load the specified agent if provided
    current_graph = load_agent(agent) if agent else deep_research_agent
    if not current_graph:
        raise HTTPException(status_code=404, detail=f"Agent '{agent}' not found")

    config: RunnableConfig = {"configurable": {"thread_id": thread_id}}

    records = []
    async for state in current_graph.aget_state_history(config):
        records.append(format_state_snapshot(state))
    return records


@app.post("/agent/stop")
async def stop_agent(request: Request):
    """Endpoint for stopping the running agent."""
    body = await request.json()
    thread_id = body.get("thread_id")
    if not thread_id:
        raise HTTPException(status_code=400, detail="thread_id is required")

    if thread_id in active_connections:
        active_connections[thread_id].set()
        return {"status": "stopped", "thread_id": thread_id}
    raise HTTPException(status_code=404, detail="Thread is not running")


@app.post("/agent")
async def agent(request: Request):
    """Endpoint for running the agent."""
    body = await request.json()

    request_type = body.get("type")
    if not request_type:
        raise HTTPException(status_code=400, detail="type is required")

    thread_id = body.get("thread_id")
    if not thread_id:
        raise HTTPException(status_code=400, detail="thread_id is required")

    # Get the agent name if provided
    agent_name = body.get("agent")

    # Load the specified agent if provided
    current_graph = load_agent(agent_name) if agent_name else deep_research_agent
    if not current_graph:
        raise HTTPException(
            status_code=404, detail=f"Agent '{agent_name or 'default'}' not found"
        )

    stop_event = asyncio.Event()
    active_connections[thread_id] = stop_event

    config: RunnableConfig = {"configurable": {"thread_id": thread_id}}
    initial_graph_state: dict[str, Any] = {}
    input_for_astream: dict | Command | None = None  # input for astream

    # Get initial state or messages from frontend
    initial_state_input = body.get("state", {"messages": []})
    if not isinstance(initial_state_input, dict):
        raise HTTPException(status_code=400, detail="state must be a dictionary")

    if agent_name == "deep_research":
        # --- Prepare state for DeepResearch Agent ---
        print("Preparing state for DeepResearchAgent...")
        # Extract topic from the first message in state['messages']
        first_message_content = ""
        try:
            # Ensure initial_state_input['messages'] is a list and not empty
            if (
                isinstance(initial_state_input.get("messages"), list)
                and initial_state_input["messages"]
            ):
                # Assume the first message's content is the topic
                first_message_content = initial_state_input["messages"][0]["content"]
            else:
                # Try to get topic from other fields in state (alternative)
                first_message_content = initial_state_input.get("topic", "")

        except Exception as e:
            print(f"Warning: Could not extract topic from initial state input: {e}")

        if not first_message_content or not isinstance(first_message_content, str):
            raise HTTPException(
                status_code=400,
                detail="A valid 'topic' string is required for deep_research agent, expected in state.messages[0].content or state.topic",
            )

        # Build the ResearchState needed by DeepResearch Agent (at least topic and depth)
        initial_graph_state = {
            "topic": first_message_content,
            "depth": initial_state_input.get(
                "depth", "advanced"
            ),  # Optional: allow frontend to specify depth
            "messages": [],  # DeepResearch manages its own message history
            "stream_updates": [],  # Initialize stream_updates
            # Initialize other ResearchState fields to None or default values
            "plan": None,
            "research_plan": None,
            "search_results": [],
            "gap_analysis": None,
            "final_synthesis": None,
            "final_report_markdown": None,
        }
        print(
            f"Initial ResearchState: {{'topic': '{initial_graph_state['topic']}', 'depth': '{initial_graph_state['depth']}', ...}}"
        )

        # DeepResearch Agent's astream input is the complete initial state
        if request_type == "run":
            input_for_astream = initial_graph_state
        elif request_type == "resume":
            # DeepResearch Agent might not support or need different resume approach
            print(
                "Warning: 'resume' might not be fully supported for DeepResearchAgent yet."
            )
            # Assume resume Command can be understood by the graph
            input_for_astream = Command(resume=body.get("resume"))
            config["configurable"]["checkpoint_id"] = body.get(
                "resume"
            )  # Resume usually needs checkpoint ID
        else:  # Fork, Replay typically only need config
            config_from_request = body.get("config")
            if not config_from_request:
                raise HTTPException(
                    status_code=400, detail="config is required for fork/replay"
                )
            config = config_from_request  # Use complete config provided in the request
            input_for_astream = None

    else:  # For Supervisor or other Agents (assume using PlanningAgentState)
        print("Preparing state for Supervisor/Other Agent...")
        # --- Prepare PlanningAgentState ---
        # Ensure messages list contains correct BaseMessage objects (or let BaseAgent preprocess)
        initial_messages = initial_state_input.get("messages", [])

        initial_graph_state = {
            "messages": initial_messages,
            "plan": None,  # Planner node will create it
            "error": None,
            # Add other fields needed by PlanningAgentState and set to None or default values
        }

        # --- Set astream input (logic similar to before) ---
        if request_type == "run":
            # For PlanningAgentState, initial input typically only contains messages
            input_for_astream = {"messages": initial_messages}
        elif request_type == "resume":
            resume_val = body.get("resume")
            if not resume_val:
                raise HTTPException(status_code=400, detail="resume value is required")
            input_for_astream = Command(resume=resume_val)
            # Ensure config includes checkpoint_id for resuming
            if "configurable" not in config:
                config["configurable"] = {}
            config["configurable"]["checkpoint_id"] = resume_val
        elif request_type == "fork":
            config_from_request = body.get("config")
            if not config_from_request:
                raise HTTPException(
                    status_code=400, detail="config is required for fork"
                )
            config = config_from_request  # Fork uses complete config provided
            # Fork typically starts from specified checkpoint, no extra state dict input needed
            input_for_astream = None
        elif request_type == "replay":
            config_from_request = body.get("config")
            if not config_from_request:
                raise HTTPException(
                    status_code=400, detail="config is required for replay"
                )
            config = config_from_request
            input_for_astream = None
        else:
            raise HTTPException(status_code=400, detail="invalid request type")

    # Ensure config always has thread_id (important for all agents)
    if "configurable" not in config:
        config["configurable"] = {}
    config["configurable"]["thread_id"] = thread_id

    # --- State and Input preparation complete ---

    async def generate_events() -> AsyncGenerator[dict, None]:
        try:
            if agent_name == "deep_research" and "recursion_limit" not in config:
                config["recursion_limit"] = 100

            async for chunk in current_graph.astream(
                input_for_astream,  # Use prepared input
                config,  # Use prepared config
                stream_mode=["debug", "messages", "updates", "custom"],
            ):
                if stop_event.is_set():
                    break

                chunk_type, chunk_data = chunk

                if chunk_type == "debug":
                    # type can be checkpoint, task, task_result
                    if isinstance(chunk_data, dict) and "type" in chunk_data:
                        debug_type = chunk_data["type"]
                        if debug_type == "checkpoint":
                            yield checkpoint_event(chunk_data)
                        elif debug_type == "task_result":
                            interrupts = chunk_data["payload"].get("interrupts", [])
                            if interrupts and len(interrupts) > 0:
                                yield interrupt_event(interrupts)
                elif chunk_type == "messages":
                    if (
                        isinstance(chunk_data, list | tuple)
                        and len(chunk_data) > 1
                        and isinstance(chunk_data[1], dict)
                        and "langgraph_node" in chunk_data[1]
                    ):
                        yield message_chunk_event(
                            chunk_data[1]["langgraph_node"], chunk_data[0]
                        )
                    else:
                        print(
                            f"Warning: Unexpected messages chunk_data format: {chunk_data}"
                        )
                        node_name = (
                            chunk_data[1].get("langgraph_node", "unknown")
                            if isinstance(chunk_data, list | tuple)
                            and len(chunk_data) > 1
                            and isinstance(chunk_data[1], dict)
                            else "unknown"
                        )
                        message = (
                            chunk_data[0]
                            if isinstance(chunk_data, list | tuple)
                            and len(chunk_data) > 0
                            else None
                        )
                        if message is not None:
                            yield message_chunk_event(node_name, message)
                elif chunk_type == "custom":
                    if isinstance(chunk_data, dict) and all(
                        k in chunk_data for k in ["id", "type", "status", "title"]
                    ):
                        yield stream_update_event(chunk_data)
                    else:
                        yield custom_event(chunk_data)
                elif chunk_type == "updates":
                    pass

            yield {"event": "end", "data": "{}"}

        except Exception as e:
            print(f"Error during agent execution stream: {e}")
            traceback.print_exc()
            # Send error event to frontend
            yield {
                "event": "error",
                "data": json.dumps({"message": f"Agent execution error: {e}"}),
            }
        finally:
            if thread_id in active_connections:
                del active_connections[thread_id]

    return EventSourceResponse(generate_events())


def main():
    uvicorn.run("api.server:app", host="0.0.0.0", port=8000, reload=True)


if __name__ == "__main__":
    import os
    import sys

    sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
    main()
