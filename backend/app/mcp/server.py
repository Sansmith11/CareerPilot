"""Independent CareerPilot MCP server exposing validated career tools."""

import argparse

from mcp.server import MCPServer

from app.mcp import tools

mcp = MCPServer("CareerPilot")
for tool in (
    tools.search_jobs,
    tools.analyze_resume,
    tools.analyze_job_description,
    tools.calculate_resume_match_tool,
    tools.identify_skill_gaps,
    tools.generate_resume,
    tools.generate_cover_letter,
    tools.generate_interview_questions_tool,
    tools.save_job_application,
    tools.get_application_status,
):
    mcp.tool(name={
        "calculate_resume_match_tool": "calculate_resume_match",
        "generate_interview_questions_tool": "generate_interview_questions",
    }.get(tool.__name__, tool.__name__))(tool)


def main() -> None:
    parser = argparse.ArgumentParser(description="CareerPilot MCP server")
    parser.add_argument("--transport", choices=("stdio", "streamable-http"), default="stdio")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8001)
    args = parser.parse_args()
    if args.transport == "stdio":
        mcp.run(transport="stdio")
    else:
        mcp.run(transport="streamable-http", host=args.host, port=args.port)


if __name__ == "__main__":
    main()
