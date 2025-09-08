
from langgraph.graph import StateGraph
from langgraph.prebuilt import ToolNode, tools_condition
from utils import State, enhanced_chatbot
from langgraph.graph import START
from config import llm
from tools.make_infra import make_infra_tool

graph_builder = StateGraph(State)

def chatbot(state: State):
    return {"messages": [llm.llm_with_tools.invoke(state["messages"])]}

def init_graph():
    graph_builder.add_node("chatbot", chatbot)
    graph_builder.add_node("enhanced_chatbot", enhanced_chatbot)
    tool_node = ToolNode(tools=[make_infra_tool])
    graph_builder.add_node("tools", tool_node)

    graph_builder.add_conditional_edges(
        "chatbot",
        tools_condition,
    )
    # After tools are called, go to enhanced chatbot for final formatting
    graph_builder.add_edge("tools", "enhanced_chatbot")
    graph_builder.add_edge(START, "chatbot")
    graph = graph_builder.compile()
    return graph