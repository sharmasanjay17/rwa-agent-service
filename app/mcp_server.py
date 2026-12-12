"""MCP façade over the six independent Spring Boot REST services."""
import os
from typing import Any
import httpx
from fastmcp import FastMCP

mcp = FastMCP("RWA Domain Services")

BASE = {
    "loan": os.getenv("LOAN_SERVICE_URL", "http://localhost:8081"),
    "risk": os.getenv("CREDIT_RISK_SERVICE_URL", "http://localhost:8082"),
    "rwa": os.getenv("RWA_SERVICE_URL", "http://localhost:8083"),
    "collateral": os.getenv("COLLATERAL_SERVICE_URL", "http://localhost:8084"),
    "customer": os.getenv("CUSTOMER_SERVICE_URL", "http://localhost:8085"),
    "policy": os.getenv("CAPITAL_POLICY_SERVICE_URL", "http://localhost:8086"),
}
TIMEOUT = float(os.getenv("REQUEST_TIMEOUT_SECONDS", "20"))

async def get_json(service: str, path: str, params: dict | None = None) -> Any:
    url = BASE[service].rstrip("/") + path
    async with httpx.AsyncClient(timeout=TIMEOUT) as client:
        response = await client.get(url, params=params)
        response.raise_for_status()
        return response.json()

@mcp.tool()
async def get_loans() -> Any:
    """Get all loan facilities. Use when the user asks for loan book or facility details."""
    return await get_json("loan", "/api/loans")

@mcp.tool()
async def get_loans_by_borrower(borrower_id: str) -> Any:
    """Get all loan facilities for a borrower ID, such as B-001."""
    return await get_json("loan", f"/api/loans/borrower/{borrower_id}")

@mcp.tool()
async def get_credit_risk_profiles() -> Any:
    """Get all credit-risk profiles. Use to explain risk grades and borrower risk."""
    return await get_json("risk", "/api/credit-risk")

@mcp.tool()
async def get_credit_risk_profile(profile_id: str) -> Any:
    """Get one credit-risk profile by its profile ID."""
    return await get_json("risk", f"/api/credit-risk/{profile_id}")

@mcp.tool()
async def get_rwa_positions() -> Any:
    """Get all RWA positions. Use for position-level RWA analysis."""
    return await get_json("rwa", "/api/rwa/positions")

@mcp.tool()
async def get_portfolio_rwa_summary(portfolio_id: str) -> Any:
    """Get current and previous RWA totals and percentage change for a portfolio."""
    return await get_json("rwa", f"/api/rwa/portfolio/{portfolio_id}/summary")

@mcp.tool()
async def get_rwa_position(borrower_id: str) -> Any:
    """Get the RWA position for a borrower ID."""
    return await get_json("rwa", f"/api/rwa/borrower/{borrower_id}")

@mcp.tool()
async def get_collateral_by_borrower(borrower_id: str) -> Any:
    """Get collateral records for a borrower. Use to discuss collateral coverage."""
    return await get_json("collateral", f"/api/collateral/borrower/{borrower_id}")

@mcp.tool()
async def get_collateral_records() -> Any:
    """Get all collateral records."""
    return await get_json("collateral", "/api/collateral")

@mcp.tool()
async def get_customers_by_portfolio(portfolio_id: str) -> Any:
    """Get customers belonging to a portfolio."""
    return await get_json("customer", f"/api/customers/portfolio/{portfolio_id}")

@mcp.tool()
async def get_customer(customer_id: str) -> Any:
    """Get one customer by customer ID."""
    return await get_json("customer", f"/api/customers/{customer_id}")

@mcp.tool()
async def search_capital_policy(query: str, top_k: int = 5) -> Any:
    """Search capital-policy sections for policy questions. This POC endpoint uses keyword search, not vector RAG."""
    return await get_json("policy", "/api/policies/search", {"q": query, "topK": top_k})

# FastMCP's Streamable HTTP app is exposed for the LangGraph MCP client.
app = mcp.http_app(transport="streamable-http")
