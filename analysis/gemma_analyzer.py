import subprocess
import json


def analyze_dom_with_gemma(dom, step_context):
    prompt = f"""
You are a DOM understanding agent.

User intent:
{step_context}

DOM:
{json.dumps(dom)}

Identify elements that match user intent.
Return structured reasoning.
"""

    result = subprocess.run(
        ["ollama", "run", "gemma2:2b"],
        input=prompt.encode(),
        stdout=subprocess.PIPE
    )

    output = result.stdout.decode().strip()
    if not output:
        raise RuntimeError("Gemma returned empty output")

    return output
