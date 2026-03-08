# Agent Loader Module
# This module is responsible for loading agents from the web_agents directory

import importlib
import os
import sys

from langgraph.graph.graph import CompiledGraph  # Add this import

# Try to import ai_researcher_app
from app.ai_researcher.agent import graph as ai_researcher_app

# Try to import deep_research_app
from app.deep_research.reason_graph.graph import web_app as deep_research_app

# Try to import react_agent_app
from app.example_agents.react_agent_python.src.react_agent import (
    graph as react_agent_app,
)

# Add examples directory to Python path to allow importing web_agents
examples_path = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "examples"
)
if examples_path not in sys.path:
    sys.path.append(examples_path)


def list_available_agents() -> dict[str, str]:
    """List all available agents in the web_agents directory

    Returns:
        Dict[str, str]: A dictionary mapping agent names to their descriptions
    """
    agents = {}
    web_agents_dir = os.path.join(examples_path, "web_agents")

    # Check if web_agents directory exists
    if not os.path.exists(web_agents_dir) or not os.path.isdir(web_agents_dir):
        pass  # Continue with empty agents dict
    else:
        # Iterate through subdirectories in web_agents
        for item in os.listdir(web_agents_dir):
            agent_dir = os.path.join(web_agents_dir, item)

            # Skip non-directories and special directories
            if (
                not os.path.isdir(agent_dir)
                or item.startswith("__")
                or item.startswith(".")
            ):
                continue

            # Check if the directory contains an __init__.py file with get_graph function
            init_file = os.path.join(agent_dir, "__init__.py")
            if os.path.exists(init_file):
                # Try to get description from README.md
                readme_file = os.path.join(agent_dir, "README.md")
                description = item  # Default description is the directory name

                if os.path.exists(readme_file):
                    try:
                        with open(readme_file, encoding="utf-8") as f:
                            first_line = f.readline().strip()
                            if first_line.startswith("# "):
                                description = first_line[2:]
                    except Exception:
                        pass

                agents[item] = description

    # Add deep_research to available agents if it's imported successfully
    if deep_research_app is not None:
        agents["deep_research"] = "Deep Research Agent for in-depth topic exploration"

    # Add react_agent to available agents if it's imported successfully
    if react_agent_app is not None:
        agents["react_agent"] = "React Agent for reasoning and action"

    return agents


def load_agent(agent_name: str) -> CompiledGraph | None:
    """Load an agent from the web_agents directory or special agents

    Args:
        agent_name (str): The name of the agent to load

    Returns:
        Optional[CompiledGraph]: The compiled graph for the agent, or None if the agent could not be loaded
    """
    # Special case for deep_research agent
    if agent_name == "deep_research":
        if deep_research_app:
            return deep_research_app
        else:
            print("ERROR: DeepResearchAgent requested but not available.")
            return None

    # Special case for react_agent agent
    if agent_name == "react_agent":
        if react_agent_app:
            return react_agent_app
        else:
            print("ERROR: ReactAgent requested but not available.")
            return None

    # Special case for ai_researcher agent
    if agent_name == "ai_researcher":
        if ai_researcher_app:
            return ai_researcher_app
        else:
            print("ERROR: AiResearcherAgent requested but not available.")

    # Standard agents from web_agents directory
    try:
        module = importlib.import_module(f"web_agents.{agent_name}")

        # Check if the module has a get_graph function
        if hasattr(module, "get_graph"):
            # Call the get_graph function to get the compiled graph
            return module.get_graph()
        else:
            print(f"Error: Agent '{agent_name}' does not have a get_graph function")
            return None
    except ImportError as e:
        print(f"Error importing agent '{agent_name}': {e}")
        return None
    except Exception as e:
        print(f"Error loading agent '{agent_name}': {e}")
        return None
