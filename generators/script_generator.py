import os
import re
from pathlib import Path
from openai import OpenAI
from generators.prompt_loader import PromptLoader
from generators.base.base_generator import BaseGenerator
from dotenv import load_dotenv

load_dotenv()

client = OpenAI(
    api_key=os.getenv("GITHUB_TOKEN"),
    base_url="https://models.inference.ai.azure.com",
)


loader = PromptLoader()


RULE_MAP = {
    "playwright": "playwright.ts.rules.yaml",
    "selenium_java": "selenium.java.rules.yaml",
    "selenium_python": "selenium.python.rules.yaml",
}


def generate_automation_project(
    user_request,
    flow_compact,
    actions_compact,
    output_dir="generated",
):
    # 1️⃣ Detect tool
    tool = BaseGenerator.detect_tool(user_request)

    # 2️⃣ Load main prompt
    prompt_cfg = loader.load("script_generator.yaml")

    # 3️⃣ Load tool-specific rule
    rule_file = RULE_MAP[tool]
    rule_cfg = loader.load(f"rules/{rule_file}")

    # 4️⃣ Inject rule into system prompt
    system_prompt = (
        prompt_cfg["system"]
        + "\n\nTOOL RULES:\n"
        + str(rule_cfg)
    )

    # 5️⃣ Render user prompt
    user_prompt = loader.render(
        prompt_cfg["user_prompt"],
        user_request=user_request,
        flow_compact=flow_compact,
        actions_compact=actions_compact,
    )

    # 6️⃣ Call LLM
    response = client.chat.completions.create(
        model="gpt-4o",
        temperature=0,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    )

    raw = response.choices[0].message.content.strip()

    print("\n===== LLM RAW OUTPUT =====\n")
    print(raw)
    print("\n==========================\n")

    # 7️⃣ Write files
    written_files = write_files_from_llm(raw, output_dir)

    # 8️⃣ Validate extension
    # BaseGenerator.validate_output(written_files, tool)

    return written_files


def write_files_from_llm(output: str, base_dir: str):
    Path(base_dir).mkdir(parents=True, exist_ok=True)

    current_file = None
    buffer = []
    written_files = []

    for line in output.splitlines():
        if line.startswith("FILE:"):
            if current_file:
                _write(current_file, buffer, base_dir)
                written_files.append(current_file)
            current_file = line.replace("FILE:", "").strip()
            buffer = []
        else:
            buffer.append(line)

    if current_file:
        _write(current_file, buffer, base_dir)
        written_files.append(current_file)

    return written_files


def _write(rel_path, lines, base_dir):
    path = Path(base_dir) / rel_path
    path.parent.mkdir(parents=True, exist_ok=True)

    new_content = "\n".join(lines).strip()

    # 🔥 File chưa tồn tại → write luôn
    if not path.exists():
        path.write_text(new_content, encoding="utf-8")
        return

    # 🔥 File đã tồn tại → merge
    old_content = path.read_text(encoding="utf-8")

    merged = _merge_content(old_content, new_content)

    path.write_text(merged, encoding="utf-8")


def _merge_content(old_content: str, new_content: str) -> str:
    """
    Merge python file by method-level.
    Only append new methods not existing.
    """

    # Lấy tất cả method names trong file cũ
    existing_methods = set(
        re.findall(r"def\s+(\w+)\s*\(", old_content)
    )

    # Tách method blocks từ new file
    method_blocks = re.split(
        r"\n(?=def\s+\w+\s*\()",
        new_content
    )

    methods_to_add = []

    for block in method_blocks:
        match = re.match(r"\s*def\s+(\w+)\s*\(", block)
        if not match:
            continue

        method_name = match.group(1)

        if method_name not in existing_methods:
            methods_to_add.append(block.strip())

    if not methods_to_add:
        return old_content

    # Append new methods cuối file
    merged = old_content.rstrip() + "\n\n# === AUTO MERGED METHODS ===\n\n"
    merged += "\n\n".join(methods_to_add)

    return merged