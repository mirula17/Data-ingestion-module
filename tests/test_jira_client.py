from unittest.mock import patch, MagicMock
from datetime import datetime, timezone
import pytest
import requests
from app.core.jira_client import JiraClient

def test_jira_client_init():
    client = JiraClient(
        jira_url="https://myinstance.atlassian.net",
        email="user@test.com",
        api_token="secret-token"
    )
    assert client.jira_url == "https://myinstance.atlassian.net"
    assert client.email == "user@test.com"
    assert client.api_token == "secret-token"
    assert client.session.auth is not None

def test_fetch_issues_page_success():
    client = JiraClient(
        jira_url="https://test.atlassian.net",
        email="test@example.com",
        api_token="token123"
    )
    
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {"issues": [{"id": "1", "key": "PRJ-1"}], "total": 1}
    
    with patch.object(client.session, "get", return_value=mock_response) as mock_get:
        res = client.fetch_issues_page(
            project_keys=["PROJ"],
            updated_since=datetime(2026, 7, 9, 12, 0, tzinfo=timezone.utc),
            start_at=0,
            max_results=50
        )
        
        assert res == {"issues": [{"id": "1", "key": "PRJ-1"}], "total": 1}
        mock_get.assert_called_once()
        
        url_arg = mock_get.call_args[0][0]
        assert url_arg == "https://test.atlassian.net/rest/api/2/search"
        
        params = mock_get.call_args[1]["params"]
        assert params["startAt"] == 0
        assert params["maxResults"] == 50
        assert 'project in ("PROJ")' in params["jql"]
        assert 'updated >= "2026-07-09 12:00"' in params["jql"]
        assert 'ORDER BY updated ASC' in params["jql"]

def test_fetch_issues_page_auth_error():
    client = JiraClient(
        jira_url="https://test.atlassian.net",
        email="test@example.com",
        api_token="wrong"
    )
    
    mock_response = MagicMock()
    mock_response.status_code = 401
    mock_response.raise_for_status.side_effect = requests.exceptions.HTTPError("401 Unauthorized")
    
    with patch.object(client.session, "get", return_value=mock_response):
        with pytest.raises(requests.exceptions.HTTPError):
            client.fetch_issues_page(project_keys=["PROJ"])
