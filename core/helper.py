import json
from pathlib import Path
import re

def list_files(base_dir):
    return [
        str(p.relative_to(base_dir))
        for p in Path(base_dir).rglob("*")
        if p.is_file()
    ]