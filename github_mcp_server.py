"""
GitHub Project Management Context Server
A production-ready MCP server for managing GitHub issues and PRs
"""

import os
import asyncio
from datetime import datetime
from typing import Optional, List, Dict, Any
from dotenv import load_dotenv
import httpx

from mcp.server import Server
from mcp.types import (
    Resource,
    Tool,
    TextContent,
    ImageContent,
    EmbeddedResource,
    LoggingLevel
)

# Load environment variables
load_dotenv()

# Configuration
GITHUB_TOKEN = os.getenv("GITHUB_TOKEN")
GITHUB_OWNER = os.getenv("GITHUB_OWNER")
GITHUB_REPO = os.getenv("GITHUB_REPO")

if not all([GITHUB_TOKEN, GITHUB_OWNER, GITHUB_REPO]):
    raise ValueError("Missing required environment variables. Check .env file.")

# API Configuration
GITHUB_API_BASE = "https://api.github.com"
HEADERS = {
    "Authorization": f"Bearer {GITHUB_TOKEN}",
    "Accept": "application/vnd.github.v3+json",
    "X-GitHub-Api-Version": "2022-11-28"
}

# Initialize server
app = Server("github-project-manager")

# HTTP client for making API requests
http_client = httpx.AsyncClient(
    base_url=GITHUB_API_BASE,
    headers=HEADERS,
    timeout=30.0
)


# ============================================================================
# HELPER FUNCTIONS - GitHub API Interactions
# ============================================================================

async def fetch_issues(state: str = "open", labels: Optional[str] = None) -> List[Dict[str, Any]]:
    """
    Fetch issues from GitHub repository
    
    Args:
        state: Issue state (open, closed, all)
        labels: Comma-separated list of label names
    
    Returns:
        List of issue dictionaries
    """
    params = {
        "state": state,
        "per_page": 50,
        "sort": "updated",
        "direction": "desc"
    }
    
    if labels:
        params["labels"] = labels
    
    try:
        response = await http_client.get(
            f"/repos/{GITHUB_OWNER}/{GITHUB_REPO}/issues",
            params=params
        )
        response.raise_for_status()
        
        # Filter out pull requests (GitHub API returns PRs as issues)
        issues = [item for item in response.json() if "pull_request" not in item]
        return issues
        
    except httpx.HTTPError as e:
        raise Exception(f"GitHub API error: {str(e)}")


async def fetch_pull_requests(state: str = "open") -> List[Dict[str, Any]]:
    """
    Fetch pull requests from GitHub repository
    
    Args:
        state: PR state (open, closed, all)
    
    Returns:
        List of PR dictionaries
    """
    params = {
        "state": state,
        "per_page": 50,
        "sort": "updated",
        "direction": "desc"
    }
    
    try:
        response = await http_client.get(
            f"/repos/{GITHUB_OWNER}/{GITHUB_REPO}/pulls",
            params=params
        )
        response.raise_for_status()
        return response.json()
        
    except httpx.HTTPError as e:
        raise Exception(f"GitHub API error: {str(e)}")


async def create_issue(title: str, body: str, labels: Optional[List[str]] = None) -> Dict[str, Any]:
    """
    Create a new GitHub issue
    
    Args:
        title: Issue title
        body: Issue description/body
        labels: Optional list of label names
    
    Returns:
        Created issue dictionary
    """
    payload = {
        "title": title,
        "body": body
    }
    
    if labels:
        payload["labels"] = labels
    
    try:
        response = await http_client.post(
            f"/repos/{GITHUB_OWNER}/{GITHUB_REPO}/issues",
            json=payload
        )
        response.raise_for_status()
        return response.json()
        
    except httpx.HTTPError as e:
        raise Exception(f"Failed to create issue: {str(e)}")


async def add_comment(issue_number: int, comment: str) -> Dict[str, Any]:
    """
    Add a comment to an existing issue
    
    Args:
        issue_number: The issue number
        comment: Comment text
    
    Returns:
        Created comment dictionary
    """
    payload = {"body": comment}
    
    try:
        response = await http_client.post(
            f"/repos/{GITHUB_OWNER}/{GITHUB_REPO}/issues/{issue_number}/comments",
            json=payload
        )
        response.raise_for_status()
        return response.json()
        
    except httpx.HTTPError as e:
        raise Exception(f"Failed to add comment: {str(e)}")


