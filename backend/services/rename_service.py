import re


def parse_template_fields(template):
    """Extract all field placeholders from template.
    Returns list of (full_key, display_key) tuples.
    e.g. '{条码编号（前面部分）}' -> ('条码编号（前面部分）', '条码编号')
    e.g. '{发货日期}' -> ('发货日期', '发货日期')
    e.g. '{条码编号|before: }' -> ('条码编号|before: ', '条码编号')
    """
    fields = []
    for m in re.finditer(r"\{([^}]+)\}", template):
        placeholder = m.group(1)
        # Split by | for modifier syntax
        if "|" in placeholder:
            base = placeholder.split("|", 1)[0].strip()
            fields.append((placeholder, base))
        else:
            # Check for Chinese parentheses as description
            # e.g. 条码编号（前面部分）-> base=条码编号, desc=前面部分
            match = re.match(r"^(.+?)[（(](.+?)[）)]$", placeholder)
            if match:
                base = match.group(1).strip()
                fields.append((placeholder, base))
            else:
                fields.append((placeholder, placeholder))
    return fields


def build_llm_prompt(template):
    """Build LLM system prompt dynamically from template fields.
    Includes parenthetical descriptions as extraction instructions.
    """
    fields = parse_template_fields(template)
    if not fields:
        return None

    # Build JSON schema with full placeholder as key (includes descriptions)
    schema_parts = []
    for full_key, base_key in fields:
        schema_parts.append(f'  "{full_key}": ""')

    schema = "{\n" + ",\n".join(schema_parts) + "\n}"

    prompt = f"""你是一个图片信息提取助手。用户会给你一张图片，你需要从中提取以下信息并以JSON格式返回：
{schema}
括号中的内容是对该字段的提取说明，请按照说明提取。如果某项信息在图片中找不到，对应值留空字符串。只返回JSON，不要返回其他内容。"""
    return prompt


def parse_modifier(placeholder):
    """Parse modifier from placeholder. Returns (field_name, modifier_func).
    Supported modifiers:
      |before:X  - take part before first X
      |after:X   - take part after first X
      |nosymbols - remove all non-alphanumeric/CJK characters
    """
    if "|" not in placeholder:
        return placeholder, None

    parts = placeholder.split("|", 1)
    field_name = parts[0].strip()
    modifier_str = parts[1]

    if modifier_str.startswith("before:"):
        sep = modifier_str[7:]
        return field_name, lambda v: v.split(sep)[0].strip() if sep in v else v
    elif modifier_str.startswith("after:"):
        sep = modifier_str[6:]
        return field_name, lambda v: v.split(sep, 1)[1].strip() if sep in v else v
    elif modifier_str.strip() == "nosymbols":
        return field_name, lambda v: re.sub(r'[^\w\u4e00-\u9fff]', '', v)

    return field_name, None


def apply_format(fields, template):
    """Replace {key} and {key|modifier} and {key（说明）} placeholders.
    
    Steps:
    1. Match template placeholders to LLM response keys
    2. Apply modifiers if present
    3. Clean up unsafe filename characters
    """
    # Build mapping from template placeholder -> value
    placeholder_values = {}
    for m in re.finditer(r"\{([^}]+)\}", template):
        placeholder = m.group(1)

        if "|" in placeholder:
            # Pipe modifier syntax: {field|modifier}
            field_name, modifier_func = parse_modifier(placeholder)
            value = fields.get(field_name, "") or fields.get(placeholder, "") or ""
            value = str(value)
            if modifier_func:
                value = modifier_func(value)
            placeholder_values[placeholder] = value
        else:
            # Check for Chinese parentheses description: {field（desc）}
            match = re.match(r"^(.+?)[（(](.+?)[）)]$", placeholder)
            if match:
                full_key = placeholder  # LLM returns with full key including description
                base_key = match.group(1).strip()
                # Try full key first (LLM might use it), then base key
                value = fields.get(full_key, "") or fields.get(base_key, "") or ""
                placeholder_values[placeholder] = str(value)
            else:
                # Simple field: {field}
                value = fields.get(placeholder, "") or ""
                placeholder_values[placeholder] = str(value)

    # Do replacement
    result = template
    for placeholder, value in placeholder_values.items():
        result = result.replace(f"{{{placeholder}}}", value)

    # Replace file-system-unsafe characters
    result = result.replace("/", "-").replace("\\", "-").replace(":", "-")
    result = re.sub(r'[<>"|?*]', '', result)
    # Clean up consecutive separators
    result = re.sub(r"([-_])\1+", r"\1", result)
    # Remove leading/trailing separators
    result = result.strip("-_")
    return result


def generate_new_filename(original_name, fields, template, extension=None):
    """Generate new filename based on format template and recognized fields."""
    new_basename = apply_format(fields, template)
    if not new_basename:
        new_basename = original_name.rsplit(".", 1)[0]

    if extension:
        return f"{new_basename}.{extension}"
    else:
        ext = original_name.rsplit(".", 1)[-1] if "." in original_name else ""
        return f"{new_basename}.{ext}" if ext else new_basename
