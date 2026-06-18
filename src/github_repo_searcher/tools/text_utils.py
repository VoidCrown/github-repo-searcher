"""README 文本清洗"""

import re


def strip_markdown(text: str) -> str:
    """去除 markdown 格式标记，保留纯文本语义内容。"""
    if not text:
        return ""

    # 去除 HTML 标签
    text = re.sub(r"<[^>]+>", "", text)

    # 图片 → [Image: alt]
    text = re.sub(r"!\[([^\]]*)\]\([^)]+\)", r"[Image: \1]", text)

    # 链接 → 文本
    text = re.sub(r"\[([^\]]*)\]\([^)]+\)", r"\1", text)

    # 去除代码块
    text = re.sub(r"```[\s\S]*?```", "", text)

    # 去除标题 #
    text = re.sub(r"^#{1,6}\s*", "", text, flags=re.MULTILINE)

    # **粗体** → 粗体
    text = re.sub(r"\*\*([^*]+)\*\*", r"\1", text)
    # `行内代码` → 行内代码
    text = re.sub(r"`([^`]+)`", r"\1", text)
    # *斜体* → 斜体（避开无序列表标记）
    text = re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)", r"\1", text)

    # 去除列表标记
    text = re.sub(r"^\s*[-*+]\s+", "", text, flags=re.MULTILINE)
    text = re.sub(r"^\s*\d+\.\s+", "", text, flags=re.MULTILINE)

    # 多余空行合并
    text = re.sub(r"\n{3,}", "\n\n", text)

    # 去除每行首尾空格
    text = "\n".join(line.strip() for line in text.splitlines())
    text = text.strip()

    return text


def truncate_readme(text: str, max_chars: int = 500) -> str:
    """按单词边界截断文本。"""
    if len(text) <= max_chars:
        return text
    cut = text[:max_chars].rfind(" ")
    if cut == -1:
        cut = max_chars
    return text[:cut] + "..."


def extract_readme_content(text: str, maxchars: int = 500) -> str:
    """从清洗后的 README 提取有意义段落。

    按空行分段，跳过噪声段（太短、badge、目录），累加有效段落。
    """
    # TODO
    ...