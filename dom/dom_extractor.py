# dom/dom_extractor.py

from typing import Set, List, Dict, Any
from playwright.sync_api import Page


ACTION_TAG_MAP = {
    "fill": {"input", "textarea"},
    "click": {"button", "a"},
    "select": {"select"},
    "verify": {"div", "span", "p", "h1", "h2", "h3", "h4", "h5", "a", "li"}
}

ALLOWED_ATTRS = {
    "id",
    "data-qa",
    "name",
    "type",
    "placeholder",
    "aria-label",
    "role",
    "for",
    "href",
    "value",
    "title",
}


# ---------------------------------------------------
# NEW: Extract DOM from LIVE page (no new browser)
# ---------------------------------------------------

def extract_dom_from_page(
    page: Page,
    allowed_tags: Set[str],
    max_elements: int = 250,
) -> List[Dict[str, Any]]:

    page.wait_for_load_state("networkidle")

    dom = page.evaluate(
        """(params) => {
            const allowedTags = new Set(params.allowedTags);
            const allowedAttrs = new Set(params.allowedAttrs);
            const MAX_ELEMENTS = params.maxElements;

            function getLabelText(el) {
                if (el.labels && el.labels.length > 0) {
                    return el.labels[0].innerText.trim();
                }
                if (el.getAttribute("aria-label")) {
                    return el.getAttribute("aria-label");
                }
                return "";
            }

            const selector = Array.from(allowedTags).join(",");
            let elements = Array.from(document.querySelectorAll(selector));

            elements = elements.slice(0, MAX_ELEMENTS);

            return elements.map(el => {
                const attrs = {};

                for (const attr of el.attributes) {
                    if (allowedAttrs.has(attr.name)) {
                        attrs[attr.name] = attr.value;
                    }
                }

                return {
                    tag: el.tagName.toLowerCase(),
                    text:
                        getLabelText(el) ||
                        el.textContent?.trim().slice(0, 80) ||
                        el.value ||
                        "",
                    attributes: attrs
                };
            }).filter(e => e.text || Object.keys(e.attributes).length > 0);
        }""",
        {
            "allowedTags": list(allowed_tags),
            "allowedAttrs": list(ALLOWED_ATTRS),
            "maxElements": max_elements,
        },
    )

    return dom


def collect_step_tags(actions):
    tags = set()

    for action in actions:
        action_type = action.get("action")
        action_tags = ACTION_TAG_MAP.get(action_type, set())
        tags.update(action_tags)

    return tags or {"input", "button", "a"}
