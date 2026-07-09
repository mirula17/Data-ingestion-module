from datetime import datetime
from typing import List, Optional, Any, Dict
from pydantic import BaseModel, Field, field_validator
from app.schemas.comment import CommentCreate, CommentResponse
from app.schemas.user import UserCreate, UserResponse
from app.schemas.attachment import AttachmentCreate, AttachmentResponse
from app.schemas.label import LabelCreate, LabelResponse
from app.schemas.component import ComponentCreate, ComponentResponse
from app.schemas.history import TicketHistoryCreate, TicketHistoryResponse
from app.schemas.raw_data import TicketRawDataCreate, TicketRawDataResponse

class TicketBase(BaseModel):
    id: str
    key: str
    summary: str
    description: Optional[str] = ""
    status_name: str
    status_category: str
    priority_name: Optional[str] = "Medium"
    reporter_id: Optional[str] = None
    reporter_name: Optional[str] = "Unknown"
    reporter_email: Optional[str] = None
    created_at: datetime
    updated_at: datetime

class TicketCreate(TicketBase):
    raw_json: Optional[Dict[str, Any]] = None
    comments: List[CommentCreate] = []
    users: List[UserCreate] = []
    attachments: List[AttachmentCreate] = []
    labels: List[LabelCreate] = []
    components: List[ComponentCreate] = []
    history: List[TicketHistoryCreate] = []
    raw_data: Optional[TicketRawDataCreate] = None

    @field_validator("priority_name")
    @classmethod
    def clean_priority(cls, v: Optional[str]) -> str:
        if not v:
            return "Medium"
        
        # Normalize priority values into a standard set
        v_clean = v.strip().lower()
        if v_clean in ["highest", "critical", "blocker", "p0"]:
            return "Highest"
        elif v_clean in ["high", "major", "p1"]:
            return "High"
        elif v_clean in ["medium", "normal", "p2", "default"]:
            return "Medium"
        elif v_clean in ["low", "minor", "p3"]:
            return "Low"
        elif v_clean in ["lowest", "trivial", "p4"]:
            return "Lowest"
        
        return v.strip().capitalize()

class TicketResponse(TicketBase):
    synced_at: datetime
    comments: List[CommentResponse] = []
    attachments: List[AttachmentResponse] = []
    labels: List[LabelResponse] = []
    components: List[ComponentResponse] = []
    history: List[TicketHistoryResponse] = []
    raw_data: Optional[TicketRawDataResponse] = None
    reporter: Optional[UserResponse] = None

    model_config = {
        "from_attributes": True
    }


