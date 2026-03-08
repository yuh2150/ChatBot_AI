# DeepResearch Agent

## Overview

DeepResearch Agent is a complex Agent built on LangGraph that can execute deep research and call external tools. It can automatically execute a complete research process for any topic provided by the user, from searching for information to analyzing data, and finally generating a detailed research report.

Recently, we have also implemented integration with Google's **Agent-to-Agent (A2A) protocol**, allowing the DeepResearch Agent to be discovered and invoked as a standard A2A service, respond to A2A requests, and return structured research results via synchronous or streaming methods.

## Features

### Core Functionality

* **Automated Research Process**: End-to-end process from topic analysis and multi-source search to final report generation
* **Multi-Tool Integration**: Integration with external tools such as Tavily search, Exa academic search, etc.
* **Structured Reporting**: Generates Markdown-formatted research reports with references, sections, and key findings
* **State-Driven**: State-driven design based on LangGraph, supporting complex research process management

### A2A Adapter Features

* **Decoupled Design:** The adapter layer (`DeepResearchTaskManager`) is separated from the DeepResearch core Agent logic, facilitating maintenance and extension
* **A2A Protocol Compatibility:** Implements core methods of the A2A protocol, such as `tasks/send`, `tasks/sendSubscribe`, `tasks/get`, etc.
* **Type Safety:** Strict request/response validation based on Pydantic models
* **Streaming Response:** Real-time research progress and intermediate state updates via Server-Sent Events (SSE)
* **Push Notification Framework:** Includes logic framework for handling and sending push notifications

## Directory Structure

```
.
├── a2a_adapter/                # A2A adapter layer for DeepResearch
│   ├── README.md              # Detailed documentation for the A2A adapter
│   ├── client_example.py      # Client example for testing the A2A adapter
│   ├── deep_research_task_manager.py # Core adapter logic
│   ├── run_server.py          # Script to start the A2A server
│   └── setup.py               # Configuration and assembly of the A2A server
├── main.py                    # Main entry point for DeepResearch Agent
├── output/                    # Output directory for generated research reports
└── reason_graph/              # LangGraph graph and state definitions for DeepResearch
    ├── graph.py               # LangGraph graph definition
    ├── nodes.py               # Graph node implementation
    ├── prompt.py              # Prompt templates
    ├── schemas.py             # Data model definitions
    ├── state.py               # State definitions
    └── tools.py               # Tool implementations
```

## Installation

Ensure all necessary dependencies are installed. A virtual environment is recommended.

1. **Create and activate a virtual environment (using uv):**
   ```bash
   uv venv
   source .venv/bin/activate  # Linux/macOS
   # or .venv\Scripts\activate # Windows
   ```
   *(If not using uv, use `python -m venv .venv`)*

2. **Install dependencies (using uv):**
   ```bash
   uv sync
   ```
   *(If not using uv, use `pip install -r requirements.txt`)*

## Configuration

