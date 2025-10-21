# Dashboard UI Specification

> **Goal**: Create a polished, modern, Next.js-quality dashboard for Agent Orchestrator observability data

## Overview

The dashboard provides a visual interface for browsing Claude Code sessions across projects. It follows a three-level hierarchy:

```
Projects List → Project Sessions → Session Details
```

**Technology**: Streamlit (current) with goal to achieve Next.js-level polish
**Port**: 7779
**API Backend**: http://localhost:7778/api

---

## Design Philosophy

### Core Principles

1. **Visual Hierarchy**: Clear progression from overview to detail
2. **Information Density**: Show the right amount of data at each level
3. **Consistent Language**: Use same icons, colors, and terminology throughout
4. **Progressive Disclosure**: Summary → Details → Full Transcript
5. **Generous Whitespace**: Let content breathe, avoid cramped layouts
6. **Modern Aesthetics**: Clean cards, subtle shadows, smooth interactions

### Navigation Pattern

- **Breadcrumb navigation**: Clear path back to parent views
- **No sidebar**: Single-page app with query parameter routing
- **Progressive depth**: Each level reveals more detail
- **Persistent context**: Project name carried through views

---

## View 1: Projects List (Homepage)

**Route**: `/` or `?view=projects`

### Layout Mockup

```
╔════════════════════════════════════════════════════════════════════════════╗
║                                                                            ║
║  🤖  Agent Orchestrator                                                   ║
║                                                                            ║
╠════════════════════════════════════════════════════════════════════════════╣
║                                                                            ║
║  Projects                                                                  ║
║  ━━━━━━━━                                                                 ║
║                                                                            ║
║  ┌─────────────────────┐  ┌─────────────────────┐  ┌─────────────────────┐║
║  │                     │  │                     │  │                     │║
║  │  📁 my-dashboard    │  │  📁 backend-api     │  │  📁 mobile-app      │║
║  │                     │  │                     │  │                     │║
║  │  📊 12 · 🕐 2h ago  │  │  📊 8 · 🕐 1d ago   │  │  📊 5 · 🕐 3d ago   │║
║  │                     │  │                     │  │                     │║
║  │  ┌─────────────┐   │  │  ┌─────────────┐   │  │  ┌─────────────┐   │║
║  │  │     View    │   │  │  │     View    │   │  │  │     View    │   │║
║  │  └─────────────┘   │  │  └─────────────┘   │  │  └─────────────┘   │║
║  │                     │  │                     │  │                     │║
║  └─────────────────────┘  └─────────────────────┘  └─────────────────────┘║
║                                                                            ║
║  ┌─────────────────────┐  ┌─────────────────────┐  ┌─────────────────────┐║
║  │                     │  │                     │  │                     │║
║  │  📁 chat-interface  │  │  📁 data-pipeline   │  │  📁 api-gateway     │║
║  │                     │  │                     │  │                     │║
║  │  📊 15 · 🕐 4h ago  │  │  📊 22 · 🕐 12m ago │  │  📊 7 · 🕐 2d ago   │║
║  │                     │  │                     │  │                     │║
║  │  ┌─────────────┐   │  │  ┌─────────────┐   │  │  ┌─────────────┐   │║
║  │  │     View    │   │  │  │     View    │   │  │  │     View    │   │║
║  │  └─────────────┘   │  │  └─────────────┘   │  │  └─────────────┘   │║
║  │                     │  │                     │  │                     │║
║  └─────────────────────┘  └─────────────────────┘  └─────────────────────┘║
║                                                                            ║
║                                                                            ║
║                                                                            ║
║  ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━  ║
║  Agent Orchestrator - Claude Code observability and workflow automation   ║
║                                                                            ║
╚════════════════════════════════════════════════════════════════════════════╝
```

### Components

#### Header
- **Logo**: 🤖 Agent Orchestrator (left-aligned)
- **Styling**: Large, bold title with generous top padding
- **Background**: Dark theme
- **Streamlit theme**: Spotify inspired: https://github.com/streamlit/docs/blob/main/python/concept-source/theming-overview-spotify-inspired/.streamlit/config.toml

