import logging
from typing import Dict, Any, List, Optional
from datetime import datetime
import requests
from requests.auth import HTTPBasicAuth
from requests.adapters import HTTPAdapter
from urllib3.util import Retry

logger = logging.getLogger(__name__)

class JiraClient:
    """
    Client wrapper for the Jira Service Management / Jira Cloud REST API.
    Uses basic auth with Username + API Token.
    """
    def __init__(self, jira_url: str, email: str, api_token: str):
        self.jira_url = jira_url.rstrip("/")
        self.email = email
        self.api_token = api_token
        
        self.session = requests.Session()
        self.session.auth = HTTPBasicAuth(email, api_token)
        self.session.headers.update({
            "Accept": "application/json",
            "Content-Type": "application/json"
        })
        
        # Configure robust retry strategy for production resilience
        retry_strategy = Retry(
            total=3,
            backoff_factor=1.5,  # Wait: 1.5s, 3.0s, 6.0s
            status_forcelist=[429, 500, 502, 503, 504],
            raise_on_status=False
        )
        adapter = HTTPAdapter(max_retries=retry_strategy)
        self.session.mount("https://", adapter)
        self.session.mount("http://", adapter)

    def fetch_issues_page(
        self,
        project_keys: List[str],
        updated_since: Optional[datetime] = None,
        start_at: int = 0,
        max_results: int = 50
    ) -> Dict[str, Any]:
        """
        Queries Jira issues modified in projects since updated_since (inclusive).
        Paginates using start_at and max_results. Returns raw Jira search response.
        """
        if not project_keys:
            raise ValueError("At least one project key must be specified")

        # Format JQL query
        project_clause = ", ".join([f'"{key}"' for key in project_keys])
        jql = f"project in ({project_clause})"
        
        if updated_since:
            # JQL date formatting: 'YYYY-MM-DD HH:MM'
            formatted_date = updated_since.strftime("%Y-%m-%d %H:%M")
            jql += f' AND updated >= "{formatted_date}"'
            
        # Order issues ascending to process oldest updates first (crucial for resume safety)
        jql += " ORDER BY updated ASC"
        
        url = f"{self.jira_url}/rest/api/2/search"
        
        params = {
            "jql": jql,
            "startAt": start_at,
            "maxResults": max_results,
            # Explicitly specify fields to download to reduce payload and response size
            "fields": "key,summary,description,status,priority,reporter,created,updated,comment,attachment,labels,components",
            "expand": "changelog"
        }
        
        logger.info(f"Querying Jira API. JQL: '{jql}', startAt: {start_at}, maxResults: {max_results}")
        
        try:
            # Timeout set to 30 seconds for search query
            response = self.session.get(url, params=params, timeout=30)
            
            if response.status_code == 401:
                logger.error("Jira API Authentication failed. Please check JIRA_EMAIL and JIRA_API_TOKEN.")
                response.raise_for_status()
            elif response.status_code == 403:
                logger.error("Jira API access forbidden. Ensure the user account has access to the specified project keys.")
                response.raise_for_status()
            elif response.status_code == 429:
                logger.error("Jira API rate limits exceeded after retries.")
                response.raise_for_status()
                
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            logger.error(f"Jira API request failed: {str(e)}")
            raise
