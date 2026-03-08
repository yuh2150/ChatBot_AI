"""This module provides example tools for web scraping and search functionality.

It includes a basic Tavily search function (as an example)

These tools are intended as free examples to get started. For production use,
consider implementing more robust and specialized tools tailored to your needs.
"""

from collections.abc import Callable
from typing import Any, cast

from langchain_tavily import TavilySearch

from app.example_agents.react_agent_python.src.react_agent.configuration import (
    Configuration,
)


async def search(query: str) -> dict[str, Any] | None:
    """Search for general web results.

    This function performs a search using the Tavily search engine, which is designed
    to provide comprehensive, accurate, and trusted results. It's particularly useful
    for answering questions about current events.
    """
    configuration = Configuration.from_context()
    wrapped = TavilySearch(max_results=configuration.max_search_results)
    return cast("dict[str, Any]", await wrapped.ainvoke({"query": query}))


TOOLS: list[Callable[..., Any]] = [search]
