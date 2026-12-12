from app.main import ChatRequest

def test_chat_request_accepts_dashboard_payload():
    payload = ChatRequest(message="Summarize RWA", portfolio_id="CORP-001")
    assert payload.message == "Summarize RWA"
    assert payload.portfolio_id == "CORP-001"
