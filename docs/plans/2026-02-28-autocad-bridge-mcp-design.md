# Design: autocad-bridge-mcp

**Date:** 2026-02-28
**Status:** Approved
**Scope:** Custom MCP server for full AutoCAD 2026 automation via .NET ObjectARX

## Problem

`puran-water/autocad-mcp` provides ~60 operations via File IPC + AutoLISP, but:
- No 3D operations (solids, meshes, surfaces)
- No trim/extend/spline/xref/tables/layouts
- Limited to AutoLISP capabilities (no COM, no .NET API)
- File IPC is slow (100ms-10s per command)
- Fixed command set in LISP dispatcher

We have full AutoCAD 2026 (not LT) with .NET 8.0 ObjectARX support and
89,715 chunks of documentation. We can build something much better.

## Solution

A pure C# MCP server that provides **full access** to AutoCAD 2026 via
.NET ObjectARX API, with a headless fallback via ACadSharp for DWG/DXF
operations without AutoCAD.

## Architecture

### Two-Process Model

```
Claude Code / Kimi / Codex
    | MCP stdio (JSON-RPC)
    v
AutocadBridge.Host (console app, .NET 8)
    | Named Pipe ("autocad-bridge")
    v
AutocadBridge.Plugin (loaded in AutoCAD via NETLOAD)
    | ObjectARX .NET API (direct)
    v
AutoCAD 2026 Database
```

**Why two processes:**
- AutoCAD is a GUI application — cannot do MCP stdio directly
- Named Pipes have ~0.1ms latency (vs 100ms+ for File IPC)
- Clean separation: Host handles MCP protocol, Plugin handles AutoCAD API
- Host can run headless mode via ACadSharp when AutoCAD is not available

### Fallback: Headless Mode

When AutoCAD is not running, the Host uses ACadSharp directly:

```
Claude Code / Kimi / Codex
    | MCP stdio
    v
AutocadBridge.Host (console app)
    | ACadSharp (in-process)
    v
DWG/DXF files on disk
```

## Tech Stack

| Component | Technology | Version |
|-----------|-----------|---------|
| Runtime | .NET 8.0 | 8.0 |
| MCP SDK | ModelContextProtocol (NuGet) | 1.0.0 |
| AutoCAD API | AutoCAD.NET (NuGet) | 25.1.0 |
| Headless DWG | ACadSharp (NuGet) | 3.4.9 |
| IPC | System.IO.Pipes (Named Pipes) | built-in |
| JSON | System.Text.Json | built-in |
| Thread safety | ExecuteInCommandContextAsync | built-in |
| IDE | Visual Studio 2026 Enterprise | 18.0 |
| Build | dotnet CLI / MSBuild | .NET 8 SDK |
| Python | **NOT NEEDED** | — |

## Project Structure

