FROM python:3.12 AS builder

# The installer requires curl (and certificates) to download the release archive
RUN apt-get update && apt-get install -y --no-install-recommends curl ca-certificates

# Set environment variables
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=True \
    PYTHONFAULTHANDLER=1 \
    PORT=8000 \
    N_WORKERS=1 \
    N_JOBS_PER_WORKER=10

# Install system dependencies
RUN apt-get update \
    && apt-get install -y \
    wget \
    curl \
    vim \
    lsb-release \
    gnupg2 \
    && curl -sSL https://install.python-poetry.org | python3 - \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/*

# Add poetry to PATH
ENV PATH="${PATH}:/root/.local/bin"

WORKDIR /on-behalf
# -- Adding local package . --
ADD . /on-behalf/
# -- End of local package . --
# Install project dependencies
RUN poetry config installer.max-workers 10
RUN poetry config virtualenvs.create false \
    && poetry install --no-interaction --no-ansi --only main


ENV LANGGRAPH_HTTP='{"app": "/on-behalf/api/server.py:app"}'
ENV LANGSERVE_GRAPHS='{"agent": "/on-behalf/app/deep_research/reason_graph/graph.py:app", "example_react_agent": "/on-behalf/app/example_agents/react_agent_python/src/react_agent/graph.py:graph", "ai_researcher_agent": "/on-behalf/app/ai_researcher/agent.py:graph"}'

ENTRYPOINT ["uvicorn", "langgraph_api.server:app", "--log-config", "logging.json", "--host", "0.0.0.0", "--port", "8000", "--no-access-log", "--reload"]