#### Projects Grid
- **Layout**: 4-column responsive grid (maximizes density)
- **Card Design**:
  - Dark background (#121212 - near black) with gray borders (#7c7c7c)
  - Compact padding (12px)
  - Minimal rounded corners (0.3rem - Spotify style)
  - Folder icon + project name on same line (inline, bold, 16px white text)
  - Compact metadata (single line with separators):
    - Session count with 📊 icon · Last activity with 🕐 icon
  - Call-to-action button at bottom
    - Full width
    - "View" text (no arrow for compactness)
    - Blue accent (#3B82F6)
    - Hover state: darker blue (#2563EB)

#### Empty State
When no projects exist:
```
╔════════════════════════════════════════════════════════════════════════════╗
║                                                                            ║
║  🤖  Agent Orchestrator                                                   ║
║                                                                            ║
╠════════════════════════════════════════════════════════════════════════════╣
║                                                                            ║
║  Projects                                                                  ║
║  ━━━━━━━━                                                                 ║
║                                                                            ║
║  ┌──────────────────────────────────────────────────────────────────────┐ ║
║  │                                                                       │ ║
║  │                           📂                                          │ ║
║  │                                                                       │ ║
║  │              No projects found yet                                    │ ║
║  │                                                                       │ ║
║  │     Claude Code sessions will appear here automatically              │ ║
║  │     when you start working in projects.                              │ ║
║  │                                                                       │ ║
║  └──────────────────────────────────────────────────────────────────────┘ ║
║                                                                            ║
╚════════════════════════════════════════════════════════════════════════════╝
```

#### Footer
- Thin divider line
- Caption text: "Agent Orchestrator - Claude Code observability and workflow automation"
- Center-aligned, subtle gray color

---

## View 2: Project Sessions

**Route**: `?view=sessions&project_name={name}`

### Layout Mockup

```
╔════════════════════════════════════════════════════════════════════════════╗
║  ← Back                         my-dashboard                               ║
╠════════════════════════════════════════════════════════════════════════════╣
║  ┌──────────────────────────────────────────────────────────────────────┐ ║
║  │  📁 my-dashboard                                                      │ ║
║  │  ┌────────┐  ┌────────┐  ┌────────┐  ┌────────┐                    │ ║
║  │  │   12   │  │ 48m 23s│  │  145K  │  │ Active │                    │ ║
║  │  │Sessions│  │  Time  │  │ Tokens │  │ Status │                    │ ║
║  │  └────────┘  └────────┘  └────────┘  └────────┘                    │ ║
║  └──────────────────────────────────────────────────────────────────────┘ ║
║                                                                            ║
║  Sessions                                                                  ║
║  ━━━━━━━━                                                                 ║
║                                                                            ║
║  ┌─────────────────────────────────┐  ┌─────────────────────────────────┐║
║  │ ✅ d3d90b98 · 2h ago           │  │ ✅ a1b2c3d4 · 1d ago           │║
║  │                                 │  │                                 │║
║  │ Built authentication flow with  │  │ Implemented dark mode toggle    │║
║  │ JWT tokens and refresh          │  │ with theme context and CSS      │║
║  │ mechanism. Added user           │  │ variables. Updated all          │║
║  │ registration endpoint with      │  │ components to support theming.  │║
║  │ validation.                     │  │                                 │║
║  │                                 │  │                                 │║
║  │ 📁6 · ⏱️8m 45s · 🎯42.3K        │  │ 📁8 · ⏱️12m 12s · 🎯67.8K       │║
║  │                                 │  │                                 │║
║  │ ┌─────────────┐                │  │ ┌─────────────┐                │║
║  │ │     View    │                │  │ │     View    │                │║
║  │ └─────────────┘                │  │ └─────────────┘                │║
║  └─────────────────────────────────┘  └─────────────────────────────────┘║
║                                                                            ║
║  ┌─────────────────────────────────┐  ┌─────────────────────────────────┐║
║  │ ⏳ e5f6g7h8 · 3d ago           │  │ ✅ f9g0h1i2 · 4d ago           │║
║  │                                 │  │                                 │║
║  │ Processing...                   │  │ Fixed critical bug in user      │║
║  │                                 │  │ authentication that caused      │║
║  │ 📁 Analyzing transcript...      │  │ session timeouts.               │║
║  │                                 │  │                                 │║
║  │                                 │  │ 📁3 · ⏱️4m 32s · 🎯18.1K        │║
║  │                                 │  │                                 │║
║  │                                 │  │ ┌─────────────┐                │║
║  │                                 │  │ │     View    │                │║
║  │                                 │  │ └─────────────┘                │║
║  └─────────────────────────────────┘  └─────────────────────────────────┘║
║                                                                            ║
║  ┌─────────────────────────────────┐  ┌─────────────────────────────────┐║
║  │ ✅ j3k4l5m6 · 5d ago           │  │ ✅ n7o8p9q0 · 6d ago           │║
║  │                                 │  │                                 │║
║  │ Refactored database queries     │  │ Added comprehensive test suite  │║
║  │ for better performance. Reduced │  │ for API endpoints. Coverage     │║
║  │ query time by 60%.              │  │ improved to 95%.                │║
║  │                                 │  │                                 │║
║  │ 📁12 · ⏱️15m 20s · 🎯89.5K      │  │ 📁8 · ⏱️22m 18s · 🎯102K        │║
║  │                                 │  │                                 │║
║  │ ┌─────────────┐                │  │ ┌─────────────┐                │║
║  │ │     View    │                │  │ │     View    │                │║
║  │ └─────────────┘                │  │ └─────────────┘                │║
║  └─────────────────────────────────┘  └─────────────────────────────────┘║
║                                                                            ║
╚════════════════════════════════════════════════════════════════════════════╝
(footer fixed to bottom of viewport)
Total sessions: 12 · Agent Orchestrator

### Components

#### Navigation Header
- **Back button**: "← Back to Projects" (clickable link, left-aligned)
- **Project name**: Bold, larger text (right of back button)
- **Styling**: Clean spacing, subtle divider below

#### Project Stats Card
- **Layout**: Single full-width card at top
- **Icon**: 📁 + project name
- **Metrics**: 4-column grid
  - Session count
  - Total time (aggregated duration)
  - Total tokens (aggregated)
  - Status (Active/Inactive based on recent activity)
- **Styling**:
  - Dark background (#121212) with gray border (#7c7c7c)
  - Generous padding
  - Each metric in own column with large white numbers + label

#### Session History List
- **Section header**: "Sessions" with divider
- **Layout**: 2-column grid for compactness
- **Card Design**:
  - Status badge (✅ ⏳ 🔄 ❌) + Session ID (truncated 8 chars) + Relative time (all inline with separators)
  - Summary text as caption (full text, smaller font)
  - Single compact metadata row:
    - 📁 File count · ⏱️ Duration · 🎯 Token count (all inline with separators)
  - "View" button (full width, compact)
  - Minimal spacing between cards

#### Status Badges
- **Completed**: ✅ (green)
- **Pending**: ⏳ (yellow/orange)
- **Processing**: 🔄 (blue)
- **Failed**: ❌ (red)

#### Empty State
When no sessions exist:
```
╔════════════════════════════════════════════════════════════════════════════╗
║                                                                            ║
║  ← Back to Projects        my-dashboard                                   ║
║                                                                            ║
╠════════════════════════════════════════════════════════════════════════════╣
║                                                                            ║
║  Session History                                                           ║
║  ━━━━━━━━━━━━━━━                                                          ║
║                                                                            ║
║  ┌──────────────────────────────────────────────────────────────────────┐ ║
║  │                                                                       │ ║
║  │                           📋                                          │ ║
║  │                                                                       │ ║
║  │              No sessions found for this project                       │ ║
║  │                                                                       │ ║
║  └──────────────────────────────────────────────────────────────────────┘ ║
║                                                                            ║
╚════════════════════════════════════════════════════════════════════════════╝
```

---

## View 3: Session Details

**Route**: `?view=session&session_id={id}&project_name={name}`

### Layout Mockup

```
╔════════════════════════════════════════════════════════════════════════════╗
║  ← Back                     Session Details                   ✅ Completed ║
╠════════════════════════════════════════════════════════════════════════════╣
║  ┌──────────────────────────────────────────────────────────────────────┐ ║
║  │  d3d90b98-4f3e-4a7b-8c5d-9e1f2a3b4c5d                                │ ║
║  │  Started: Oct 16 2:34 PM · Duration: 8m 45s                          │ ║
║  └──────────────────────────────────────────────────────────────────────┘ ║
║                                                                            ║
║  📊 Overview                                                               ║
║  ┌─────────┐  ┌─────────┐  ┌─────────┐  ┌─────────┐                    ║
║  │    6    │  │  8m 45s │  │ 42,384  │  │   23    │                    ║
║  │  Files  │  │Duration │  │ Tokens  │  │  Tools  │                    ║
║  └─────────┘  └─────────┘  └─────────┘  └─────────┘                    ║
║                                                                            ║
║  ┌──────────────────────────────────┐  ┌──────────────────────────────┐ ║
║  │  📝 Summary                      │  │  🔧 Tools                    │ ║
║  │  Built auth flow with JWT tokens │  │  Edit  ████████ 12 (52%)    │ ║
║  │  and refresh mechanism. Added    │  │  Bash  █████ 8 (35%)        │ ║
║  │  user registration endpoint with │  │  Write ██ 3 (13%)           │ ║
║  │  validation.                     │  │                              │ ║
║  │                                  │  │  🎯 Tokens                   │ ║
║  │  📁 Files                        │  │  In: 28,945 · Out: 13,439   │ ║
║  │  📄 src/auth/jwt.ts              │  │  Cache: 89,234              │ ║
║  │  📄 src/auth/register.ts         │  │                              │ ║
║  │  📄 src/auth/refresh.ts          │  └──────────────────────────────┘ ║
║  │  📄 src/database/schema.sql      │                                   ║
║  │  📄 src/middleware/auth.ts       │                                   ║
║  │  📄 tests/auth.test.ts           │                                   ║
║  └──────────────────────────────────┘                                   ║
╚════════════════════════════════════════════════════════════════════════════╝
(footer fixed to bottom of viewport)
Agent Orchestrator - Session observability

### Components

#### Navigation Header
- **Single row**: Back button (left) + "Session Details" (center) + Status badge (right)
- **No divider**: Saves vertical space

#### Session Info Card (Compact)
- Full session ID (monospace, caption size)
- Timestamp and duration on same line with separator
- Minimal padding

#### Overview Section
- **Header**: 📊 Overview (inline, no separate section)
- **Metrics Grid**: 4 columns in compact layout
  - Files Modified, Duration, Tokens Used, Tools Used
  - Small numbers and labels for density

#### Two-Column Content Layout
**Left Column (60% width):**
- **Summary Section**: 📝 Summary (inline header)
  - Full summary text as caption (compact)
- **Files Section**: 📁 Files (inline header)
  - Each file on its own line with 📄 icon
  - Monospace font, caption size
  - No diff indicators for simplicity

**Right Column (40% width):**
- **Tools Section**: 🔧 Tools (inline header)
  - Horizontal bar chart (compact)
  - Tool name + bars + count + percentage
  - Caption size
- **Tokens Section**: 🎯 Tokens (inline header)
  - Single line: In: X · Out: Y · Cache: Z
  - No separate cards or progress bars

#### Technical Details Section
- **Removed**: Timestamps and transcript path not displayed to save space
- Available via API if needed for debugging

#### Error Display (when applicable)
When session has errors:
```
║  ⚠️ Error                                                                  ║
║  ━━━━━━━━━                                                                ║
║                                                                            ║
║  ┌──────────────────────────────────────────────────────────────────────┐ ║
║  │  ❌ Transcript processing failed: File not found                     │ ║
║  │                                                                       │ ║
║  │  Retry count: 3                                                       │ ║
║  └──────────────────────────────────────────────────────────────────────┘ ║
```

---

## Design System

### Color Palette (Spotify-Inspired Dark Theme)

**Implementation**: Using Streamlit's native theming system via `.streamlit/config.toml`

**Theme Reference**: Based on [Spotify's dark theme](https://github.com/streamlit/docs/blob/main/python/concept-source/theming-overview-spotify-inspired/.streamlit/config.toml) with blue accent for Agent Orchestrator brand.

**Backgrounds:**
- Primary background: `#2a2a2a` (dark gray - Spotify main background)
- Card/secondary background: `#121212` (near black - Spotify cards)
- Sidebar background: `#121212` (near black)
- Sidebar secondary: `#000000` (pure black)

**Text:**
- Primary text: `#ffffff` (pure white for maximum contrast)
- Link color: `#3B82F6` (blue - matches primary accent)

**Accents:**
- Primary accent: `#3B82F6` (blue - Agent Orchestrator brand color)
- Success: `#10B981` (green)
- Warning: `#F59E0B` (amber)
- Error: `#EF4444` (red)

**Borders:**
- Default border: `#7c7c7c` (medium gray - Spotify borders)
- Sidebar border: `#696969` (dark gray)
- Border radius: `0.3rem` (minimal, sharp edges)

**Chart Colors:**
- `#ffc862` (amber)
- `#2d46b9` (blue)
- `#b49bc8` (purple)

### Typography

**Font Families:**
- Sans-serif: System font stack (Inter, SF Pro, Segoe UI, etc.)
- Monospace: SF Mono, Consolas, Monaco, Courier New

**Sizes:**
- h1 (page title): 32px, bold
- h2 (section header): 24px, bold
- h3 (card title): 20px, semi-bold
- Body: 16px, regular
- Caption: 14px, regular
- Small: 12px, regular

**Line Heights:**
- Headlines: 1.2
- Body text: 1.6
- Captions: 1.4

**Font Weights:**
- Regular: 400
- Semi-bold: 600
- Bold: 700

### Spacing

**Padding:**
- Card padding: 24px
- Section padding: 32px vertical, 24px horizontal
- Button padding: 12px vertical, 24px horizontal
- Tight padding: 8px

**Margins:**
- Section spacing: 32px
- Card spacing: 16px
- Element spacing: 12px
- Tight spacing: 8px

**Container Widths:**
- Max content width: 1280px
- Card max width: 100% (within grid)
- Three-column grid: 33.33% each with 16px gap

### Components

#### Cards
```css
background: #121212 (near black - Spotify secondary)
border: 1px solid #7c7c7c (medium gray - Spotify borders)
border-radius: 0.3rem (minimal sharp edges)
padding: 24px
transition: all 0.2s ease

hover:
  border-color: #3B82F6 (blue accent on hover)
```

#### Buttons
```css
primary:
  background: #3B82F6 (blue accent)
  color: #FFFFFF
  border: none
  border-radius: 0.3rem (full width rounded - Spotify style)
  padding: 12px 24px
  font-weight: 600

  hover:
    background: #2563EB (darker blue)

secondary:
  background: transparent
  color: #3B82F6
  border: 1px solid #3B82F6
  border-radius: 0.3rem
  padding: 12px 24px
  font-weight: 600

  hover:
    background: rgba(59, 130, 246, 0.1)
```

#### Status Badges
```
Completed: ✅ (green background #D1FAE5, text #065F46)
Pending: ⏳ (amber background #FEF3C7, text #92400E)
Processing: 🔄 (blue background #DBEAFE, text #1E40AF)
Failed: ❌ (red background #FEE2E2, text #991B1B)
```

#### Dividers
```css
horizontal:
  border-top: 2px solid #7c7c7c (medium gray - Spotify borders)
  margin: 16px 0

section-header:
  border-bottom: 2px solid #3B82F6 (blue accent)
  padding-bottom: 8px
  margin-bottom: 16px
```

#### Progress Bars
```css
background: rgba(255, 255, 255, 0.1) (subtle white overlay on dark)
fill: #3B82F6 (blue accent)
height: 8px
border-radius: 4px
```

### Icons

**Consistent Icon Usage:**
- 🤖 Application logo
- 📁 Project/folder
- 📊 Statistics/metrics
- 🕐 Time/timestamp
- 📄 File
- 🔧 Tools
- ⏱️ Duration
- 🎯 Tokens/targets
- 📝 Summary/text
- 🔍 Search/details
- ✅ Success/completed
- ⏳ Pending/waiting
- 🔄 Processing/loading
- ❌ Error/failed
- ⚠️ Warning

**Size Guidelines:**
- Large icons (hero): 48px
- Medium icons (cards): 24px
- Small icons (inline): 16px

---

## Responsive Behavior

### Breakpoints
- Desktop: 1024px+
- Tablet: 768px - 1023px
- Mobile: < 768px

### Responsive Grid
- **Desktop**: 3 columns for projects, 4 columns for metrics
- **Tablet**: 2 columns for projects, 2 columns for metrics
- **Mobile**: 1 column for all layouts

### Mobile Adjustments
- Reduce padding on cards (16px instead of 24px)
- Stack metric columns vertically
- Reduce font sizes slightly
- Simplify session cards (remove some metadata)
- Full-width buttons

---

## Loading States

### Skeleton Screens
When loading data, show skeleton placeholders:

```
╔════════════════════════════════════════════════════════════════════════════╗
║                                                                            ║
║  🤖  Agent Orchestrator                                                   ║
║                                                                            ║
╠════════════════════════════════════════════════════════════════════════════╣
║                                                                            ║
║  Projects                                                                  ║
║  ━━━━━━━━                                                                 ║
║                                                                            ║
║  ┌─────────────────────┐  ┌─────────────────────┐  ┌─────────────────────┐║
║  │  ▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓   │  │  ▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓   │  │  ▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓   │║
║  │  ▓▓▓▓▓▓▓▓▓▓▓▓       │  │  ▓▓▓▓▓▓▓▓▓▓▓▓       │  │  ▓▓▓▓▓▓▓▓▓▓▓▓       │║
║  │                     │  │                     │  │                     │║
║  │  ▓▓▓▓▓▓▓▓▓          │  │  ▓▓▓▓▓▓▓▓▓          │  │  ▓▓▓▓▓▓▓▓▓          │║
║  │  ▓▓▓▓▓▓▓▓           │  │  ▓▓▓▓▓▓▓▓           │  │  ▓▓▓▓▓▓▓▓           │║
║  └─────────────────────┘  └─────────────────────┘  └─────────────────────┘║
║                                                                            ║
╚════════════════════════════════════════════════════════════════════════════╝
```

### Loading Indicators
- Spinner for inline loading (small operations)
- Progress bar for longer operations
- Skeleton screens for initial page loads

---

## Error States

### API Connection Error
```
╔════════════════════════════════════════════════════════════════════════════╗
║                                                                            ║
║  🤖  Agent Orchestrator                                                   ║
║                                                                            ║
╠════════════════════════════════════════════════════════════════════════════╣
║                                                                            ║
║  ┌──────────────────────────────────────────────────────────────────────┐ ║
║  │                                                                       │ ║
║  │  ⚠️  Failed to connect to API server                                 │ ║
║  │                                                                       │ ║
║  │  Make sure the server is running:                                    │ ║
║  │  uv run apps/run.py                                                   │ ║
║  │                                                                       │ ║
║  │  ┌───────────┐                                                        │ ║
║  │  │   Retry   │                                                        │ ║
║  │  └───────────┘                                                        │ ║
║  │                                                                       │ ║
║  └──────────────────────────────────────────────────────────────────────┘ ║
║                                                                            ║
╚════════════════════════════════════════════════════════════════════════════╝
```

### 404 Not Found
```
╔════════════════════════════════════════════════════════════════════════════╗
║                                                                            ║
║  ← Back to Projects                                                        ║
║                                                                            ║
╠════════════════════════════════════════════════════════════════════════════╣
║                                                                            ║
║  ┌──────────────────────────────────────────────────────────────────────┐ ║
║  │                                                                       │ ║
║  │  🔍  Session not found                                                │ ║
║  │                                                                       │ ║
║  │  This session may have been deleted or the ID is incorrect.          │ ║
║  │                                                                       │ ║
║  └──────────────────────────────────────────────────────────────────────┘ ║
║                                                                            ║
╚════════════════════════════════════════════════════════════════════════════╝
```

---

## Implementation Notes

### Current Technology Stack
- **Framework**: Streamlit
- **HTTP Client**: httpx
- **API Backend**: http://localhost:7778/api
- **Port**: 7779

### Key Implementation Details
1. **Custom CSS Injection**: Uses `st.markdown()` with unsafe HTML for custom styling
2. **Layout Control**: Uses `st.columns()` and `st.container()` for responsive grid layouts
3. **State Management**: Uses `st.query_params` for single-page routing
4. **Sticky Footer**: Implemented with CSS `position: fixed` and bottom padding on main content
5. **Distinct Page Headers**:
   - Darker background (#1a1a1a) than main content (#2a2a2a)
   - 2px blue accent border at bottom
   - Box shadow for depth
   - Contains navigation (back button) and page title
6. **Compact Design**:
   - Project cards: 4-column grid with inline icons
   - Session cards: 2-column grid with compact metadata
   - Session details: 60/40 two-column layout for optimal information density
7. **Minimized Scrolling**: All sections use compact spacing and inline headers

### Streamlit Limitations
Streamlit's default styling is basic. To achieve the mockup quality:

1. **Custom CSS**: Extensive CSS overrides for spacing, sizing, and styling
2. **Layout Control**: Multiple column layouts for density (4-col, 2-col, 60/40 split)
3. **Component Library**: Custom HTML for progress bars and status badges
4. **Query Params**: Single-page routing without page reloads

### Alternative: Reflex Framework
For better control and Next.js-quality styling:
- **Reflex**: Python framework that compiles to React
- **shadcn/ui**: Component library for polished UI
- **Full CSS control**: TailwindCSS support
- **Better interactivity**: Proper state management, WebSocket support

### Recommended Approach
1. **Phase 1**: Improve current Streamlit with custom CSS
2. **Phase 2**: Evaluate Reflex if Streamlit limitations block progress
3. **Phase 3**: Consider full React/Next.js if Python constraint can be lifted

---

## Accessibility

### WCAG Compliance
- **Color contrast**: Minimum 4.5:1 for text
- **Focus indicators**: Visible keyboard focus on all interactive elements
- **Alt text**: Descriptive labels for icons
- **Semantic HTML**: Proper heading hierarchy

### Keyboard Navigation
- Tab order follows visual flow
- Enter/Space activates buttons
- Escape closes modals/expanders
- Arrow keys for lists (optional)

---

## Performance

### Optimization Targets
- **First Contentful Paint**: < 1.5s
- **Time to Interactive**: < 3s
- **API Response Time**: < 200ms for lists, < 500ms for details

### Data Loading Strategy
- **Pagination**: Limit sessions list to 50 by default
- **Lazy Loading**: Load session details only when clicked
- **Caching**: Cache API responses client-side (short TTL)
- **Optimistic UI**: Show skeleton screens immediately

---

## Future Enhancements

### Phase 3 Additions (Workflows)
- Workflow list view
- Workflow execution form
- Workflow status view with step progress
- Real-time updates via WebSocket

### Phase 4+ (Advanced Features)
- Search across sessions
- Filter by date range, status, files, tools
- Session comparison (side-by-side)
- Export session data (JSON, CSV)
- Dark mode toggle
- User preferences (sessions per page, default view)

---

## Success Criteria

✅ **Visual polish**: Matches or exceeds mockup quality
✅ **Performance**: Fast page loads and transitions
✅ **Usability**: Clear navigation, no dead ends
✅ **Responsive**: Works on desktop, tablet, mobile
✅ **Accessible**: Keyboard navigation, screen reader support
✅ **Maintainable**: Clean code, reusable components
✅ **Scalable**: Handles 1000+ sessions smoothly

---

## Appendix: Example Data

### Sample Project
```json
{
  "project_name": "my-dashboard",
  "project_path": "/Users/user/projects/my-dashboard",
  "total_sessions": 12,
  "last_session": "2025-10-16T14:30:00Z",
  "is_excluded": false
}
```

### Sample Session
```json
{
  "session_id": "d3d90b98-4f3e-4a7b-8c5d-9e1f2a3b4c5d",
  "project_name": "my-dashboard",
  "status": "completed",
  "started_at": "2025-10-16T14:34:00Z",
  "ended_at": "2025-10-16T14:42:45Z",
  "duration_seconds": 525,
  "summary": "Built authentication flow with JWT tokens...",
  "files_modified": [
    "src/auth/jwt.ts",
    "src/auth/register.ts",
    "src/auth/refresh.ts",
    "src/database/schema.sql",
    "src/middleware/auth.ts",
    "tests/auth.test.ts"
  ],
  "tool_calls": {
    "Edit": 12,
    "Write": 3,
    "Bash": 8
  },
  "tokens_input": 28945,
  "tokens_output": 13439,
  "tokens_cache_read": 89234
}
```