```
autocad-bridge-mcp/
├── autocad-bridge-mcp.sln
├── global.json                          # Pin .NET 8 SDK
├── src/
│   ├── AutocadBridge.Shared/            # Shared contracts (IPC messages)
│   │   ├── Messages/
│   │   │   ├── BridgeRequest.cs         # JSON-serializable request
│   │   │   ├── BridgeResponse.cs        # JSON-serializable response
│   │   │   └── Operations.cs            # Operation name constants
│   │   └── AutocadBridge.Shared.csproj  # net8.0, no deps
│   │
│   ├── AutocadBridge.Host/              # MCP server (console app)
│   │   ├── Program.cs                   # Entry point, MCP setup
│   │   ├── Tools/                       # [McpServerTool] classes
│   │   │   ├── DrawingTools.cs          # create, open, save, info
│   │   │   ├── EntityTools.cs           # CRUD for all 2D entity types
│   │   │   ├── Entity3DTools.cs         # extrude, revolve, boolean ops
│   │   │   ├── ModifyTools.cs           # copy, move, trim, extend, fillet
│   │   │   ├── LayerTools.cs            # layer CRUD, freeze, lock
│   │   │   ├── BlockTools.cs            # block insert, define, attributes
│   │   │   ├── DimensionTools.cs        # all dimension types
│   │   │   ├── LayoutTools.cs           # layouts, viewports, paper space
│   │   │   ├── PointCloudTools.cs       # attach RCP/RCS, clip, section
│   │   │   ├── XrefTools.cs             # attach, detach, bind
│   │   │   ├── TableTools.cs            # create, populate tables
│   │   │   ├── PlotTools.cs             # plot PDF/DWF, page setup
│   │   │   ├── SelectionTools.cs        # filter, bulk ops
│   │   │   ├── SystemTools.cs           # sysvar, screenshot, lisp eval
│   │   │   └── HatchTools.cs            # hatch creation, patterns
│   │   ├── Backend/
│   │   │   ├── IAutocadBackend.cs       # Backend interface
│   │   │   ├── PipeBackend.cs           # Named Pipe client → Plugin
│   │   │   └── HeadlessBackend.cs       # ACadSharp fallback
│   │   └── AutocadBridge.Host.csproj    # net8.0
│   │
│   └── AutocadBridge.Plugin/            # AutoCAD plugin (class library)
│       ├── BridgePlugin.cs              # IExtensionApplication + pipe server
│       ├── PipeServer.cs                # Named Pipe listener + dispatcher
│       ├── Handlers/                    # ObjectARX operation handlers
│       │   ├── DrawingHandler.cs
│       │   ├── EntityHandler.cs
│       │   ├── Entity3DHandler.cs
│       │   ├── ModifyHandler.cs
│       │   ├── LayerHandler.cs
│       │   ├── BlockHandler.cs
│       │   ├── DimensionHandler.cs
│       │   ├── LayoutHandler.cs
│       │   ├── PointCloudHandler.cs
│       │   ├── XrefHandler.cs
│       │   ├── TableHandler.cs
│       │   ├── PlotHandler.cs
│       │   ├── SelectionHandler.cs
│       │   ├── SystemHandler.cs
│       │   └── HatchHandler.cs
│       └── AutocadBridge.Plugin.csproj  # net8.0 + AutoCAD.NET
│
├── tests/
│   ├── AutocadBridge.Host.Tests/        # Unit tests for Host
│   └── AutocadBridge.Plugin.Tests/      # Unit tests for Plugin
│
└── docs/
    └── setup.md                         # Installation guide
```

## MCP Tools (API Surface)

### Tier 1: Core (MVP — matches puran-water parity)

| Tool | Operations |
|------|------------|
| `drawing` | create, open, save, save_as, info, purge, undo, redo |
| `entity` | create_line, create_circle, create_arc, create_polyline, create_rectangle, create_ellipse, create_mtext, create_hatch, list, count, get, erase |
| `modify` | copy, move, rotate, scale, mirror, offset, array, fillet, chamfer |
| `layer` | list, create, set_current, set_properties, freeze, thaw, lock, unlock |
| `block` | list, insert, insert_with_attributes, get_attributes, update_attribute, define |
| `annotation` | create_text, dim_linear, dim_aligned, dim_angular, dim_radius, leader |
| `view` | zoom_extents, zoom_window, screenshot |
| `system` | status, health, get_variables, execute_lisp |

### Tier 2: Advanced (beyond puran-water)

| Tool | Operations |
|------|------------|
| `entity` | create_spline, create_region, create_mline, create_wipeout |
| `modify` | trim, extend, break_entity, join, stretch, lengthen, explode, align |
| `entity_props` | set_color, set_linetype, set_lineweight, set_layer, get_properties |
| `dimension` | dim_ordinate, dim_diameter, dim_baseline, dim_continue, multileader |
| `selection` | select_all, select_by_layer, select_by_type, select_window, bulk_modify |
| `layout` | create, delete, set_current, create_viewport, set_viewport_scale |
| `xref` | attach, detach, bind, overlay, reload, list |
| `table` | create, set_cell, set_style, get_data |
| `plot` | plot_pdf, plot_dwf, page_setup, list_plotters |

### Tier 3: Power Features (new capabilities)

| Tool | Operations |
|------|------------|
| `entity3d` | extrude, revolve, sweep, loft, subtract, union, intersect, section_plane |
| `pointcloud` | attach_rcp, attach_rcs, clip, section, snap_to_point |
| `mesh` | create_mesh, smooth, refine, convert_to_solid |
| `constraint` | geometric, dimensional, auto_constrain |
| `group` | create, add, remove, list |
| `data` | get_xdata, set_xdata, get_properties_extended |

