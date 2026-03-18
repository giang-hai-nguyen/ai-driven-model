import json
import math
import os
import re
from pathlib import Path
from typing import List, Dict, Any, Optional
from openai import OpenAI
from dotenv import load_dotenv

from analysis.gemma_analyzer import analyze_dom_with_gemma
from generators.prompt_loader import PromptLoader

load_dotenv()

client = OpenAI(
    api_key=os.getenv("GITHUB_TOKEN"),
    base_url="https://models.inference.ai.azure.com"
)


loader = PromptLoader()

# ---------------------------
# Config
# ---------------------------

MEMORY_PATH = Path("rag/rag_db/selector_memory.json")
MEMORY_PATH.parent.mkdir(parents=True, exist_ok=True)

ACTION_ROLE_MAP = {
    "click": {"button", "link", "menuitem", "tab"},
    "fill": {"textbox", "combobox", "searchbox"},
    "check": {"checkbox"},
    "select": {"listbox", "option"},
}

TAG_ROLE_MAP = {
    "button": "button",
    "a": "link",
    "input": "textbox",
    "textarea": "textbox",
    "select": "combobox",
}

ATTRIBUTE_PRIORITY = [
    "data-testid",
    "data-qa",
    "id",
    "name",
]

# ---------------------------
# Public API
# ---------------------------

def decide_selector(action: str, target: str, elements: List[Dict]) -> Dict:
    """
    Deterministic production-grade selector resolver.

    Pipeline:
    1. Memory lookup (exact key match)
    2. Scoring engine
    3. Confidence threshold check
    4. LLM fallback (last resort)
    """

    if not elements:
        raise ValueError("No DOM elements provided")

    # ------------------------------------
    # 1️⃣ Memory lookup (RAG-lite)
    # ------------------------------------
    memory_hit = _memory_lookup(action, target)
    if memory_hit:
        return memory_hit

    # ------------------------------------
    # 2️⃣ Deterministic scoring
    # ------------------------------------
    best = _score_elements(action, target, elements)

    if not best:
        # nothing viable → LLM fallback
        selector = _llm_fallback(action, target, elements)
        _store_memory(action, target, selector)
        return selector

    confidence = best["score"]

    # ------------------------------------
    # 3️⃣ Confidence threshold
    # ------------------------------------
    # production-safe threshold
    MIN_CONFIDENCE = 2

    if confidence >= MIN_CONFIDENCE:
        selector = best["selector"]
        _store_memory(action, target, selector)
        return selector

    # ------------------------------------
    # 4️⃣ Fallback only if low confidence
    # ------------------------------------
    selector = _llm_fallback(action, target, elements)
    _store_memory(action, target, selector)
    return selector