class JiraRawParser:
    """
    Parser to transform raw Jira API issues (v2) into validated Pydantic models.
    """
    @staticmethod
    def parse_raw_issue(issue_data: Dict[str, Any]) -> TicketCreate:
        try:
            issue_id = issue_data.get("id")
            key = issue_data.get("key")
            fields = issue_data.get("fields") or {}
            
            if not issue_id or not key or not fields:
                raise ValueError("Missing essential Jira issue wrapper fields (id, key, or fields)")
            
            summary = fields.get("summary")
            status = fields.get("status") or {}
            status_name = status.get("name")
            status_category = (status.get("statusCategory") or {}).get("name")
            created_str = fields.get("created")
            updated_str = fields.get("updated")
            
            # Validation of required fields
            if not summary:
                raise ValueError("Summary is required")
            if not status_name:
                raise ValueError("Status Name is required")
            if not status_category:
                raise ValueError("Status Category Name is required")
            if not created_str:
                raise ValueError("Created time is required")
            if not updated_str:
                raise ValueError("Updated time is required")

            # Parse datetime fields safely
            def parse_jira_datetime(dt_str: str) -> datetime:
                if dt_str.endswith("0000") and "+" in dt_str:
                    # e.g., 2026-07-09T12:00:00.000+0000 -> 2026-07-09T12:00:00.000+00:00
                    idx = dt_str.rfind("+")
                    dt_str = dt_str[:idx+3] + ":" + dt_str[idx+3:]
                elif dt_str.endswith("0000") and "-" in dt_str:
                    # handle negative offsets if any
                    idx = dt_str.rfind("-")
                    dt_str = dt_str[:idx+3] + ":" + dt_str[idx+3:]
                
                try:
                    return datetime.fromisoformat(dt_str.replace("Z", "+00:00"))
                except ValueError:
                    # Fallback to parsing subset of string
                    # e.g., 2026-07-09T12:00:00
                    try:
                        return datetime.strptime(dt_str[:19], "%Y-%m-%dT%H:%M:%S")
                    except ValueError as ve:
                        raise ValueError(f"Failed to parse datetime '{dt_str}': {str(ve)}")

            created_at = parse_jira_datetime(created_str)
            updated_at = parse_jira_datetime(updated_str)
            
            description = fields.get("description") or ""
            
            priority = fields.get("priority") or {}
            priority_name = priority.get("name") or "Medium"
            
            # Reporter extraction
            reporter = fields.get("reporter")
            reporter_id = None
            reporter_name = "Unknown"
            reporter_email = None
            if reporter:
                reporter_id = reporter.get("accountId")
                reporter_name = reporter.get("displayName") or "Unknown"
                reporter_email = reporter.get("emailAddress")
                
            # Helper to add user to a unique dict
            users_dict = {}
            def add_user(user_obj):
                if not user_obj:
                    return
                acc_id = user_obj.get("accountId")
                if acc_id:
                    users_dict[acc_id] = UserCreate(
                        id=acc_id,
                        display_name=user_obj.get("displayName") or "Unknown",
                        email_address=user_obj.get("emailAddress"),
                        active=user_obj.get("active")
                    )

            add_user(reporter)

            # Parse comments
            comments_data = fields.get("comment", {}).get("comments", []) or []
            comments = []
            for c in comments_data:
                c_id = c.get("id")
                c_body = c.get("body")
                c_created = c.get("created")
                c_updated = c.get("updated")
                
                if not c_id or not c_body or not c_created or not c_updated:
                    continue  # skip malformed comments
                
                c_author = c.get("author")
                c_author_id = None
                c_author_name = "Unknown"
                c_author_email = None
                if c_author:
                    c_author_id = c_author.get("accountId")
                    c_author_name = c_author.get("displayName") or "Unknown"
                    c_author_email = c_author.get("emailAddress")
                    add_user(c_author)
                
                comments.append(
                    CommentCreate(
                        id=c_id,
                        body=c_body,
                        created_at=parse_jira_datetime(c_created),
                        updated_at=parse_jira_datetime(c_updated),
                        author_id=c_author_id,
                        author_name=c_author_name,
                        author_email=c_author_email
                    )
                )
                
            # Parse attachments
            attachments_data = fields.get("attachment") or []
            attachments = []
            for att in attachments_data:
                att_id = att.get("id")
                filename = att.get("filename")
                size = att.get("size")
                mime_type = att.get("mimeType")
                content_url = att.get("content")
                att_created = att.get("created")
                
                if not att_id or not filename or not content_url or not att_created:
                    continue
                
                att_author = att.get("author")
                att_author_id = None
                if att_author:
                    att_author_id = att_author.get("accountId")
                    add_user(att_author)
                
                attachments.append(
                    AttachmentCreate(
                        id=att_id,
                        filename=filename,
                        author_id=att_author_id,
                        size=size or 0,
                        mime_type=mime_type,
                        content_url=content_url,
                        created_at=parse_jira_datetime(att_created)
                    )
                )
                
            # Parse labels
            labels_data = fields.get("labels") or []
            labels = [LabelCreate(name=label_name) for label_name in labels_data if label_name]
            
            # Parse components
            components_data = fields.get("components") or []
            components = []
            for comp in components_data:
                comp_id = comp.get("id")
                comp_name = comp.get("name")
                if comp_id and comp_name:
                    components.append(ComponentCreate(id=comp_id, name=comp_name))
                    
            # Parse history (changelog)
            changelog = issue_data.get("changelog") or {}
            histories = changelog.get("histories") or []
            history = []
            for hist in histories:
                hist_id = hist.get("id")
                hist_author = hist.get("author")
                hist_author_name = "Unknown"
                if hist_author:
                    hist_author_name = hist_author.get("displayName") or "Unknown"
                    add_user(hist_author)
                    
                hist_created = hist.get("created")
                items = hist.get("items") or []
                for item in items:
                    field_name = item.get("field")
                    from_str = item.get("fromString")
                    to_str = item.get("toString")
                    if field_name and hist_created:
                        history.append(
                            TicketHistoryCreate(
                                history_id=hist_id,
                                author_name=hist_author_name,
                                created_at=parse_jira_datetime(hist_created),
                                field=field_name,
                                from_string=from_str,
                                to_string=to_str
                            )
                        )
                        
            # Parse raw data
            raw_data = TicketRawDataCreate(
                raw_json=issue_data,
                updated_at=updated_at
            )

            return TicketCreate(
                id=issue_id,
                key=key,
                summary=summary,
                description=description,
                status_name=status_name,
                status_category=status_category,
                priority_name=priority_name,
                reporter_id=reporter_id,
                reporter_name=reporter_name,
                reporter_email=reporter_email,
                created_at=created_at,
                updated_at=updated_at,
                raw_json=issue_data,
                comments=comments,
                users=list(users_dict.values()),
                attachments=attachments,
                labels=labels,
                components=components,
                history=history,
                raw_data=raw_data
            )
        except Exception as e:
            raise ValueError(f"Jira API raw issue parsing failed: {str(e)}") from e
