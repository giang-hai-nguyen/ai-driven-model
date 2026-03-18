import re


def parse_flow_markdown(content: str) -> list:
    flows = []
    current_flow = None
    current_step = None

    lines = content.splitlines()

    for raw_line in lines:
        line = raw_line.strip()

        # =====================================================
        # 1️⃣ Detect FLOW_ID
        # =====================================================
        flow_match = re.match(
            r"#\s*FLOW_ID\s*:\s*(.+)",
            line,
            re.IGNORECASE
        )

        if flow_match:
            # Flush previous step
            if current_step and current_flow:
                current_flow["steps"].append(current_step)
                current_step = None

            # Flush previous flow
            if current_flow:
                flows.append(current_flow)

            current_flow = {
                "flow_id": flow_match.group(1).strip(),
                "description": None,
                "steps": []
            }
            continue

        # =====================================================
        # 2️⃣ Description
        # =====================================================
        desc_match = re.match(r"Description:\s*(.+)", line, re.IGNORECASE)
        if desc_match and current_flow:
            current_flow["description"] = desc_match.group(1).strip()
            continue

        # =====================================================
        # 3️⃣ Detect STEP
        # =====================================================
        step_match = re.match(
            r"##\s*STEP\s*\d+\s*:\s*(.+)",
            line,
            re.IGNORECASE
        )

        if step_match:
            # Flush previous step
            if current_step and current_flow:
                current_flow["steps"].append(current_step)

            current_step = {
                "name": step_match.group(1).strip(),
                "url": None,
                "actions": []
            }
            continue

        # =====================================================
        # 4️⃣ Target URL
        # =====================================================
        url_match = re.match(
            r"-?\s*Target URL\s*:\s*User is at\s+(.+)",
            line,
            re.IGNORECASE
        )

        if url_match and current_step:
            current_step["url"] = url_match.group(1).strip()
            continue

        # =====================================================
        # 5️⃣ Action line
        # =====================================================
        action_match = re.match(
            r"-\s*Action:\s*`(.+?)`\s*\|\s*Target:\s*(.+?)(?:\s*\|\s*Value:\s*\"(.+?)\")?$",
            line
        )

        if action_match and current_step:
            current_step["actions"].append({
                "action": action_match.group(1).strip().lower(),
                "target": action_match.group(2).strip(),
                "value": action_match.group(3).strip() if action_match.group(3) else None
            })
            continue

    # =====================================================
    # 6️⃣ Final Flush
    # =====================================================
    if current_step and current_flow:
        current_flow["steps"].append(current_step)

    if current_flow:
        flows.append(current_flow)

    return flows