def _score_elements(action: str, target: str, elements: List[Dict]) -> Optional[Dict]:
    target_lower = target.lower().strip()
    keywords = [kw for kw in target_lower.split() if kw]

    best_candidate = None
    best_score = -math.inf

    key_groups = _group_by_key(
        elements,
        lambda el: (
            (el.get("text") or "").strip().lower(),
            el.get("attributes", {}).get("placeholder", "").lower()
        )
    )

    for el in elements:
        score = 0

        text = (el.get("text") or "").strip().lower()
        attrs = el.get("attributes", {})
        tag = el.get("tag")

        placeholder = attrs.get("placeholder", "").lower()
        aria_label = attrs.get("aria-label", "").lower()
        name_attr = attrs.get("name", "").lower()
        data_qa = (attrs.get("data-qa") or "").lower()
        input_type = attrs.get("type", "").lower()

        parent_text = (el.get("parent_text") or "").lower()
        visible = el.get("visible", True)
        depth = el.get("depth", 5)

        role = attrs.get("role") or TAG_ROLE_MAP.get(tag)

        semantic_blob = " ".join(filter(None, [
            text,
            placeholder,
            aria_label,
            name_attr,
            data_qa
        ]))

        # --------------------------------------------------
        # 1️⃣ Hard reject rules
        # --------------------------------------------------
        if tag == "input" and input_type == "hidden":
            continue

        if action == "fill" and tag not in {"input", "textarea"}:
            score -= 6

        # --------------------------------------------------
        # 2️⃣ Keyword alignment scoring
        # --------------------------------------------------
        matched_keywords = 0
        for kw in keywords:
            if kw in semantic_blob:
                score += 2
                matched_keywords += 1
            else:
                score -= 2

        # Strong boost if all keywords matched
        if keywords and matched_keywords == len(keywords):
            score += 3

        # --------------------------------------------------
        # 3️⃣ Exact text match
        # --------------------------------------------------
        if text == target_lower:
            score += 5

        # --------------------------------------------------
        # 4️⃣ Attribute smart weighting
        # --------------------------------------------------
        def attribute_score(attr_value: str, weight: int):
            nonlocal score
            if not attr_value:
                return
            matched = sum(1 for kw in keywords if kw in attr_value)
            if matched == len(keywords) and matched > 0:
                score += weight + 2
            elif matched > 0:
                score += weight
            else:
                score -= 2

        attribute_score(data_qa, 4)
        attribute_score(name_attr, 3)
        attribute_score(aria_label, 2)
        attribute_score(placeholder, 1)

        # --------------------------------------------------
        # 5️⃣ Role alignment
        # --------------------------------------------------
        allowed_roles = ACTION_ROLE_MAP.get(action, set())
        if role and role in allowed_roles:
            score += 3
        elif role:
            score -= 1

        # --------------------------------------------------
        # 6️⃣ Parent context boost
        # --------------------------------------------------
        if any(kw in parent_text for kw in keywords):
            score += 3

        # --------------------------------------------------
        # 7️⃣ Duplicate penalty
        # --------------------------------------------------
        group_key = (text, placeholder)
        duplicate_count = len(key_groups.get(group_key, []))
        if duplicate_count > 1:
            score -= 3

        # --------------------------------------------------
        # 8️⃣ Fuzzy similarity
        # --------------------------------------------------
        if semantic_blob:
            distance = _levenshtein(semantic_blob, target_lower)
            max_len = max(len(semantic_blob), len(target_lower))
            if max_len > 0:
                similarity = 1 - (distance / max_len)
                if similarity > 0.75:
                    score += similarity * 3

        # --------------------------------------------------
        # 9️⃣ Visibility weighting
        # --------------------------------------------------
        if visible:
            score += 2
        else:
            score -= 5

        # --------------------------------------------------
        # 🔟 DOM depth bias
        # --------------------------------------------------
        score -= depth * 0.15

        # --------------------------------------------------
        # Select best
        # --------------------------------------------------
        if score > best_score:
            best_score = score
            best_candidate = {
                "score": score,
                "selector": _build_selector(el, action=action)
            }

    return best_candidate

def _group_by_key(elements, key_func):
    groups = {}
    for el in elements:
        key = key_func(el)
        groups.setdefault(key, []).append(el)
    return groups


# ---------------------------
# Selector builder
# ---------------------------

def _build_selector(el: Dict, action: Optional[str] = None) -> Dict:
    attrs = el.get("attributes", {})
    tag = el.get("tag", "").lower()
    text = (el.get("text") or "").strip()
    
    # 1. Ưu tiên tuyệt đối cho các thuộc tính chuyên dụng để Test (Best Practice)
    # data-testid, data-qa, data-cy...
    for attr in ATTRIBUTE_PRIORITY:
        val = attrs.get(attr)
        if val:
            return {
                "strategy": "attribute",
                "attribute": attr,
                "value": str(val),
                "tag": tag # Lưu thêm tag để fallback nếu cần
            }

    # 2. Xử lý đặc thù cho các hành động nhập liệu (fill/select)
    if action in ["fill", "select"]:
        # Ưu tiên 'name' vì thường gắn liền với backend/form submission
        if attrs.get("name"):
            return {"strategy": "attribute", "attribute": "name", "value": attrs["name"]}
        # Placeholder là lựa chọn tốt thứ 2 cho input
        if attrs.get("placeholder"):
            return {"strategy": "placeholder", "value": attrs["placeholder"]}

    # 3. Sử dụng ARIA Role + Accessible Name (Rất ổn định cho Playwright)
    role = attrs.get("role") or TAG_ROLE_MAP.get(tag)
    if role and text and len(text) < 50: # Giới hạn độ dài text để tránh selector quá dài
        return {
            "strategy": "role",
            "value": role,
            "name": text
        }

    # 4. Fallback sang Text selector (Dùng cho Action click hoặc Verify)
    # Chỉ dùng nếu text không quá dài và không chứa các ký tự quá đặc biệt
    if text and len(text) < 100:
        # Làm sạch text: xóa xuống dòng, khoảng trắng thừa
        clean_text = re.sub(r'\s+', ' ', text).strip()
        return {
            "strategy": "text",
            "value": clean_text
        }

    # 5. Fallback cuối cùng: ID (nếu có và không phải ID động)
    element_id = attrs.get("id")
    if element_id and not _is_dynamic_id(element_id):
        return {"strategy": "attribute", "attribute": "id", "value": element_id}

    # 6. Đường cùng: CSS Selector đơn giản (Tag name)
    return {
        "strategy": "css",
        "value": tag if tag else "body"
    }