1. Create a `.env` file in the project **root directory** (if it doesn't exist, you can copy `.env.example` and rename it).
2. Make sure the necessary environment variables are set:
   ```dotenv
   # LLM API configuration (modify according to the LLM you are using)
   OPENAI_API_KEY=sk-...  # If using OpenAI
   # XAI_API_KEY=...      # If using Grok
   # DEEPSEEK_API_KEY=... # If using DeepSeek
   # GROQ_API_KEY=...     # If using Groq

   # Research tool API Keys
   TAVILY_API_KEY=tvly-...
   EXA_API_KEY=...

   # A2A server configuration (if using A2A adapter)
   A2A_HOST=127.0.0.1
   A2A_PORT=8000
   ```

## Usage

### Direct Use of DeepResearch Agent

In the project root directory, run:

```bash
# Run from the project root directory (mentis/)
python -m super_agents.deep_research.main
```

The script will prompt you to enter a research topic. After input, the Agent will begin executing the research process and generate a Markdown-formatted research report in the `output/` directory upon completion.

### Using the A2A Adapter

#### Start the A2A Server

In the project root directory, run:

```bash
python -m super_agents.deep_research.a2a_adapter.run_server
```

The server will start based on the `A2A_HOST` and `A2A_PORT` in the `.env` file, listening on `http://127.0.0.1:8000` by default.

#### Use the Client Example

The project provides a client example specifically for testing the DeepResearch A2A adapter. With the server running, open a **new terminal** and run:

```bash
python -m super_agents.deep_research.a2a_adapter.client_example
```

It will connect to the server, get Agent information, then prompt you to enter a research topic (or use the default Tesla topic), and display research progress and the final report via streaming.

#### Integration in Code (Server-side)

If you want to start this service in other Python code, you can import and use the `setup` module:

```python
# Import the setup function
from super_agents.deep_research.a2a_adapter.setup import setup_a2a_server

# Configure and get the server instance
server = setup_a2a_server(host="127.0.0.1", port=8000)

# Start the server (this is a blocking call)
server.start()
```

## Internal Workflow

DeepResearch Agent executes the following research steps:

1. **Plan Research**: Analyze the topic, generate preliminary search queries and analysis points
2. **Multi-Source Search**: Call web search (Tavily), academic search (Exa), and other tools to get information
3. **(Optional) Perform Analysis**: Conduct preliminary analysis on search results (such as sentiment, SWOT, etc.)
4. **Gap Analysis**: Evaluate existing information, identify knowledge gaps and limitations
5. **(Optional) Gap Filling**: Conduct additional, more targeted searches for knowledge gaps
6. **Final Synthesis**: Integrate all information, distill key findings and uncertainties
7. **Report Generation**: Compile synthesized results and contextual information into a detailed, referenced Markdown research report

## A2A Adapter Architecture

The A2A adapter is primarily completed through collaboration of the following parts:

1. **`deep_research_task_manager.py` (`DeepResearchTaskManager`)**:
   * Core adapter, inheriting from the generic `InMemoryTaskManager`
   * Implements specific logic for handling A2A requests
   * Converts A2A requests to the input format needed by DeepResearch Agent
   * Calls DeepResearch Agent's streaming interface to execute research tasks
   * Handles intermediate states and final results, converting them to A2A protocol format

2. **`setup.py`**:
   * `setup_a2a_server` function: Configures and assembles A2A server components
   * Creates `AgentCard` (describing Agent capabilities)
   * Creates a `DeepResearchTaskManager` instance
   * Creates and returns a configured `A2AServer` instance

3. **`run_server.py`**:
   * Simple entry script, calls functions in `setup.py` to start the server

## A2A Workflow (Streaming Task Example)

1. **Client**: Constructs request, calls `client.send_task_streaming(payload)`
2. **A2AClient**: Sends `tasks/sendSubscribe` JSON-RPC request to server
3. **A2AServer**: Receives request, calls `TaskManager.on_send_task_subscribe`
4. **DeepResearchTaskManager**:
   * Validates request, sets initial task status to `WORKING`
   * Starts background task `_process_research_task(payload)`
   * Sets up SSE queue, returns `dequeue_events_for_sse` async generator
5. **A2AServer**: Sends HTTP 200 OK response to client, with `Content-Type` as `text/event-stream`
6. **Client**: Establishes SSE connection, starts waiting for events
7. **Server (background task)**: Calls `research_app.astream` to execute LangGraph graph
8. **Server (background task)**: For each state update, parses and creates `TaskStatusUpdateEvent`
9. **Server**: Puts events in queue, then sends to client
10. **Client**: Receives events, processes and displays progress updates
11. **Server (background task)**: Research complete, creates final `Artifact` and `COMPLETED` status
12. **Client**: Receives and processes final report and status events

## Integration with Other Systems

Because it implements the standard A2A protocol, the DeepResearch Agent can be easily integrated with:

* Platforms that support A2A, such as Google Assistant
* Other Agents or applications that have implemented A2A clients
* Custom frontend or backend systems that need to call powerful research capabilities

## Troubleshooting

If you encounter issues:

1. **Check the `.env` file:** Ensure all required API keys are correctly configured and valid
2. **Check server logs:** Look for logs at the `ERROR` or `WARNING` level first
3. **Check client logs:** Output from the client script can help determine whether the problem occurs at the request sending stage or response processing stage
4. **Port conflict:** Make sure port 8000 is not being used by other applications
5. **Dependency installation:** Confirm that all dependencies are correctly installed in the activated virtual environment

## Contributing

Contributions to the DeepResearch Agent or A2A adapter are welcome, whether code contributions, issue reports, or improvement suggestions.
