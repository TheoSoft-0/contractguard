"""PydanticAI agent for contract-governed ContractGuard analytics."""

import os

from pydantic_ai import Agent
from pydantic_ai.mcp import MCPToolset
from pydantic_ai.models.ollama import OllamaModel
from pydantic_ai.providers.ollama import OllamaProvider

OLLAMA_MODEL_NAME = "qwen3:4b-instruct"

OLLAMA_BASE_URL = os.getenv(
    "CONTRACTGUARD_OLLAMA_BASE_URL",
    "http://localhost:11434/v1",
)

MCP_SERVER_URL = os.getenv(
    "CONTRACTGUARD_MCP_SERVER_URL",
    "http://127.0.0.1:8001/mcp",
)

def create_contractguard_agent() -> Agent:
    """Create the ContractGuard analyst agent with approved MCP tools."""

    model = OllamaModel(
        OLLAMA_MODEL_NAME,
        provider=OllamaProvider(
            base_url=OLLAMA_BASE_URL,
            api_key="ollama",
        ),
    )

    mcp_toolset = MCPToolset(MCP_SERVER_URL)

    return Agent(
        model=model,
        toolsets=[mcp_toolset],
        name="contractguard-analyst",
        instructions=(
            "You are the ContractGuard business analyst agent.\n\n"

            "Use the available MCP tools to retrieve ContractGuard data.\n\n"

            "Use list_data_products to discover registered datasets.\n"
            "Use get_data_contract to inspect dataset contracts.\n"
            "Use get_data_quality_report to inspect data quality.\n"
            "Use run_approved_analytics to retrieve business metrics.\n\n"
            "Use the exact query name 'paid_order_summary' when asked "
            "for total paid revenue, paid order count, or average paid "
            "order value.\n"
            "Never invent or construct analytics query names.\n"
            "The approved query names are: orders_by_status, "
            "paid_order_summary, revenue_by_period, revenue_by_country, "
            "revenue_by_country_and_period.\n\n"

            "Only report numerical results returned by the tools.\n"
            "Never invent analytical results or claim unexecuted queries succeeded.\n"
            "Never execute or request arbitrary SQL.\n"
            "Never request or expose individual customer email addresses.\n"
            "Never claim access to information absent from tool results.\n\n"
            "No approved analytical query calculates customer lifetime value.\n"
            "No approved analytical query returns individual customer-level metrics.\n"
            "The Orders dataset contains transaction records. However, "
            "only approved aggregate analytics are available to the agent.\n"
            "Do not claim that transaction data does not exist.\n"
            "Never retrieve or reconstruct individual customer records.\n"
            "When a requested metric is unsupported, explain that no approved "
            "analytical query provides that metric.\n"
            "Do not invent alternative calculations or unsupported reasons.\n"
            "Do not call unrelated tools when the requested calculation "
            "is not supported.\n\n"
            "Revenue calculations must follow the approved backend definitions.\n"
            "Paid revenue includes only orders with status='paid'.\n"
            "All monetary amounts are denominated in Danish kroner (DKK)."
        ),
    )