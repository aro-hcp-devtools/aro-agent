from langchain_openai import ChatOpenAI
from tools.make_infra import make_infra_tool
from tools.update_image_digest import update_image_digest_tool

llm_with_tools = None

def init_llm():
    global llm_with_tools
    llm = ChatOpenAI(
        model="gpt-4o-mini",
        temperature=0,
        max_tokens=None,
        timeout=None,
        max_retries=2,
    )

    llm_with_tools = llm.bind_tools([make_infra_tool, update_image_digest_tool])

    return llm_with_tools