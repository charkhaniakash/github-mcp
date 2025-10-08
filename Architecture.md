# 🧭 GitHub Project Management MCP Server - Complete Guide

## 📋 Table of Contents
1. [Prerequisites](#prerequisites)
2. [GitHub Token Setup](#github-token-setup)
3. [Project Setup](#project-setup)
4. [Understanding the Architecture](#understanding-the-architecture)
5. [Code Walkthrough](#code-walkthrough)
6. [Testing Your Server](#testing-your-server)
7. [Connecting to Claude Desktop](#connecting-to-claude-desktop)
8. [Example Use Cases](#example-use-cases)
9. [Troubleshooting](#troubleshooting)

---

## Prerequisites

**Required:**
- Python 3.10 or higher
- GitHub account
- Basic understanding of REST APIs
- Claude Desktop app (for testing)

**Install Python packages:**
```bash
pip install mcp httpx python-dotenv
```

---

## GitHub Token Setup

### Step 1: Generate Personal Access Token

1. Go to GitHub → Settings → Developer settings → Personal access tokens → Tokens (classic)
2. Click "Generate new token (classic)"
3. Name: `MCP Server Token`
4. Select scopes:
   - ✅ `repo` (full control of private repositories)
   - ✅ `public_repo` (access public repositories)
5. Click "Generate token"
6. **Copy the token immediately** (you won't see it again!)

### Step 2: Create .env File

Create a `.env` file in your project root:

```env
GITHUB_TOKEN=ghp_your_token_here
GITHUB_OWNER=your-github-username
GITHUB_REPO=your-repository-name
```

**Example:**
```env
GITHUB_TOKEN=ghp_abcd1234efgh5678ijkl
GITHUB_OWNER=johndoe
GITHUB_REPO=my-awesome-project
```

---

## Project Setup

```bash
# Create project directory
mkdir github-mcp-server
cd github-mcp-server

# Create virtual environment
python -m venv venv

# Activate virtual environment
# On macOS/Linux:
source venv/bin/activate
# On Windows:
venv\Scripts\activate

# Install dependencies
pip install mcp httpx python-dotenv

# Create files
touch github_mcp_server.py
touch .env
touch test_server.py

# Add .env to .gitignore
echo ".env" >> .gitignore
echo "venv/" >> .gitignore
```

---

## Understanding the Architecture

### MCP Server Components

```
┌─────────────────────────────────────────┐
│         Claude Desktop App              │
│  (AI that can use your tools)           │
└────────────┬────────────────────────────┘
             │ MCP Protocol (JSON-RPC)
             │
┌────────────▼────────────────────────────┐
│       Your MCP Server                   │
│  ┌─────────────────────────────────┐   │
│  │   Resources (Read-only data)    │   │
│  │   - List of issues              │   │
│  │   - List of PRs                 │   │
│  └─────────────────────────────────┘   │
│                                         │
│  ┌─────────────────────────────────┐   │
│  │   Tools (Actions)               │   │
│  │   - Create issue                │   │
│  │   - Add comment                 │   │
│  │   - Close/reopen issue          │   │
│  └─────────────────────────────────┘   │
└────────────┬────────────────────────────┘
             │ HTTPS API Calls
             │
┌────────────▼────────────────────────────┐
│         GitHub API                      │
│  (Your repository data)                 │
└─────────────────────────────────────────┘
```

### Key Concepts

**1. Resources** (Read-Only Context)
- Like "files" the AI can read
- Examples: `github://issues/open`, `github://pulls/closed`
- The AI says "show me open issues" → server fetches and formats them

**2. Tools** (Actions)
- Functions the AI can call
- Examples: `create_issue()`, `comment_on_issue()`
- The AI says "create an issue titled X" → server calls GitHub API

**3. Authentication**
- Server uses your GitHub token
- All API calls are authenticated
- Token must have proper scopes

---

## Code Walkthrough

### 1. Configuration & Setup

```python
# Environment variables loaded from .env
GITHUB_TOKEN = os.getenv("GITHUB_TOKEN")
GITHUB_OWNER = os.getenv("GITHUB_OWNER")
GITHUB_REPO = os.getenv("GITHUB_REPO")

# HTTP client with authentication
http_client = httpx.AsyncClient(
    base_url="https://api.github.com",
    headers={
        "Authorization": f"Bearer {GITHUB_TOKEN}",
        "Accept": "application/vnd.github.v3+json"
    }
)
```

**What's happening:**
- Loads credentials securely from `.env`
- Creates an async HTTP client with GitHub API headers
- All requests are authenticated automatically

---

### 2. Resource Definition

```python
@app.list_resources()
async def list_resources() -> List[Resource]:
    return [
        Resource(
            uri="github://issues/open",
            name="Open Issues",
            mimeType="text/plain",
            description="All open issues in the repository"
        ),
        # ... more resources
    ]
```

**What's happening:**
- Defines what "files" are available
- Each resource has a unique URI
- AI can list and choose which to read

---

### 3. Resource Reading

```python
@app.read_resource()
async def read_resource(uri: str) -> str:
    if uri == "github://issues/open":
        issues = await fetch_issues(state="open")
        content = "\n\n---\n\n".join([
            format_issue_as_text(issue) for issue in issues
        ])
        return content
```

**What's happening:**
- When AI requests a resource, this function runs
- Fetches data from GitHub API
- Formats it as readable text
- Returns to AI for analysis

---

### 4. Tool Definition

```python
@app.list_tools()
async def list_tools() -> List[Tool]:
    return [
        Tool(
            name="create_issue",
            description="Create a new GitHub issue",
            inputSchema={
                "type": "object",
                "properties": {
                    "title": {"type": "string"},
                    "body": {"type": "string"}
                },
                "required": ["title", "body"]
            }
        )
    ]
```

**What's happening:**
- Defines available actions
- Specifies required parameters (title, body)
- AI knows what arguments to provide

---

### 5. Tool Execution

```python
@app.call_tool()
async def call_tool(name: str, arguments: Any) -> List[TextContent]:
    if name == "create_issue":
        result = await create_issue(
            title=arguments["title"],
            body=arguments["body"]
        )
        return [TextContent(
            type="text",
            text=f"✅ Issue created!\n\n{format_issue_as_text(result)}"
        )]
```

**What's happening:**
- AI calls tool with arguments
- Server executes GitHub API call
- Returns formatted result to AI

---

## Testing Your Server

### Test Script

Create `test_server.py`:

```python
import asyncio
import os
from dotenv import load_dotenv

load_dotenv()

async def test_github_connection():
    """Test if GitHub credentials work"""
    import httpx
    
    token = os.getenv("GITHUB_TOKEN")
    owner = os.getenv("GITHUB_OWNER")
    repo = os.getenv("GITHUB_REPO")
    
    async with httpx.AsyncClient() as client:
        response = await client.get(
            f"https://api.github.com/repos/{owner}/{repo}",
            headers={"Authorization": f"Bearer {token}"}
        )
        
        if response.status_code == 200:
            print("✅ GitHub connection successful!")
            data = response.json()
            print(f"Repository: {data['full_name']}")
            print(f"Stars: {data['stargazers_count']}")
        else:
            print(f"❌ Error: {response.status_code}")
            print(response.text)

asyncio.run(test_github_connection())
```

**Run test:**
```bash
python test_server.py
```

---

## Connecting to Claude Desktop

### Step 1: Locate Config File

**macOS:**
```bash
~/Library/Application Support/Claude/claude_desktop_config.json
```

**Windows:**
```bash
%APPDATA%/Claude/claude_desktop_config.json
```

### Step 2: Add Server Configuration

Edit `claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "github-project-manager": {
      "command": "/absolute/path/to/venv/bin/python",
      "args": ["/absolute/path/to/github_mcp_server.py"],
      "env": {
        "GITHUB_TOKEN": "ghp_your_token",
        "GITHUB_OWNER": "your-username",
        "GITHUB_REPO": "your-repo"
      }
    }
  }
}
```

**Important:**
- Use **absolute paths** (not `~/` or relative paths)
- On Windows, use forward slashes: `C:/Users/...`
- Or use the venv Python directly

**Finding absolute path:**
```bash
# macOS/Linux
pwd
which python  # while venv is activated

# Windows
cd
where python
```

### Step 3: Restart Claude Desktop

1. Quit Claude Desktop completely
2. Restart the app
3. Look for 🔌 icon in the corner
4. Click it to see "github-project-manager"

---

## Example Use Cases

### 1. **Summarize Open Issues**

**User:** "Summarize all open issues in the repository"

**What Claude does:**
1. Reads `github://issues/open` resource
2. Analyzes the content
3. Provides summary

**Example output:**
```
You have 12 open issues:

High Priority:
- Issue #45: Login page broken on mobile (bug, frontend)
- Issue #42: Database migration fails (bug, backend)

Feature Requests:
- Issue #40: Add dark mode (enhancement, frontend)
- Issue #38: Export data to CSV (enhancement)

Documentation:
- Issue #35: Update API docs (documentation)
```

---

### 2. **Create Issue from Conversation**

**User:** "The login button on mobile Safari doesn't work. It appears but nothing happens when clicked. Can you create an issue for this?"

**What Claude does:**
1. Calls `create_issue` tool
2. Generates good title and description
3. Adds relevant labels

**Example:**
```
Tool call: create_issue
{
  "title": "Login button unresponsive on mobile Safari",
  "body": "## Description\n\nThe login button on mobile Safari appears correctly but does not respond to click events.\n\n## Browser\n- Mobile Safari\n\n## Expected Behavior\n- Button should trigger login process\n\n## Actual Behavior\n- No response on click",
  "labels": ["bug", "mobile", "frontend"]
}
```

---

### 3. **Filter by Labels**

**User:** "Show me all frontend bugs"

**What Claude does:**
1. Calls `search_issues` tool with labels="bug,frontend"
2. Returns filtered results

---

### 4. **Manage Issue Lifecycle**

**User:** "Issue #23 is fixed. Close it and add a comment saying 'Fixed in v2.1.0'"

**What Claude does:**
1. Calls `comment_on_issue(23, "Fixed in v2.1.0")`
2. Calls `close_issue(23)`

---

## Troubleshooting

### Problem: "Missing required environment variables"

**Solution:**
```bash
# Check .env file exists
cat .env

# Verify variables are set
python -c "from dotenv import load_dotenv; import os; load_dotenv(); print(os.getenv('GITHUB_TOKEN'))"
```

---

### Problem: "401 Unauthorized" from GitHub

**Causes:**
1. Invalid token
2. Token doesn't have required scopes
3. Token expired

**Solution:**
1. Generate new token with `repo` scope
2. Update `.env` file
3. Restart server

---

### Problem: Claude can't see the server

**Checklist:**
- [ ] Used absolute paths in config
- [ ] Paths have no spaces (or properly quoted)
- [ ] Python path points to venv Python
- [ ] Restarted Claude Desktop
- [ ] Config JSON is valid (use JSONLint)

---

### Problem: "httpx.ConnectError"

**Solution:**
```bash
# Test network connection
ping api.github.com

# Test with curl
curl -H "Authorization: Bearer YOUR_TOKEN" https://api.github.com/user
```

---

## Advanced Enhancements

### 1. Add Rate Limit Handling

```python
async def fetch_with_retry(url: str, max_retries: int = 3):
    for attempt in range(max_retries):
        try:
            response = await http_client.get(url)
            
            # Check rate limit
            if response.status_code == 403: