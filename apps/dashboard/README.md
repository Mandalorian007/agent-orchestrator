# Dashboard Web UI

Streamlit web interface for visually browsing projects, sessions, and observability data.

## Purpose

Provide a simple, clean web interface for:
- Browsing projects and their session history
- Viewing session details (summary, files, tools, tokens)
- Monitoring Claude Code activity (workflows coming in Phase 3)

## Status

✅ **Phase 2 - Complete (Streamlit Single-Page App)**
- ✅ Projects list view
- ✅ Project sessions view
- ✅ Session detail view
- ✅ No sidebar clutter
- ✅ Proper navigation with query params
- 📋 Workflow views (Phase 3)

## Architecture

**Port**: 7779
**Tech**: Streamlit (Pure Python, no JavaScript required)
**Backend**: REST API on port 7778
**Structure**: Single-page app with conditional views

```
apps/dashboard/
├── app.py                            # Single-page app with routing
└── README.md                         # This file
```

### Navigation Flow

Single-page app with query parameter-based routing:
```
Default (/)
  → View: Projects List

?view=sessions&project_name=<name>
  → View: Project Sessions

?view=session&session_id=<id>&project_name=<name>
  → View: Session Details
```

**No sidebar** - All navigation via buttons that set query params

## Pages

### View: Projects List (Default)
**Route**: `/` or `?view=projects`

**Features**:
- Project cards showing name, session count, last activity
- Relative time formatting ("2 hours ago")
- Click "View Sessions" button → sets `?view=sessions&project_name=<name>`

### View: Project Sessions
**Route**: `?view=sessions&project_name=<name>`

**Features**:
- Session list with ID, timestamp, status, duration
- Summary preview (truncated to 200 chars)
- Status badges (✅ completed, ⏳ pending, 🔄 processing, ❌ failed)
- "Back to Projects" button → clears query params
- Click "View Details" button → sets `?view=session&session_id=<id>`

### View: Session Details
**Route**: `?view=session&session_id=<id>&project_name=<name>`

**Features**:
- Session metadata (project, status, duration, start time)
- Full AI-generated summary
- Files modified (bulleted list)
- Tool usage statistics (metric columns)
- Token consumption (input, output, cache, total)
- Error messages (if session failed)
- Technical details (expandable)
- "Back to Sessions" button → returns to project sessions view

## Data Flow

```
Streamlit Page (Port 7779)
    ↓
HTTP GET to API (Port 7778)
    ↓
ObservabilityDB (SQLite)
    ↓
JSON Response
    ↓
Streamlit renders UI
```

**No state management required** - Each page fetch fresh data on load.

## Usage

### With Service Manager (Recommended)

```bash
uv run apps/run.py
```

Dashboard available at: http://localhost:7779

### Standalone Mode

```bash
cd apps/dashboard
uv run streamlit run app.py --server.port 7779
```

## Implementation Details

### Why Streamlit Single-Page App?

**Migrated from Reflex** → **Streamlit multi-page** → **Streamlit single-page**:
- ✅ **Even simpler**: One file (~350 lines) vs three files (~310 lines)
- ✅ **No sidebar confusion**: Multi-page structure showed inaccessible pages
- ✅ **Better navigation**: Query params work correctly with `st.rerun()`
- ✅ **Clearer code flow**: All routing logic in one place
- ✅ **Better debugging**: All logs visible, clear error messages
- ✅ **More reliable**: No navigation state issues

### Code Size Evolution

| Version | Files | Total Lines |
|---------|-------|-------------|
| Reflex (multi-page) | 1 file | ~750 lines |
| Streamlit (multi-page) | 3 files | ~310 lines |
| **Streamlit (single-page)** | **1 file** | **~350 lines** |

**Final reduction: 53% less code than Reflex**

### Date/Time Formatting

No more Reflex workarounds! Format directly in Python:

```python
# In Streamlit (natural):
if project['last_session']:
    last_session = datetime.fromisoformat(project['last_session'])
    st.text(last_session.strftime("%Y-%m-%d %H:%M"))
else:
    st.text("Never")

# vs Reflex (required pre-formatting in models):
st.text(project.last_session_str)  # Had to populate this in model_post_init
```

### API Client

Each page uses `httpx` to call the backend:

```python
import httpx

API_BASE = "http://localhost:7778/api"

# Fetch projects
response = httpx.get(f"{API_BASE}/projects", timeout=10.0)
projects = response.json()

# Fetch sessions for a project
response = httpx.get(f"{API_BASE}/projects/{name}/sessions")
sessions = response.json()

# Fetch session details
response = httpx.get(f"{API_BASE}/sessions/{id}")
session = response.json()
```

## Dependencies

- `streamlit>=1.31.0` - Web framework
- `httpx>=0.27.0` - HTTP client for API calls

## Future Enhancements (Phase 3)

When workflows are added:
- Workflow execution form
- Real-time workflow monitoring (WebSocket updates)
- Step-by-step progress visualization
- Workflow run history

## Development

### Adding New Views

1. Create a new view function in `app.py`:
   ```python
   def view_my_feature(param: str):
       """Show my feature"""
       st.title("My Feature")
       # Fetch data from API
       # Display with Streamlit components
   ```

2. Add routing in `main()`:
   ```python
   def main():
       view = st.query_params.get("view", "projects")
       if view == "my_feature":
           param = st.query_params.get("param")
           view_my_feature(param)
       elif view == "session":
           # ... existing code
   ```

3. Add navigation buttons:
   ```python
   if st.button("Go to My Feature"):
       st.query_params["view"] = "my_feature"
       st.query_params["param"] = "value"
       st.rerun()
   ```

### Common Streamlit Components

```python
st.title("Title")                    # Page title
st.subheader("Subheader")           # Section header
st.markdown("**Bold** text")         # Markdown formatting
st.metric("Label", "Value")          # Metric display
st.button("Click me")                # Button
st.container(border=True)            # Card-like container
st.columns([3, 1, 1])               # Column layout
st.divider()                         # Horizontal line
st.expander("Show more")             # Collapsible section
```

### Debugging

All output goes to terminal - no hidden logs!

```bash
uv run apps/run.py
# All Streamlit logs visible in console
# Clear error messages on exceptions
```

## Design Principles

1. **No direct database access** - All data via backend API
2. **Stateless** - Each page fetch fresh data (no complex state management)
3. **Simple** - Straightforward Python, minimal abstractions
4. **Fast** - Quick page loads, instant updates
5. **Clear** - Readable code, obvious data flow
6. **Pure Python** - No JavaScript, CSS, or HTML required
