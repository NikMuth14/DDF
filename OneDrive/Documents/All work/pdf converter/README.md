# PDF to JSON Converter

Extracts sections and subsections from a PDF file as JSON keys, with their content as values.

## How It Works

1. **Text Extraction** — Reads the PDF and extracts text with font size and bold metadata using `pdfplumber`.
2. **Heading Detection** — Automatically detects heading levels by analyzing font sizes (larger = higher level) and bold formatting. Also recognizes numbered headings like `1.1`, `1.1.1`, `Chapter 1`, etc.
3. **Section Tree** — Builds a nested dictionary where each heading becomes a key and its body text becomes the value. Sub-sections are nested inside their parent sections.
4. **JSON Output** — Saves the structured data as a clean JSON file.

## Installation

```bash
pip install -r requirements.txt
```

## Usage

```bash
# Basic usage (outputs to same directory as the PDF)
python pdf_to_json.py input.pdf

# Specify output path
python pdf_to_json.py input.pdf output.json
```

## Output Format

```json
{
  "Chapter 1 Introduction": {
    "_content": "This is the introduction text...",
    "1.1 Background": "Background content here...",
    "1.2 Objectives": {
      "_content": "Main objectives text...",
      "1.2.1 Primary Goals": "Primary goals content...",
      "1.2.2 Secondary Goals": "Secondary goals content..."
    }
  },
  "Chapter 2 Methods": {
    "_content": "Methods overview...",
    "2.1 Data Collection": "Data collection details..."
  }
}
```

- **Section/subsection headings** become dictionary keys.
- **`_content`** holds the body text directly under a heading (when the heading also has sub-sections).
- Sections with only body text (no sub-sections) are flattened to simple `"heading": "content"` pairs.

## Requirements

- Python 3.10+
- `pdfplumber`
