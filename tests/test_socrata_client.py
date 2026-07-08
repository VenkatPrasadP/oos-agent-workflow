import httpx

from oos_agents.services.socrata_client import SocrataOOSClient


def test_socrata_lookup_sends_app_token_and_soql_query():
    captured = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["headers"] = request.headers
        captured["json"] = request.read().decode()
        return httpx.Response(
            200,
            json={
                "data": [
                    {
                        "dot_number": "1438",
                        "legal_name": "AUSTIN URETHANE INC",
                        "dba_name": None,
                        "oos_date": "2022-07-09T00:00:00",
                        "oos_reason": "Unsatisfactory = Unfit",
                        "status": "ACTIVE",
                        "rescind_date": "2022-07-11T00:00:00",
                    }
                ]
            },
        )

    transport = httpx.MockTransport(handler)
    client = SocrataOOSClient(
        endpoint="https://example.test/query.json",
        app_token="token-123",
        client=httpx.Client(transport=transport),
    )

    orders = client.lookup_dot("1438")

    assert orders[0].dot_number == "1438"
    assert captured["headers"]["x-app-token"] == "token-123"
    assert "WHERE dot_number = '1438'" in captured["json"]


def test_recent_oos_query_uses_date_order_without_name_filter():
    captured = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["json"] = request.read().decode()
        return httpx.Response(
            200,
            json={
                "data": [
                    {
                        "dot_number": "2519799",
                        "legal_name": "ANDREWS CARRIERS LIMITED PARTNERSHIP",
                        "dba_name": None,
                        "oos_date": "2026-07-06T00:00:00",
                        "oos_reason": "Denial of Access",
                        "status": "ACTIVE",
                        "rescind_date": None,
                    }
                ]
            },
        )

    client = SocrataOOSClient(
        endpoint="https://example.test/query.json",
        client=httpx.Client(transport=httpx.MockTransport(handler)),
    )

    results = client.search("Find carriers recently put out of service", top_k=8)

    assert results[0].source == "socrata_api_recent"
    assert "ORDER BY oos_date DESC" in captured["json"]
    assert "lower(legal_name)" not in captured["json"]
