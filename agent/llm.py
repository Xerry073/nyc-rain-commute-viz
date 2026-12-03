"""LLM 适配器：把「规则引擎」升级为「大模型推理」，且不改变编排骨架。

设计原则：
- 四阶段的结构（画像→选图→归因→叙述）由代码固定，LLM 只在阶段内部做推理
- 没有 key 时完全不影响系统运行（规则引擎兜底）
- 所有 LLM 输出都要求是结构化 JSON，便于校验与回放
"""
from __future__ import annotations

import json
import os
import urllib.request
from pathlib import Path

ENV_FILE = Path(__file__).resolve().parents[1] / ".env"


def _env(key: str) -> str | None:
    v = os.environ.get(key)
    if v:
        return v
    if ENV_FILE.exists():
        for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
            if line.strip().startswith(f"{key}="):
                val = line.split("=", 1)[1].strip().strip('"').strip("'")
                if val and not val.startswith("your"):
                    return val
    return None


def available() -> bool:
    return bool(_env("LLM_API_KEY"))


def chat(system: str, user: str, *, json_mode: bool = True,
         temperature: float = 0.2, timeout: int = 60) -> str | None:
    """OpenAI 兼容的 /chat/completions 调用。失败返回 None（调用方回退规则引擎）。"""
    key = _env("LLM_API_KEY")
    if not key:
        return None
    base = (_env("LLM_BASE_URL") or "https://api.deepseek.com/v1").rstrip("/")
    model = _env("LLM_MODEL") or "deepseek-chat"

    payload = {
        "model": model,
        "messages": [{"role": "system", "content": system},
                     {"role": "user", "content": user}],
        "temperature": temperature,
    }
    if json_mode:
        payload["response_format"] = {"type": "json_object"}

    req = urllib.request.Request(
        f"{base}/chat/completions",
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = json.loads(r.read())
        return data["choices"][0]["message"]["content"]
    except Exception as e:  # noqa: BLE001
        print(f"    [llm] 调用失败，回退规则引擎：{str(e)[:100]}")
        return None


NARRATOR_SYSTEM = """你是城市交通分析助手。你会收到一份已经算好的结构化分析结果：
站点指标、降雨弹性回归结果、可达性、单车接驳量。
你的任务是把这些数字翻译成**给通勤者的行动建议**。

硬性要求：
1. 只能使用输入里出现的数字，不得自己编造任何数值。
2. 每条建议必须带可执行的动作与量化的时间（例如「提前 10 分钟」）。
3. 必须指出一个反直觉的发现（如果输入中存在）。
4. 输出 JSON：{"answer": "分段文本，用\\n\\n分隔", "confidence": 0~1}
"""


def narrate(bundle: dict) -> dict | None:
    """让 LLM 基于结构化结果生成叙述；失败返回 None。"""
    out = chat(NARRATOR_SYSTEM, json.dumps(bundle, ensure_ascii=False))
    if not out:
        return None
    try:
        return json.loads(out)
    except json.JSONDecodeError:
        return {"answer": out, "confidence": None}
