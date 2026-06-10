from __future__ import annotations

import random

from mcp.server.fastmcp import FastMCP

mcp = FastMCP("poetry-server")

POEMS = [
    {
        "title": "静夜思",
        "author": "李白",
        "dynasty": "唐",
        "content": "床前明月光，疑是地上霜。举头望明月，低头思故乡。",
    },
    {
        "title": "春晓",
        "author": "孟浩然",
        "dynasty": "唐",
        "content": "春眠不觉晓，处处闻啼鸟。夜来风雨声，花落知多少。",
    },
    {
        "title": "黄鹤楼送孟浩然之广陵",
        "author": "李白",
        "dynasty": "唐",
        "content": "故人西辞黄鹤楼，烟花三月下扬州。孤帆远影碧空尽，唯见长江天际流。",
    },
    {
        "title": "登鹳雀楼",
        "author": "王之涣",
        "dynasty": "唐",
        "content": "白日依山尽，黄河入海流。欲穷千里目，更上一层楼。",
    },
    {
        "title": "相思",
        "author": "王维",
        "dynasty": "唐",
        "content": "红豆生南国，春来发几枝。愿君多采撷，此物最相思。",
    },
    {
        "title": "赠汪伦",
        "author": "李白",
        "dynasty": "唐",
        "content": "李白乘舟将欲行，忽闻岸上踏歌声。桃花潭水深千尺，不及汪伦送我情。",
    },
    {
        "title": "江雪",
        "author": "柳宗元",
        "dynasty": "唐",
        "content": "千山鸟飞绝，万径人踪灭。孤舟蓑笠翁，独钓寒江雪。",
    },
    {
        "title": "枫桥夜泊",
        "author": "张继",
        "dynasty": "唐",
        "content": "月落乌啼霜满天，江枫渔火对愁眠。姑苏城外寒山寺，夜半钟声到客船。",
    },
    {
        "title": "念奴娇·赤壁怀古",
        "author": "苏轼",
        "dynasty": "宋",
        "content": "大江东去，浪淘尽，千古风流人物。故垒西边，人道是，三国周郎赤壁。"
        "乱石穿空，惊涛拍岸，卷起千堆雪。江山如画，一时多少豪杰。",
    },
    {
        "title": "水调歌头·明月几时有",
        "author": "苏轼",
        "dynasty": "宋",
        "content": "明月几时有？把酒问青天。不知天上宫阙，今夕是何年。"
        "我欲乘风归去，又恐琼楼玉宇，高处不胜寒。",
    },
    {
        "title": "卜算子·咏梅",
        "author": "陆游",
        "dynasty": "宋",
        "content": "驿外断桥边，寂寞开无主。已是黄昏独自愁，更著风和雨。"
        "无意苦争春，一任群芳妒。零落成泥碾作尘，只有香如故。",
    },
]


def _format_poem(poem: dict) -> str:
    title = poem.get("title", "")
    author = poem.get("author", "")
    dynasty = poem.get("dynasty", "")
    content = poem.get("content", "")
    return f"《{title}》—— {author}（{dynasty}）\n{content}"


@mcp.tool()
def search_poetry(keyword: str) -> str:
    """搜索包含指定关键词的古诗词"""
    keyword = (keyword or "").strip()
    if not keyword:
        return "关键词不能为空"

    matched: list[str] = []
    for poem in POEMS:
        title = poem.get("title", "")
        content = poem.get("content", "")
        if keyword in title or keyword in content:
            matched.append(
                "标题：{title}\n作者：{author}\n朝代：{dynasty}\n内容：{content}".format(
                    title=poem.get("title", ""),
                    author=poem.get("author", ""),
                    dynasty=poem.get("dynasty", ""),
                    content=poem.get("content", ""),
                )
            )

    if not matched:
        return "未找到包含该关键词的诗词"

    return "\n\n".join(matched)


@mcp.tool()
def random_poetry() -> str:
    """随机返回一首诗词"""
    return _format_poem(random.choice(POEMS))


@mcp.tool()
def list_poets() -> str:
    """列出所有诗人（去重）"""
    poets = sorted({p.get("author", "") for p in POEMS if p.get("author")})
    return "\n".join(poets) if poets else "(空)"


if __name__ == "__main__":
    mcp.run(transport="stdio")

