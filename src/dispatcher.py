from src.tools import search_tool, schedule_showing, capture_lead

TOOL_FUNCTIONS = {
    "search_tool": search_tool,
    "schedule_showing": schedule_showing,
    "capture_lead": capture_lead,
}

def run_tool(name, tool_input):
    if name not in TOOL_FUNCTIONS:
        return {"status": "error", "message": "Unknown tool."}
    function = TOOL_FUNCTIONS[name]
    return function(**tool_input)