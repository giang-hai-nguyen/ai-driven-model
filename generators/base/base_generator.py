import re

ALLOWED_EXTENSIONS = {
    "playwright": [".ts"],
    "selenium_java": [".java"],
    "selenium_python": [".py"],
}

class BaseGenerator:
    def detect_tool(user_request: str) -> str:
        text = user_request.lower()

        if "selenium" in text and "java" in text:
            return "selenium_java"
        if "selenium" in text and "python" in text:
            return "selenium_python"

        return "playwright"  # default


    def validate_output(output, tool: str):
        if isinstance(output, list):
            output = "\n".join(output)

        files = re.findall(r"FILE:\s*(.+)", output)

        if not files:
            raise ValueError("No FILE: prefix found")

        allowed = ALLOWED_EXTENSIONS[tool]

        for f in files:
            if not any(f.endswith(ext) for ext in allowed):
                raise ValueError(f"Invalid extension for {tool}: {f}")

        return True
