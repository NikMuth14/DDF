"""
PDF to JSON Converter
Extracts sections and subsections as keys with their content as values.
"""

import re
import json
import sys
import os
from collections import OrderedDict

import pdfplumber


def extract_text_from_pdf(pdf_path: str) -> list[dict]:
    """Extract text with font size metadata from each page of the PDF."""
    all_lines = []

    with pdfplumber.open(pdf_path) as pdf:
        for page_num, page in enumerate(pdf.pages, start=1):
            words = page.extract_words(extra_attrs=["fontname", "size"])
            if not words:
                continue

            # Group words into lines by their vertical position (top coordinate)
            lines_by_top = OrderedDict()
            for word in words:
                top = round(word["top"], 1)
                if not lines_by_top:
                    lines_by_top[top] = []
                else:
                    # Find the closest existing line within a tolerance
                    matched = False
                    for existing_top in lines_by_top:
                        if abs(existing_top - top) < 3:
                            lines_by_top[existing_top].append(word)
                            matched = True
                            break
                    if not matched:
                        lines_by_top[top] = [word]

                if top in lines_by_top and word not in lines_by_top[top]:
                    lines_by_top[top].append(word)

            for top, words_in_line in lines_by_top.items():
                words_in_line.sort(key=lambda w: w["x0"])
                text = " ".join(w["text"] for w in words_in_line)
                sizes = [w["size"] for w in words_in_line]
                avg_size = sum(sizes) / len(sizes) if sizes else 0
                fontnames = [w["fontname"] for w in words_in_line]
                is_bold = any("Bold" in fn or "bold" in fn for fn in fontnames)

                all_lines.append({
                    "text": text.strip(),
                    "size": round(avg_size, 2),
                    "is_bold": is_bold,
                    "page": page_num,
                })

    return all_lines


def classify_heading_level(line: dict, size_levels: list[float]) -> int:
    """
    Classify a line as a heading level based on font size.
    Returns 0 for top-level heading, 1 for sub-heading, 2 for sub-sub-heading, etc.
    Returns -1 if it's body text.
    """
    size = line["size"]
    is_bold = line["is_bold"]

    for level, threshold in enumerate(size_levels):
        if size >= threshold and (is_bold or size > threshold):
            return level
    if is_bold and size >= size_levels[-1] - 1:
        return len(size_levels) - 1
    return -1


def detect_size_levels(lines: list[dict]) -> list[float]:
    """
    Automatically detect font size thresholds for heading levels.
    Returns a list of size thresholds from largest (level 0) to smallest heading size.
    """
    sizes = [line["size"] for line in lines if line["text"].strip()]
    if not sizes:
        return []

    # Count frequency of each rounded size
    size_freq = {}
    for s in sizes:
        rounded = round(s, 1)
        size_freq[rounded] = size_freq.get(rounded, 0) + 1

    # The most frequent size is likely body text
    body_size = max(size_freq, key=size_freq.get)

    # Sizes larger than body text are potential headings
    heading_sizes = sorted(
        [s for s in size_freq if s > body_size],
        reverse=True,
    )

    if not heading_sizes:
        # Fallback: use bold detection with body size as heading
        bold_lines = [l for l in lines if l["is_bold"] and l["text"].strip()]
        if bold_lines:
            bold_sizes = sorted(set(round(l["size"], 1) for l in bold_lines), reverse=True)
            return bold_sizes if bold_sizes else [body_size]
        return [body_size]

    return heading_sizes


def detect_numbered_heading(text: str) -> tuple[int, str] | None:
    """
    Detect numbered headings like '1.', '1.1', '1.1.1', 'Chapter 1', etc.
    Returns (level, cleaned_text) or None.
    """
    text = text.strip()

    # Match patterns like "1.", "1.1", "1.1.1", "1.1.1.1"
    match = re.match(r"^(\d+(?:\.\d+)*)\s*\.?\s+(.+)", text)
    if match:
        numbering = match.group(1)
        level = numbering.count(".")
        return level, text

    # Match "Chapter X" or "Section X"
    match = re.match(r"^(Chapter|Section|Part|Article)\s+\w+[:\.\s]*(.*)$", text, re.IGNORECASE)
    if match:
        return 0, text

    return None