## IPC Protocol (Named Pipes)

### Message Format

```json
// Request (Host → Plugin)
{
  "id": "uuid-v4",
  "operation": "entity.create_line",
  "params": {
    "x1": 0, "y1": 0,
    "x2": 100, "y2": 100,
    "layer": "WALLS"
  }
}

// Response (Plugin → Host)
{
  "id": "uuid-v4",
  "ok": true,
  "payload": {
    "entity_id": "2FF",
    "type": "Line",
    "handle": "2FF"
  },
  "error": null
}
```

### Thread Safety

Plugin receives request on pipe thread, dispatches via:

```csharp
await Application.DocumentManager.ExecuteInCommandContextAsync(
    async (data) =>
    {
        using var lk = doc.LockDocument();
        using var tr = db.TransactionManager.StartTransaction();
        // Execute ObjectARX operation
        tr.Commit();
    },
    null
);
```

## Backend Selection

| Condition | Backend | Capabilities |
|-----------|---------|-------------|
| AutoCAD running + Plugin loaded | PipeBackend | Full API (100%) |
| AutoCAD not running | HeadlessBackend (ACadSharp) | DWG/DXF read/write, entity CRUD, no 3D, no plot |

Auto-detection: Host tries Named Pipe connection first, falls back to ACadSharp.

## Claude Code Configuration

```json
{
  "mcpServers": {
    "autocad-bridge": {
      "type": "stdio",
      "command": "dotnet",
      "args": ["run", "--project", "C:/Users/user/CAD-2/mcp/autocad-bridge-mcp/src/AutocadBridge.Host"],
      "env": {}
    }
  }
}
```

Or with published executable:
```json
{
  "mcpServers": {
    "autocad-bridge": {
      "type": "stdio",
      "command": "C:/Users/user/CAD-2/mcp/autocad-bridge-mcp/publish/AutocadBridge.Host.exe"
    }
  }
}
```

## Development Environment

- **IDE:** Visual Studio 2026 Enterprise Pro 18.0
- **.NET SDK:** 8.0 (pinned via global.json, alongside .NET 10)
- **AutoCAD:** 2026 Full (for Plugin testing)
- **NuGet packages:** AutoCAD.NET 25.1.0, ModelContextProtocol 1.0.0, ACadSharp 3.4.9
- **Testing:** xUnit + Moq (standard .NET testing)

## Additional Documentation Sources

Beyond our oarx-docs-mcp (89K chunks), available via Context7:
- AutoCAD 2025 developer docs (AutoLISP focus)
- AfraLISP community tutorials
- ReCap Pro documentation

## Integration with oarx-docs Plugin

Our existing Claude Code plugin (`oarx-docs`) teaches Claude to look up
ObjectARX documentation before writing code. When autocad-bridge-mcp is
operational, Claude will:

1. Look up the API in oarx-docs → understand the correct approach
2. Call autocad-bridge-mcp tools → execute the operation in AutoCAD
3. Verify with screenshot → confirm the result visually

## Dependencies

- **AutoCAD 2026 Full** (not LT) — for the Plugin
- **.NET 8 SDK** — for building both projects
- **No Python** — entire stack is C#
- **No external services** — everything runs locally

## Testing Strategy

- **Unit tests:** Mock IPC, test tool parameter validation, test JSON serialization
- **Integration tests:** Headless backend via ACadSharp (no AutoCAD needed for CI)
- **Manual tests:** Full pipeline with AutoCAD running
- **Screenshot verification:** Visual confirmation of operations

## Risks and Mitigations

| Risk | Mitigation |
|------|-----------|
| Named Pipe connection dropped | Auto-reconnect with exponential backoff |
| AutoCAD crashes | Host detects pipe disconnect, reports error |
| Thread deadlock | Timeout on ExecuteInCommandContext (30s default) |
| Assembly version conflicts | Plugin .csproj excludes AutoCAD.NET from output (CopyLocal=false) |
| Large DWG files | ACadSharp streams, not loads-all-in-memory |