async def update_issue_state(issue_number: int, state: str) -> Dict[str, Any]:
    """
    Update issue state (open/closed)
    
    Args:
        issue_number: The issue number
        state: New state ('open' or 'closed')
    
    Returns:
        Updated issue dictionary
    """
    payload = {"state": state}
    
    try:
        response = await http_client.patch(
            f"/repos/{GITHUB_OWNER}/{GITHUB_REPO}/issues/{issue_number}",
            json=payload
        )
        response.raise_for_status()
        return response.json()
        
    except httpx.HTTPError as e:
        raise Exception(f"Failed to update issue: {str(e)}")


def format_issue_as_text(issue: Dict[str, Any]) -> str:
    """Format issue data as readable text"""
    labels = ", ".join([label["name"] for label in issue.get("labels", [])])
    
    return f"""
# Issue #{issue['number']}: {issue['title']}

**State:** {issue['state']}
**Author:** {issue['user']['login']}
**Created:** {issue['created_at']}
**Updated:** {issue['updated_at']}
**Labels:** {labels or 'None'}
**URL:** {issue['html_url']}

## Description
{issue['body'] or 'No description provided'}

**Comments:** {issue['comments']}
""".strip()


def format_pr_as_text(pr: Dict[str, Any]) -> str:
    """Format pull request data as readable text"""
    return f"""
# PR #{pr['number']}: {pr['title']}

**State:** {pr['state']}
**Author:** {pr['user']['login']}
**Created:** {pr['created_at']}
**Updated:** {pr['updated_at']}
**Base:** {pr['base']['ref']} ← **Head:** {pr['head']['ref']}
**Mergeable:** {pr.get('mergeable', 'Unknown')}
**URL:** {pr['html_url']}

## Description
{pr['body'] or 'No description provided'}

**Comments:** {pr['comments']}
**Commits:** {pr['commits']}
**Changed Files:** {pr['changed_files']}
""".strip()


# ============================================================================
# MCP RESOURCE HANDLERS
# ============================================================================

@app.list_resources()
async def list_resources() -> List[Resource]:
    """
    List all available resources (issues and PRs)
    This is called when the AI wants to see what resources are available
    """
    return [
        Resource(
            uri="github://issues/open",
            name="Open Issues",
            mimeType="text/plain",
            description="All open issues in the repository"
        ),
        Resource(
            uri="github://issues/closed",
            name="Closed Issues",
            mimeType="text/plain",
            description="All closed issues in the repository"
        ),
        Resource(
            uri="github://issues/all",
            name="All Issues",
            mimeType="text/plain",
            description="All issues (open and closed) in the repository"
        ),
        Resource(
            uri="github://pulls/open",
            name="Open Pull Requests",
            mimeType="text/plain",
            description="All open pull requests in the repository"
        ),
        Resource(
            uri="github://pulls/closed",
            name="Closed Pull Requests",
            mimeType="text/plain",
            description="All closed pull requests in the repository"
        ),
        Resource(
            uri="github://repository/info",
            name="Repository Information",
            mimeType="text/plain",
            description=f"Information about {GITHUB_OWNER}/{GITHUB_REPO}"
        )
    ]


@app.read_resource()
async def read_resource(uri: str) -> str:
    """
    Read the content of a specific resource
    This is called when the AI wants to access resource content
    """
    if uri == "github://issues/open":
        issues = await fetch_issues(state="open")
        content = "\n\n---\n\n".join([format_issue_as_text(issue) for issue in issues])
        return content or "No open issues found."
    
    elif uri == "github://issues/closed":
        issues = await fetch_issues(state="closed")
        content = "\n\n---\n\n".join([format_issue_as_text(issue) for issue in issues])
        return content or "No closed issues found."
    
    elif uri == "github://issues/all":
        issues = await fetch_issues(state="all")
        content = "\n\n---\n\n".join([format_issue_as_text(issue) for issue in issues])
        return content or "No issues found."
    
    elif uri == "github://pulls/open":
        prs = await fetch_pull_requests(state="open")
        content = "\n\n---\n\n".join([format_pr_as_text(pr) for pr in prs])
        return content or "No open pull requests found."
    
    elif uri == "github://pulls/closed":
        prs = await fetch_pull_requests(state="closed")
        content = "\n\n---\n\n".join([format_pr_as_text(pr) for pr in prs])
        return content or "No closed pull requests found."
    
    elif uri == "github://repository/info":
        return f"""
Repository: {GITHUB_OWNER}/{GITHUB_REPO}
GitHub URL: https://github.com/{GITHUB_OWNER}/{GITHUB_REPO}

This MCP server provides access to issues and pull requests.
Use the available tools to create issues, add comments, and manage tasks.
""".strip()
    
    else:
        raise ValueError(f"Unknown resource URI: {uri}")


