from __future__ import annotations

import asyncio
import os
import sys

from agent.context import ContextBuilder
from agent.loop import AgentLoop
try:
    from agent.tools.mcp import MCPClientManager
except ModuleNotFoundError:
    MCPClientManager = None
try:
    from nanoclaw.agent.skills import SkillsLoader
except ModuleNotFoundError:
    from agent.skills import SkillsLoader
try:
    from nanoclaw.session.manager import SessionManager
except ModuleNotFoundError:
    from session.manager import SessionManager
from agent.tools.filesystem import ListDirTool, ReadFileTool, WriteFileTool
from agent.tools.registry import ToolRegistry
from agent.tools.shell import ExecTool
from agent.tools.web_fetch import WebFetchTool
from agent.tools.web_search import WebSearchTool
from agent.memory import MemoryConsolidation
from agent.tools.spawn import SpawnSubagentTool
from config import load_config
from providers.openai_compat import OpenAICompatProvider
from bus.queue import MessageBus
from channels.cli import CLIChannel
from gateway import Gateway


def build_agent(config, session_key: str, mcp_manager=None) -> AgentLoop:
    """构建 Agent 实例

    Args:
        config: 配置对象（由 load_config() 返回）
        session_key: 会话标识，格式为 "{channel}:{sender_id}"
    """
    if not config.api_key:
        print("未检测到 API Key：请在 config.json 中填写 api_key，或设置环境变量 NANOCLAW_API_KEY。")
        sys.exit(1)

    provider = OpenAICompatProvider(api_key=config.api_key, base_url=config.base_url, model=config.model)

    tools = ToolRegistry()
    tools.register(WebFetchTool())
    tools.register(WebSearchTool())
    tools.register(ReadFileTool(config.workspace))
    tools.register(WriteFileTool(config.workspace))
    tools.register(ListDirTool(config.workspace))
    tools.register(ExecTool(config.workspace))
    if mcp_manager is not None:
        for t in mcp_manager.get_tools():
            tools.register(t)
        # 注册子 Agent 工具
    def create_provider(model=None):
        """Provider 工厂函数，子 Agent 用。"""
        # 子 Agent 默认用 subagent 模型（更便宜）
        if model is None and config.models:
            model = config.models.get("subagent", config.model)
        return OpenAICompatProvider(
            api_key=config.api_key,
            base_url=config.base_url,
            model=model or config.model
        )

    tools.register(SpawnSubagentTool(
        provider_factory=create_provider,
        tools_registry=tools,
        workspace=config.workspace,
    ))

    skills_loader = SkillsLoader(skills_dir=os.path.join(config.workspace, "skills"))
    skills_summary = skills_loader.build_skills_summary()
    if skills_summary:
        print(f"[{session_key}] 发现技能：{len(skills_loader.list_skills())} 个")
    # 创建会话管理器（sessions 在 workspace/workspace/sessions 目录下）
    sessions_dir = os.path.join(config.workspace, "workspace", "sessions")
    session_manager = SessionManager(sessions_dir=sessions_dir)
    # 如果有历史，显示恢复提示
    existing_history = session_manager.get_history(session_key)
    if existing_history:
        print(f"[{session_key}] 已恢复 {len(existing_history)} 条历史消息")
    context = ContextBuilder(config.workspace, identity_file=config.identity_file, skills_summary=skills_summary)

        # 创建 Token 压缩器
    consolidator = MemoryConsolidation(
        provider=provider,
        workspace=config.workspace,
        token_budget=6000
    )


    agent = AgentLoop(
        provider=provider,
        tools=tools,
        context=context,
        session_manager=session_manager,
        session_key=session_key,
        model=config.model,
        max_iterations=config.max_iterations,
    )
    print(f"[{session_key}] 已注册工具：{tools.list_tools()}")
    return agent


async def interactive_loop(agent: AgentLoop) -> None:
    try:
        while True:
            user_input = input("You> ").strip()
            if not user_input:
                continue

            if user_input == "/exit":
                print("Bye.")
                return

            if user_input == "/clear":
                agent.clear_history()
                print("已清空历史。")
                continue

            if user_input == "/tools":
                print("可用工具：", ", ".join(agent.tools.list_tools()) or "(无)")
                continue

            answer = await agent.run(user_input)
            print(f"NanoClaw> {answer}")
    except KeyboardInterrupt:
        print("\n已退出。")


def main() -> None:
    print("=== NanoClaw ===")
    asyncio.run(_run_app())


async def _run_app() -> None:
    config = load_config()
    bus = MessageBus()

    mcp_manager = None
    if MCPClientManager is not None:
        mcp_manager = MCPClientManager(getattr(config, "mcp_servers", None) or {})
        await mcp_manager.connect_all(timeout=30.0)
    else:
        print("[!] MCP 未安装，跳过 MCP 工具加载")

    def create_agent(session_key: str) -> AgentLoop:
        return build_agent(config, session_key, mcp_manager=mcp_manager)

    cli_channel = CLIChannel(bus)
    channels = [cli_channel]

    feishu_app_id = getattr(config, "feishu_app_id", "")
    feishu_app_secret = getattr(config, "feishu_app_secret", "")
    if feishu_app_id and feishu_app_secret:
        try:
            from channels.feishu import FeishuChannel
        except ModuleNotFoundError as exc:
            print(f"[启动] 飞书渠道依赖缺失，跳过飞书渠道：{exc}")
        else:
            channels.append(FeishuChannel(bus, feishu_app_id, feishu_app_secret))
            print("[启动] 已启用飞书渠道")
    else:
        print("[启动] 未配置飞书，跳过飞书渠道")

    qq_app_id = getattr(config, "qq_app_id", "")
    qq_app_secret = getattr(config, "qq_app_secret", "")
    if qq_app_id and qq_app_secret:
        try:
            from channels.qq import QQChannel
        except ModuleNotFoundError as exc:
            print(f"[启动] QQ 渠道依赖缺失，跳过 QQ 渠道：{exc}")
        else:
            channels.append(QQChannel(bus, qq_app_id, qq_app_secret))
            print("[启动] 已启用 QQ 渠道")
    else:
        print("[启动] 未配置 QQ，跳过 QQ 渠道")

    web_enabled = bool(getattr(config, "web_enabled", False))
    if web_enabled:
        web_host = getattr(config, "web_host", "127.0.0.1")
        web_port = int(getattr(config, "web_port", 8000))
        try:
            from channels.web import WebChannel
        except ModuleNotFoundError as exc:
            print(f"[启动] Web 渠道依赖缺失，跳过 Web 渠道：{exc}")
        else:
            channels.append(WebChannel(bus, host=web_host, port=web_port))
            print(f"[启动] 已启用 Web 渠道: http://{web_host}:{web_port}")
    else:
        print("[启动] Web 渠道已禁用")

    gateway = Gateway(bus, channels, create_agent)

    cli_session_key = "cli:local"
    agent = create_agent(cli_session_key)
    gateway._agents[cli_session_key] = agent

    cli_channel.tool_names = agent.tools.list_tools()
    cli_channel._clear_callback = lambda: agent.clear_history()

    try:
        await gateway.run()
    except (KeyboardInterrupt, asyncio.CancelledError):
        print("[NanoClaw] 正在退出...")
    finally:
        try:
            await gateway.shutdown()
        except Exception:
            pass
        if mcp_manager is not None:
            await mcp_manager.shutdown()

if __name__ == "__main__":
    main()
