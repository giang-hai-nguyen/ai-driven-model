from pathlib import Path
import yaml


class PromptLoader:
    def __init__(self, base_dir="generators"):
        self.base_dir = Path(base_dir)

    def load(self, name: str) -> dict:
        path = self.base_dir / name
        if not path.exists():
            raise FileNotFoundError(f"Prompt not found: {path}")
        return yaml.safe_load(path.read_text(encoding="utf-8"))

    def render(self, template: str, **kwargs) -> str:
        for k, v in kwargs.items():
            template = template.replace("{{" + k + "}}", str(v))
        return template