# ============================================================================
# MCP TOOL HANDLERS
# ============================================================================

@app.list_tools()
async def list_tools() -> List[Tool]:
    """
    Define all available tools that the AI can invoke
    """
    return [
        Tool(
            name="create_issue",
            description="Create a new GitHub issue",
            inputSchema={
                "type": "object",
                "properties": {
                    "title": {
                        "type": "string",
                        "description": "Issue title"
                    },
                    "body": {
                        "type": "string",
                        "description": "Issue description/body"
                    },
                    "labels": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Optional list of label names"
                    }
                },
                "required": ["title", "body"]
            }
        ),
        Tool(
            name="comment_on_issue",
            description="Add a comment to an existing issue",
            inputSchema={
                "type": "object",
                "properties": {
                    "issue_number": {
                        "type": "integer",
                        "description": "The issue number"
                    },
                    "comment": {
                        "type": "string",
                        "description": "Comment text"
                    }
                },
                "required": ["issue_number", "comment"]
            }
        ),
        Tool(
            name="close_issue",
            description="Close an open issue",
            inputSchema={
                "type": "object",
                "properties": {
                    "issue_number": {
                        "type": "integer",
                        "description": "The issue number to close"
                    }
                },
                "required": ["issue_number"]
            }
        ),
        Tool(
            name="reopen_issue",
            description="Reopen a closed issue",
            inputSchema={
                "type": "object",
                "properties": {
                    "issue_number": {
                        "type": "integer",
                        "description": "The issue number to reopen"
                    }
                },
                "required": ["issue_number"]
            }
        ),
        Tool(
            name="search_issues",
            description="Search issues by labels",
            inputSchema={
                "type": "object",
                "properties": {
                    "labels": {
                        "type": "string",
                        "description": "Comma-separated list of label names (e.g., 'bug,frontend')"
                    },
                    "state": {
                        "type": "string",
                        "enum": ["open", "closed", "all"],
                        "description": "Issue state to filter by",
                        "default": "open"
                    }
                },
                "required": ["labels"]
            }
        )
    ]


@app.call_tool()
async def call_tool(name: str, arguments: Any) -> List[TextContent]:
    """
    Execute a tool based on its name and arguments
    """
    try:
        if name == "create_issue":
            result = await create_issue(
                title=arguments["title"],
                body=arguments["body"],
                labels=arguments.get("labels")
            )
            return [TextContent(
                type="text",
                text=f"✅ Issue created successfully!\n\n{format_issue_as_text(result)}"
            )]
        
        elif name == "comment_on_issue":
            result = await add_comment(
                issue_number=arguments["issue_number"],
                comment=arguments["comment"]
            )
            return [TextContent(
                type="text",
                text=f"✅ Comment added to issue #{arguments['issue_number']}\n\nComment URL: {result['html_url']}"
            )]
        
        elif name == "close_issue":
            result = await update_issue_state(
                issue_number=arguments["issue_number"],
                state="closed"
            )
            return [TextContent(
                type="text",
                text=f"✅ Issue #{arguments['issue_number']} closed successfully"
            )]
        
        elif name == "reopen_issue":
            result = await update_issue_state(
                issue_number=arguments["issue_number"],
                state="open"
            )
            return [TextContent(
                type="text",
                text=f"✅ Issue #{arguments['issue_number']} reopened successfully"
            )]
        
        elif name == "search_issues":
            issues = await fetch_issues(
                state=arguments.get("state", "open"),
                labels=arguments["labels"]
            )
            if not issues:
                return [TextContent(
                    type="text",
                    text=f"No issues found with labels: {arguments['labels']}"
                )]
            
            content = "\n\n---\n\n".join([format_issue_as_text(issue) for issue in issues])
            return [TextContent(
                type="text",
                text=f"Found {len(issues)} issue(s) with labels '{arguments['labels']}':\n\n{content}"
            )]
        
        else:
            raise ValueError(f"Unknown tool: {name}")
    
    except Exception as e:
        return [TextContent(
            type="text",
            text=f"❌ Error: {str(e)}"
        )]


# ============================================================================
# SERVER STARTUP
# ============================================================================

async def main():
    """Run the MCP server"""
    from mcp.server.stdio import stdio_server
    
    async with stdio_server() as (read_stream, write_stream):
        await app.run(
            read_stream,
            write_stream,
            app.create_initialization_options()
        )


if __name__ == "__main__":
    asyncio.run(main())