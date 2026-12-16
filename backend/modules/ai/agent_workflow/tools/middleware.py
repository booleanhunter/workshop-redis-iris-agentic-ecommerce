"""
What happens around every tool call of the tools node: the tool runs, then what it returned is turned into a summary of what it
did, and into what the page shows next to the chat (products, the cart, orders, a comparison).
"""

import json

from langgraph.config import get_stream_writer

from backend.modules.ai.agent_workflow.utils import describe_result, to_attachment, without_heavy_fields


async def process_tool_call(request, execute):
    """
    Wraps each tool call of the tools node (`ToolNode(tools, awrap_tool_call=process_tool_call)`). The tool runs as usual
    (`execute`), and then the page is told what the call did and what it found. The key says which call, so two tools running
    together do not mix.
    """

    result = await execute(request)
    tool_call = request.tool_call

    # A tool's answer is text for the model. The page needs it as data. A failure is text that is not data.
    try:
        data = json.loads(result.content)
    except ValueError:
        data = None
    if result.status == "error" or data is None:
        get_stream_writer()({"key": tool_call["id"], "summary": "That did not work", "info": str(result.content)})
        return result

    if tool_call["name"].startswith("shop__"):
        # A Gateway tool returns whole records. The model is given them without their vector and long write-up.
        data = without_heavy_fields(data)
        result = result.model_copy(update={"content": json.dumps(data)})
    summary, info = describe_result(tool_call["name"], tool_call["args"], data)
    get_stream_writer()({"key": tool_call["id"], "summary": summary, "info": info, "attachment": to_attachment(tool_call["name"], tool_call["args"], data)})
    return result
