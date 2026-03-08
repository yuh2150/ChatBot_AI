"""
The search node is responsible for searching the internet for information.
"""

import json
from datetime import datetime

from langchain_community.tools import TavilySearchResults
from langchain_core.messages import HumanMessage
from langchain_core.runnables import RunnableConfig

from app.ai_researcher.model import get_model
from app.ai_researcher.state import AgentState


async def search_node(state: AgentState, config: RunnableConfig):
    """
    The search node is responsible for searching the internet for information.
    """
    tavily_tool = TavilySearchResults(
        max_results=10,
        search_depth="advanced",
        include_answer=True,
        include_raw_content=True,
        include_images=True,
    )

    current_step = next(
        (step for step in state["steps"] if step["status"] == "pending"), None
    )

    if current_step is None:
        raise ValueError("No step to search for")

    if current_step["type"] != "search":
        raise ValueError("Current step is not a search step")

    instructions = f"""
This is a step in a series of steps that are being executed to answer the user's query.
These are all of the steps: {json.dumps(state["steps"])}

You are responsible for carrying out the step: {json.dumps(current_step)}

The current date is {datetime.now().strftime("%Y-%m-%d")}.

This is what you need to search for, please come up with a good search query: {current_step["description"]}
"""
    model = get_model(state).bind_tools([tavily_tool], tool_choice=tavily_tool.name)

    response = await model.ainvoke([HumanMessage(content=instructions)], config)
    print("response", response)

    # Ensure there is a tool call and it's the one we expect
    if not response.tool_calls or len(response.tool_calls) == 0:
        print("Error: No tool calls made by the LLM.")
        # Raising an error is clear if this unexpected state occurs.
        raise ValueError(
            "LLM did not produce a tool call as expected despite tool_choice."
        )

    tool_call = response.tool_calls[0]

    if tool_call["name"] != tavily_tool.name:
        print(f"Error: Expected tool {tavily_tool.name}, but got {tool_call['name']}")
        raise ValueError(f"Unexpected tool called: {tool_call['name']}")

    # Extract the query string from the tool call arguments.
    # The TavilySearchResults tool's _arun method expects 'query: str'.
    if "query" not in tool_call["args"]:
        print(f"Error: 'query' not found in tool call arguments: {tool_call['args']}")
        raise ValueError("'query' argument missing in tool call from LLM.")

    query_to_search = tool_call["args"]["query"]

    # Invoke the tool with the extracted query string and the config.
    # The output of tool.ainvoke(query_string) is already a Python object (list)
    tool_output = await tavily_tool.ainvoke(query_to_search, config=config)

    # Updated print statement to reflect the variable name
    print("tool_output", tool_output)

    # The output is already a Python object, no need for json.loads()
    current_step["search_result"] = tool_output
    current_step["updates"] = [*current_step["updates"], "Extracting information..."]

    return state
