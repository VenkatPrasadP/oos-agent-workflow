from oos_agents.config import Settings
from oos_agents.maf.agents import _openai_client_kwargs


def test_foundry_v1_responses_endpoint_uses_base_url_without_api_version():
    kwargs = _openai_client_kwargs(
        Settings(
            azure_openai_endpoint=(
                "https://example.services.ai.azure.com/api/projects/proj/openai/v1/responses"
            ),
            azure_openai_api_key="test-key",
            azure_openai_chat_deployment="gpt-4o-mini",
        )
    )

    assert kwargs["base_url"] == "https://example.services.ai.azure.com/api/projects/proj/openai/v1"
    assert "azure_endpoint" not in kwargs
    assert "api_version" not in kwargs


def test_classic_azure_openai_endpoint_uses_azure_endpoint_and_api_version():
    kwargs = _openai_client_kwargs(
        Settings(
            azure_openai_endpoint="https://example.openai.azure.com",
            azure_openai_api_key="test-key",
            azure_openai_api_version="2024-10-21",
            azure_openai_chat_deployment="gpt-4o-mini",
        )
    )

    assert kwargs["azure_endpoint"] == "https://example.openai.azure.com"
    assert kwargs["api_version"] == "2024-10-21"
    assert "base_url" not in kwargs