def _is_dynamic_id(id_str: str) -> bool:
    """Kiểm tra xem ID có phải là ID tự động tạo (dynamic) không."""
    # Ví dụ: ember123, button-456, guid-abc-def
    dynamic_patterns = [
        r'\d{4,}',            # Chứa chuỗi số dài
        r'ember',             # Ember.js
        r'react-',            # React internal
        r'__next',            # Next.js
        r'[a-f0-9]{8,}'       # Hash hexa (giống UUID)
    ]
    return any(re.search(p, id_str.lower()) for p in dynamic_patterns)

def selector_selectable(selector_obj):
    if not selector_obj:
        raise ValueError("selector_obj is None or empty")

    # already normalized → return directly
    if "type" in selector_obj:
        return selector_obj

    strategy = selector_obj.get("strategy")

    if not strategy:
        raise ValueError(
            f"Selector missing strategy: {selector_obj}"
        )

    value = selector_obj.get("value")

    if strategy == "attribute":
        attr = selector_obj.get("attribute")
        return {
            "type": "css",
            "value": f"[{attr}='{value}']"
        }

    elif strategy == "id":
        return {
            "type": "css",
            "value": f"#{value}"
        }

    elif strategy == "class":
        return {
            "type": "css",
            "value": f".{value}"
        }

    elif strategy == "text":
        return {
            "type": "text",
            "value": value
        }

    elif strategy == "role":
        return {
            "type": "role",
            "role": value,
            "name": selector_obj.get("name", "")
        }

    elif strategy == "placeholder":
        return {
            "type": "placeholder",
            "value": value
        }

    elif strategy == "css":
        return {
            "type": "css",
            "value": value
        }

    raise ValueError(
        f"Unknown selector strategy: {strategy}"
    )

# ---------------------------
# Memory (RAG-lite)
# ---------------------------

def _memory_lookup(action: str, target: str):
    if not MEMORY_PATH.exists():
        return None

    data = json.loads(MEMORY_PATH.read_text(encoding="utf-8"))
    key = f"{action}::{target}".lower()
    return data.get(key)


def _store_memory(action: str, target: str, selector: Dict):
    if MEMORY_PATH.exists():
        data = json.loads(MEMORY_PATH.read_text(encoding="utf-8"))
    else:
        data = {}

    key = f"{action}::{target}".lower()
    data[key] = selector

    MEMORY_PATH.write_text(
        json.dumps(data, indent=2, ensure_ascii=False),
        encoding="utf-8"
    )


# ---------------------------
# LLM fallback
# ---------------------------

def _llm_fallback(action: str, target: str, elements: List[Dict]):
    prompt_cfg = loader.load("./selector_reasoner.yaml")
    
    user_prompt = loader.render(
        prompt_cfg["user_prompt"],
        action=action,
        target=target,
        elements=json.dumps(elements, ensure_ascii=False),
    )

    response = client.chat.completions.create(
        model="gpt-4o",
        temperature=0,
        messages=[
            {"role": "system", "content": prompt_cfg["system"]},
            {"role": "user", "content": user_prompt},
        ],
    )

    return parse_llm_json(response.choices[0].message.content)

    # scored = _score_elements(action, target, elements)
    # top_candidates = scored[:15]
    # step_context = f"Action: {action}, Target: {target}"
    # raw_output = analyze_dom_with_gemma(
    #     dom=top_candidates,
    #     step_context=step_context
    # )

    # selector = parse_llm_json(raw_output)


# ---------------------------
# Levenshtein distance
# ---------------------------

def _levenshtein(a: str, b: str) -> int:
    if len(a) < len(b):
        return _levenshtein(b, a)

    if len(b) == 0:
        return len(a)

    previous_row = range(len(b) + 1)

    for i, c1 in enumerate(a):
        current_row = [i + 1]
        for j, c2 in enumerate(b):
            insertions = previous_row[j + 1] + 1
            deletions = current_row[j] + 1
            substitutions = previous_row[j] + (c1 != c2)
            current_row.append(min(insertions, deletions, substitutions))
        previous_row = current_row

    return previous_row[-1]

def parse_llm_json(text: str) -> dict:
    text = re.sub(r"```(?:json)?|```", "", text).strip()
    return json.loads(text)