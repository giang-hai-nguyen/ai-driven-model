import json

from playwright.sync_api import sync_playwright
from core.helper import list_files
from rag.rag_store import FlowRAG
from dom.dom_extractor import collect_step_tags, extract_dom_from_page
from analysis.selector_reasoner import decide_selector, selector_selectable
from generators.script_generator import generate_automation_project

NAVIGATION_ACTIONS = {"click", "submit"}

def run(user_request: str, output_dir="generated"):
    rag = FlowRAG()

    # 1️⃣ Retrieve flow from RAG
    doc = rag.query(user_request)
    if not doc:
        raise RuntimeError("No flow found for user request")

    # ⚠️ Currently RAG k=1 → only 1 flow expected
    flow = json.loads(doc.metadata["flow_json"])

    resolved_steps = []

    # 3️⃣ Resolve selectors (ROLE-FIRST, ACTION-AWARE)
    # 🟢 START BROWSER SESSION
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)
        context = browser.new_context()
        page = context.new_page()
        current_url = None
        dom_cache = {}

        for step in flow.get("steps", []):
            step_url = step.get("url")
            actions = step.get("actions", [])
            allowed_tags = collect_step_tags(actions)

            if step_url:
                page.goto(step_url, wait_until="networkidle")
                current_url = page.url
            
            if current_url not in dom_cache:
                dom_elements = extract_dom_from_page(page, allowed_tags=allowed_tags)
                dom_cache[current_url] = dom_elements
            else:
                dom_elements = dom_cache[current_url]

            # if page.url != previous_url:
            #     allowed_tags = collect_step_tags(actions)
            #     dom_elements = []
            #     dom_elements = extract_dom_from_page(
            #         page=page,
            #         allowed_tags=allowed_tags
            #     )

            step_result = {
                "name": step.get("name"),
                "url": step_url,
                "actions": []
            }

            for action in actions:
                action_type = action.get("action")
                target = action.get("target")
                value = action.get("value")

                # 🧠 Role-first selector reasoning
                selector = decide_selector(
                    action=action_type,
                    target=target,
                    elements=dom_elements
                )
                selector = selector_selectable(selector)

                # ----------------------------
                # FILL
                # ----------------------------
                if action_type == "fill":
                    if selector["type"] == "role":
                        page.get_by_role(
                            selector["role"],
                            name=selector["name"]
                        ).fill(value)

                    elif selector["type"] == "placeholder":
                        page.get_by_placeholder(
                            selector["value"]
                        ).fill(value)

                    elif selector["type"] == "text":
                        page.get_by_text(
                            selector["value"]
                        ).fill(value)

                    else:
                        page.fill(selector["value"], value)

                # ----------------------------
                # CLICK / SUBMIT
                # ----------------------------
                elif action_type in NAVIGATION_ACTIONS:

                    previous_url = page.url

                    selector = selector_selectable(selector)

                    if action_type == "fill":
                        if selector["type"] == "role":
                            page.get_by_role(selector["role"], name=selector["name"]).fill(value)
                        elif selector["type"] == "placeholder":
                            page.get_by_placeholder(selector["value"]).fill(value)
                        else:
                            page.fill(selector["value"], value)

                    elif action_type in NAVIGATION_ACTIONS:
                        previous_url = page.url

                        if selector["type"] == "role":
                            page.get_by_role(selector["role"], name=selector["name"]).click()

                        elif selector["type"] == "text":
                            page.get_by_text(selector["value"]).click()

                        elif selector["type"] == "placeholder":
                            page.get_by_placeholder(selector["value"]).click()

                        else:
                            page.click(selector["value"])
                    page.wait_for_load_state("networkidle")

                    new_url = page.url

                    # 🔥 Nếu redirect sang URL động
                    if new_url != previous_url:
                        print(f"[NAVIGATION] {previous_url} → {new_url}")

                        current_url = new_url

                        # Invalidate cache
                        dom_cache.pop(current_url, None)

                        # Re-extract DOM page mới
                        dom_elements = extract_dom_from_page(page, allowed_tags=allowed_tags)
                        dom_cache[current_url] = dom_elements

                # ----------------------------
                # VERIFY
                # ----------------------------
                elif action_type == "verify":
                    if selector:
                        page.wait_for_selector(selector)
                    else:
                        # fallback text verify
                        page.get_by_text(target).wait_for()

                else:
                    raise ValueError(f"Unsupported action: {action_type}")

                step_result["actions"].append({
                    "action": action_type,
                    "target": target,
                    "value": value,
                    "selector": selector
                })

            resolved_steps.append(step_result)
        browser.close()

    # 4️⃣ Compact resolved actions for code generation
    actions_compact = compact_actions(resolved_steps)

    # 5️⃣ Generate automation project (AI decides framework + POM)
    generate_automation_project(
        user_request=user_request,
        flow_compact=flow["flow_id"],
        actions_compact=actions_compact,
        output_dir=output_dir
    )

    return {
        "status": "success",
        "output_dir": output_dir,
        "generated_files": list_files(output_dir)
    }

def compact_actions(resolved_steps):
    compact = []

    for step in resolved_steps:
        compact.append({
            "url": step["url"],
            "actions": [
                {
                    "action": a["action"],
                    "selector": a["selector"],
                    "value": a.get("value"),
                }
                for a in step["actions"]
            ],
        })

    return compact
