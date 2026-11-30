from app.ai.calendar import lookup_calendar
from app.config.setting import Settings
from app.core.exceptions import CustomException


MODEL_PROVIDERS = {
    "aliyun": ("qwen-plus", "https://dashscope.aliyuncs.com/compatible-mode/v1"),
    "deepseek": ("deepseek-chat", "https://api.deepseek.com/v1"),
    "doubao": ("", "https://ark.cn-beijing.volces.com/api/v3"),
}

SYSTEM_PROMPT = """你是一个能调用工具的中文助手。
需要查询日期、天气或汇率时，优先使用对应工具。
结合会话里的日期理解「第二天」之类的追问。
根据工具结果回答。工具报错时，说明当前查询失败。
"""


def model_name(settings: Settings) -> str:
    if settings.AI_PROVIDER == "demo":
        return "日历演示"
    default_model, _ = MODEL_PROVIDERS[settings.AI_PROVIDER]
    return settings.AI_MODEL.strip() or default_model


def create_agent(settings: Settings):
    """Build the x-langchain model/tool graph for requests from FastAPI."""
    key = settings.AI_API_KEY.get_secret_value().strip()
    if settings.AI_PROVIDER == "aliyun" and not key:
        key = settings.DASHSCOPE_API_KEY.get_secret_value().strip()
    name = model_name(settings)
    if not key or not name:
        raise CustomException("请在后端配置模型名称和 API 密钥。", 503)

    try:
        from langchain.agents import create_agent as create_langchain_agent
        from langchain_core.tools import tool
        from langchain_openai import ChatOpenAI

        from app.ai.exchange_rate_tool import exchange_rate_tool
        from app.ai.weather_tool import weather_search_tool
    except ImportError as error:
        raise CustomException("请先安装后端的 requirements-agent.txt 以接入在线模型。", 503) from error

    _, default_url = MODEL_PROVIDERS[settings.AI_PROVIDER]
    model = ChatOpenAI(
        model=name,
        api_key=key,
        base_url=settings.AI_BASE_URL.strip() or default_url,
        timeout=settings.AI_TIMEOUT,
        max_retries=0,
        temperature=0,
        streaming=True,
    )
    tools = [tool("search_calendar")(lookup_calendar), exchange_rate_tool]
    if settings.AMAP_API_KEY.get_secret_value().strip():
        tools.append(weather_search_tool)
    return create_langchain_agent(model=model, tools=tools, system_prompt=SYSTEM_PROMPT)
