
from langgraph.graph import StateGraph, START, END
from langgraph.prebuilt import ToolNode, tools_condition
from utils import State, enhanced_chatbot
from config import llm
from tools.make_infra import make_infra_tool
from tools.update_image_digest import update_image_digest_tool

graph_builder = StateGraph(State)

def chatbot(state: State):
    return {"messages": [llm.llm_with_tools.invoke(state["messages"])]}

def init_graph():
    graph_builder.add_node("chatbot", chatbot)
    graph_builder.add_node("enhanced_chatbot", enhanced_chatbot)
    tool_node = ToolNode(tools=[make_infra_tool, update_image_digest_tool])
    graph_builder.add_node("tools", tool_node)

    graph_builder.add_conditional_edges(
        "chatbot",
        tools_condition,
        # Map the conditional outcomes to nodes
        {
            "tools": "tools",           # If tools are needed, go to tools node
            END: "enhanced_chatbot"     # If no tools needed, go directly to enhanced_chatbot
        }
    )
    # After tools are called, go to enhanced chatbot for final formatting
    graph_builder.add_edge("tools", "enhanced_chatbot")
    graph_builder.add_edge(START, "chatbot")
    graph = graph_builder.compile()
    return graph