def build_section_tree(lines: list[dict]) -> OrderedDict:
    """
    Build a nested dictionary from lines, using font size and numbering
    to determine section hierarchy.
    """
    size_levels = detect_size_levels(lines)
    body_sizes = [line["size"] for line in lines if line["text"].strip()]
    if not body_sizes:
        return OrderedDict()

    body_size_freq = {}
    for s in body_sizes:
        r = round(s, 1)
        body_size_freq[r] = body_size_freq.get(r, 0) + 1
    body_size = max(body_size_freq, key=body_size_freq.get)

    result = OrderedDict()

    # Stack to track current nesting: list of (level, dict_ref)
    stack = [(-1, result)]

    for line in lines:
        text = line["text"].strip()
        if not text:
            continue

        heading_level = -1

        # Check font-size-based heading
        if size_levels:
            heading_level = classify_heading_level(line, size_levels)

        # Check numbered heading pattern
        numbered = detect_numbered_heading(text)
        if numbered is not None and heading_level == -1:
            heading_level = numbered[0]

        if heading_level >= 0:
            # This is a heading — create a new section
            # Pop stack until we find a parent at a higher level
            while len(stack) > 1 and stack[-1][0] >= heading_level:
                stack.pop()

            parent = stack[-1][1]

            # Handle duplicate keys by appending a suffix
            key = text
            counter = 2
            while key in parent:
                key = f"{text} ({counter})"
                counter += 1

            parent[key] = OrderedDict()
            stack.append((heading_level, parent[key]))
        else:
            # This is body text — append to the current section
            current_dict = stack[-1][1]

            if "_content" not in current_dict:
                current_dict["_content"] = text
            else:
                current_dict["_content"] += "\n" + text

    return result


def clean_output(data):
    """
    Clean the output: convert OrderedDicts to regular dicts,
    and collapse sections that only have _content into simple key-value pairs.
    """
    if isinstance(data, OrderedDict) or isinstance(data, dict):
        cleaned = {}
        for key, value in data.items():
            if key == "_content":
                cleaned[key] = value
            elif isinstance(value, (dict, OrderedDict)):
                child = clean_output(value)
                # If a section only has _content, flatten it
                if isinstance(child, dict) and list(child.keys()) == ["_content"]:
                    cleaned[key] = child["_content"]
                elif isinstance(child, dict) and not child:
                    cleaned[key] = ""
                else:
                    cleaned[key] = child
            else:
                cleaned[key] = value
        return cleaned
    return data


def pdf_to_json(pdf_path: str, output_path: str = None, indent: int = 2) -> dict:
    """
    Convert a PDF file to a JSON structure where sections/subsections
    are keys and their content are values.

    Args:
        pdf_path: Path to the input PDF file.
        output_path: Optional path to save the JSON output. If None, uses the
                     same name as the PDF with a .json extension.
        indent: JSON indentation level.

    Returns:
        The extracted dictionary structure.
    """
    if not os.path.isfile(pdf_path):
        raise FileNotFoundError(f"PDF file not found: {pdf_path}")

    print(f"Reading PDF: {pdf_path}")
    lines = extract_text_from_pdf(pdf_path)
    print(f"Extracted {len(lines)} text lines from {lines[-1]['page'] if lines else 0} page(s)")

    print("Building section tree...")
    raw_tree = build_section_tree(lines)
    cleaned = clean_output(raw_tree)

    if output_path is None:
        output_path = os.path.splitext(pdf_path)[0] + ".json"

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(cleaned, f, indent=indent, ensure_ascii=False)

    print(f"JSON saved to: {output_path}")
    return cleaned


def main():
    if len(sys.argv) < 2:
        print("Usage: python pdf_to_json.py <input.pdf> [output.json]")
        print("\nConverts a PDF file to JSON, extracting sections as keys and content as values.")
        sys.exit(1)

    pdf_path = sys.argv[1]
    output_path = sys.argv[2] if len(sys.argv) > 2 else None

    result = pdf_to_json(pdf_path, output_path)

    # Print a summary
    def count_keys(d, depth=0):
        count = 0
        for k, v in d.items():
            if k != "_content":
                count += 1
                if isinstance(v, dict):
                    count += count_keys(v, depth + 1)
        return count

    total_sections = count_keys(result)
    print(f"\nExtracted {total_sections} sections/subsections.")


if __name__ == "__main__":
    main()
