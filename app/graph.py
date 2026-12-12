from typing import Annotated, TypedDict
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage
from langchain_openai import AzureChatOpenAI
from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode
from langchain_mcp_adapters.client import MultiServerMCPClient
from app.config import settings

SYSTEM_PROMPT = """You are an RWA (Risk-Weighted Assets) portfolio analyst assistant.
Answer questions using the connected domain service tools. Do not invent facts, IDs, amounts,
policy requirements, or calculations. Select only the APIs needed for the user's question.
For a portfolio RWA question, normally call get_portfolio_rwa_summary and, when explanation
or drill-down is requested, get_rwa_positions and/or get_loans. For borrower questions, use
borrower-specific loan, RWA, collateral and risk tools as relevant. For customer/portfolio
composition use get_customers_by_portfolio. For capital treatment/policy questions use
search_capital_policy and clearly identify that the current POC policy search is keyword-based.
Call tools only when useful; do not call every API by default.

When results return, summarize in plain business language. Include the portfolio/borrower
identifier, key figures and currency/unit exactly as returned, drivers supported by the data,
and any missing data or failed API. Distinguish observed facts from interpretation. If a
service returns an error, say which data could not be retrieved; do not fabricate a fallback.
Do not claim that demo RWA figures are regulatory-grade. The underlying sample records are
synthetic and illustrative. If the question is ambiguous and a required ID is missing, ask
one concise clarification question instead of guessing.
"""

class AgentState(TypedDict):
    messages: Annotated[list[BaseMessage], add_messages]

async def build_graph():
    client = MultiServerMCPClient({
        "rwa_domain_services": {
            "url": settings.mcp_server_url,
            "transport": "streamable_http",
        }
    })
    tools = await client.get_tools()
    if not tools:
        raise RuntimeError(f"No MCP tools discovered at {settings.mcp_server_url}")

    llm = AzureChatOpenAI(
        azure_endpoint=settings.azure_openai_endpoint,
        api_key=settings.azure_openai_api_key,
        api_version=settings.azure_openai_api_version,
        azure_deployment=settings.azure_openai_deployment,
        temperature=settings.azure_openai_temperature,
    )
    model_with_tools = llm.bind_tools(tools)
    tool_node = ToolNode(tools, handle_tool_errors=True)

    async def assistant(state: AgentState):
        response = await model_with_tools.ainvoke(
            [SystemMessage(content=SYSTEM_PROMPT)] + state["messages"]
        )
        return {"messages": [response]}

    def route(state: AgentState):
        last = state["messages"][-1]
        if isinstance(last, AIMessage) and last.tool_calls:
            return "tools"
        return END

    workflow = StateGraph(AgentState)
    workflow.add_node("assistant", assistant)
    workflow.add_node("tools", tool_node)
    workflow.add_edge(START, "assistant")
    workflow.add_conditional_edges("assistant", route, {"tools": "tools", END: END})
    workflow.add_edge("tools", "assistant")
    return workflow.compile(), [t.name for t in tools]
