from playwright.sync_api import Page, TimeoutError


def execute_action(page: Page, action_type: str, selector: dict, value=None):
    locator = build_locator(page, selector)

    if action_type == "fill":
        locator.fill(value)

    elif action_type in {"click", "submit"}:
        locator.click()

    elif action_type == "verify":
        locator.wait_for()


def build_locator(page: Page, selector: dict):
    t = selector["type"]

    if t == "role":
        try:
            return page.get_by_role(
                selector["role"],
                name=selector.get("name"),
                exact=True
            )
        except:
            return page.get_by_role(selector["role"])

    elif t == "text":
        return page.get_by_text(selector["value"])

    elif t == "placeholder":
        return page.get_by_placeholder(selector["value"])

    elif t == "css":
        return page.locator(selector["value"])

    raise ValueError(f"Unsupported selector type: {t}")
