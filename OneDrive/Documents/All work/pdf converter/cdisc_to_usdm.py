"""
CDISC Protocol JSON to USDM v4 Converter

Converts the extracted CDISC_Pilot_Study.json (from pdf_to_json.py) into
a USDM (Unified Study Definitions Model) v4 compliant JSON structure,
using the USDM_API.json OpenAPI schema as the template.
"""

import json
import sys
import os
import re
import uuid


def gen_id() -> str:
    """Generate a unique UUID string."""
    return str(uuid.uuid4())


def make_code(code: str, decode: str, code_system: str = "CDISC",
              code_system_version: str = "2024-09-27") -> dict:
    """Create a USDM Code object."""
    return {
        "id": gen_id(),
        "code": code,
        "codeSystem": code_system,
        "codeSystemVersion": code_system_version,
        "decode": decode,
        "instanceType": "Code"
    }


def make_alias_code(code: str, decode: str, code_system: str = "CDISC",
                    code_system_version: str = "2024-09-27") -> dict:
    """Create a USDM AliasCode object."""
    return {
        "id": gen_id(),
        "standardCode": make_code(code, decode, code_system, code_system_version),
        "standardCodeAliases": [],
        "instanceType": "AliasCode"
    }


def make_quantity(value: float, unit: str = "participants") -> dict:
    """Create a USDM Quantity object."""
    return {
        "id": gen_id(),
        "value": value,
        "unit": make_code(unit, unit),
        "instanceType": "Quantity"
    }


# ---------------------------------------------------------------------------
# Helper: extract text content from a CDISC JSON node
# ---------------------------------------------------------------------------

def get_text(node) -> str:
    """Recursively extract all text content from a CDISC JSON node."""
    if isinstance(node, str):
        return node.strip()
    if isinstance(node, dict):
        parts = []
        if "_content" in node:
            parts.append(node["_content"].strip())
        for key, val in node.items():
            if key == "_content":
                continue
            child_text = get_text(val)
            if child_text:
                parts.append(child_text)
        return "\n".join(parts)
    return ""


def clean_section_name(name: str) -> str:
    """Remove TOC dots and page numbers from section names."""
    cleaned = re.sub(r'\.{2,}[\d\s]*$', '', name).strip()
    cleaned = re.sub(r'\s*\(\d+\)$', '', cleaned).strip()
    return cleaned


def find_section(data: dict, pattern: str) -> tuple[str | None, any]:
    """
    Search for a section key matching a regex pattern in the CDISC JSON.
    Prefers content-bearing sections over empty TOC entries.
    Returns (key, value) or (None, None).
    """
    # First pass: find all matches, prefer ones with actual content
    best_match = (None, None)
    for key, val in data.items():
        # Skip TOC entries (contain long runs of dots)
        if re.search(r'\.{5,}', key):
            continue
        clean_key = clean_section_name(key)
        if re.search(pattern, clean_key, re.IGNORECASE):
            has_content = (
                (isinstance(val, str) and val.strip()) or
                (isinstance(val, dict) and val)
            )
            if has_content:
                return key, val
            if best_match[0] is None:
                best_match = (key, val)
        if isinstance(val, dict):
            result = find_section(val, pattern)
            if result[0] is not None:
                return result
    return best_match


def find_all_sections(data: dict, pattern: str) -> list[tuple[str, any]]:
    """Find all sections matching a pattern."""
    results = []
    for key, val in data.items():
        clean_key = clean_section_name(key)
        if re.search(pattern, clean_key, re.IGNORECASE):
            results.append((key, val))
        if isinstance(val, dict):
            results.extend(find_all_sections(val, pattern))
    return results


# ---------------------------------------------------------------------------
# Extract structured data from the CDISC protocol JSON
# ---------------------------------------------------------------------------

def extract_study_metadata(cdisc: dict) -> dict:
    """Extract high-level study metadata."""
    meta = {
        "protocolId": "H2Q-MC-LZZT(c)",
        "studyName": "H2Q-MC-LZZT",
        "drugName": "Xanomeline (LY246708)",
        "fullTitle": "Safety and Efficacy of the Xanomeline Transdermal Therapeutic System (TTS) in Patients with Mild to Moderate Alzheimer's Disease",
        "sponsor": "Eli Lilly and Company",
        "indication": "Mild to Moderate Alzheimer's Disease",
        "phase": "Phase III",
        "studyType": "Interventional",
    }
    return meta


def extract_objectives(cdisc: dict) -> list[dict]:
    """Extract primary and secondary objectives."""
    objectives = []

    _, obj_section = find_section(cdisc, r"^2\.\s*Objectives$")
    if not obj_section or not isinstance(obj_section, dict):
        return objectives

    _, primary = find_section(obj_section, r"Primary Objectives")
    if primary:
        text = get_text(primary)
        objectives.append({
            "name": "Primary Objective",
            "text": text,
            "level": "primary"
        })

    _, secondary = find_section(obj_section, r"Secondary Objectives")
    if secondary:
        text = get_text(secondary)
        objectives.append({
            "name": "Secondary Objective",
            "text": text,
            "level": "secondary"
        })

    return objectives


def extract_eligibility_criteria(cdisc: dict) -> dict:
    """Extract inclusion and exclusion criteria."""
    criteria = {"inclusion": [], "exclusion": []}

    _, inc_section = find_section(cdisc, r"Inclusion Criteria")
    if inc_section:
        text = get_text(inc_section)
        items = re.split(r'\[(\d+)\]', text)
        for i in range(1, len(items), 2):
            num = items[i]
            desc = items[i + 1].strip() if i + 1 < len(items) else ""
            desc = re.sub(r'\n+', ' ', desc).strip()
            if desc:
                criteria["inclusion"].append({
                    "identifier": f"I{num}",
                    "name": f"Inclusion Criterion {num}",
                    "text": desc
                })
        if not criteria["inclusion"] and text:
            criteria["inclusion"].append({
                "identifier": "I1",
                "name": "Inclusion Criteria",
                "text": text
            })

    _, exc_section = find_section(cdisc, r"Exclusion Criteria")
    if exc_section:
        text = get_text(exc_section)
        items = re.split(r'\[(\d+\w?)\]', text)
        for i in range(1, len(items), 2):
            num = items[i]
            desc = items[i + 1].strip() if i + 1 < len(items) else ""
            desc = re.sub(r'\n+', ' ', desc).strip()
            if desc:
                criteria["exclusion"].append({
                    "identifier": f"E{num}",
                    "name": f"Exclusion Criterion {num}",
                    "text": desc
                })
        if not criteria["exclusion"] and text:
            criteria["exclusion"].append({
                "identifier": "E1",
                "name": "Exclusion Criteria",
                "text": text
            })

    return criteria


def extract_study_design_info(cdisc: dict) -> dict:
    """Extract study design details."""
    info = {
        "summary": "",
        "blinding": "",
        "arms": [],
        "sample_size": "",
        "duration": "26 weeks",
    }

    _, summary = find_section(cdisc, r"Summary of Study Design")
    if summary:
        info["summary"] = get_text(summary)

    _, blinding = find_section(cdisc, r"Blinding")
    if blinding:
        info["blinding"] = get_text(blinding)

    _, sample = find_section(cdisc, r"Sample Size")
    if sample:
        info["sample_size"] = get_text(sample)

    info["arms"] = [
        {"name": "Placebo", "description": "Placebo TTS"},
        {"name": "Xanomeline Low Dose", "description": "50 cm2 TTS Formulation E, 54 mg xanomeline"},
        {"name": "Xanomeline High Dose", "description": "75 cm2 TTS Formulation E, 81 mg xanomeline"},
    ]

    return info


def extract_narrative_sections(cdisc: dict, prefix: str = "") -> list[dict]:
    """
    Flatten the CDISC JSON into a list of narrative content items,
    one per section/subsection.
    """
    items = []
    for key, val in cdisc.items():
        if key == "_content":
            continue
        clean_key = clean_section_name(key)
        if not clean_key:
            continue

        # Skip TOC-like entries (contain lots of dots)
        if re.search(r'\.{5,}', key):
            continue
        # Skip page headers
        if re.match(r'^(Section Page|Xanomeline \(LY246708\))', clean_key):
            continue

        section_path = f"{prefix}/{clean_key}" if prefix else clean_key
        text = ""
        if isinstance(val, str):
            text = val.strip()
        elif isinstance(val, dict):
            text = val.get("_content", "").strip()

        if text or isinstance(val, dict):
            items.append({
                "name": clean_key,
                "text": text if text else "(see subsections)",
                "path": section_path,
            })

        if isinstance(val, dict):
            items.extend(extract_narrative_sections(val, section_path))

    return items


# ---------------------------------------------------------------------------
# Build the USDM v4 JSON structure
# ---------------------------------------------------------------------------

def build_usdm(cdisc: dict) -> dict:
    """Build the complete USDM v4 Wrapper-Input structure."""

    meta = extract_study_metadata(cdisc)
    objectives_data = extract_objectives(cdisc)
    criteria_data = extract_eligibility_criteria(cdisc)
    design_info = extract_study_design_info(cdisc)
    narrative_sections = extract_narrative_sections(cdisc)

    # --- Organization (Sponsor) ---
    sponsor_org_id = gen_id()
    sponsor_org = {
        "id": sponsor_org_id,
        "name": meta["sponsor"],
        "type": make_code("C70793", "Sponsor", "NCI Thesaurus", "24.04e"),
        "identifierScheme": "DUNS",
        "identifier": "006285011",
        "legalAddress": None,
        "instanceType": "Organization"
    }

    # --- Study Identifier ---
    study_identifier = {
        "id": gen_id(),
        "text": meta["protocolId"],
        "scopeId": sponsor_org_id,
        "instanceType": "StudyIdentifier"
    }

    # --- Study Titles ---
    titles = [
        {
            "id": gen_id(),
            "text": meta["fullTitle"],
            "type": make_code("C99905x1", "Official Study Title"),
            "instanceType": "StudyTitle"
        },
        {
            "id": gen_id(),
            "text": f"Protocol {meta['protocolId']}",
            "type": make_code("C99905x2", "Brief Study Title"),
            "instanceType": "StudyTitle"
        },
    ]

    # --- Objectives ---
    objectives = []
    for obj in objectives_data:
        level_code = "C98772" if obj["level"] == "primary" else "C98781"
        level_decode = "Primary" if obj["level"] == "primary" else "Secondary"
        objectives.append({
            "id": gen_id(),
            "name": obj["name"],
            "text": obj["text"],
            "level": make_code(level_code, level_decode),
            "endpoints": [],
            "instanceType": "Objective"
        })

    # --- Indication ---
    indication = {
        "id": gen_id(),
        "name": meta["indication"],
        "description": "Probable mild to moderate Alzheimer's Disease as defined by NINCDS/ADRDA guidelines",
        "codes": [
            make_code("26929004", "Alzheimer's disease", "SNOMED CT", "2024-01-01")
        ],
        "isRareDisease": False,
        "instanceType": "Indication"
    }

    # --- Study Arms ---
    arm_ids = {}
    arms = []
    for arm_info in design_info["arms"]:
        arm_id = gen_id()
        arm_ids[arm_info["name"]] = arm_id
        arm_type_code = "C174266" if arm_info["name"] == "Placebo" else "C174267"
        arm_type_decode = "Placebo Comparator Arm" if arm_info["name"] == "Placebo" else "Experimental Arm"
        arms.append({
            "id": arm_id,
            "name": arm_info["name"],
            "description": arm_info["description"],
            "type": make_code(arm_type_code, arm_type_decode),
            "dataOriginDescription": "CRF",
            "dataOriginType": make_code("C174254", "Collected"),
            "instanceType": "StudyArm"
        })

    # --- Study Epochs ---
    epoch_ids = {}
    epochs_data = [
        ("Screening", "C98779", "Screening Epoch"),
        ("Run-in", "C161382", "Run-in Epoch"),
        ("Treatment", "C98780", "Treatment Epoch"),
        ("Follow-up", "C99158", "Follow-up Epoch"),
    ]
    epochs = []
    prev_epoch_id = None
    for epoch_name, code, decode in epochs_data:
        eid = gen_id()
        epoch_ids[epoch_name] = eid
        epoch = {
            "id": eid,
            "name": epoch_name,
            "type": make_code(code, decode),
            "previousId": prev_epoch_id,
            "nextId": None,
            "instanceType": "StudyEpoch"
        }
        if prev_epoch_id and epochs:
            epochs[-1]["nextId"] = eid
        epochs.append(epoch)
        prev_epoch_id = eid

    # --- Study Cells (arm x epoch matrix) ---
    study_cells = []
    for arm_name, arm_id in arm_ids.items():
        for epoch_name, epoch_id in epoch_ids.items():
            study_cells.append({
                "id": gen_id(),
                "armId": arm_id,
                "epochId": epoch_id,
                "elementIds": [],
                "instanceType": "StudyCell"
            })

    # --- Population ---
    population = {
        "id": gen_id(),
        "name": "Study Population",
        "description": "Patients with probable mild to moderate Alzheimer's Disease, MMSE 10-23, age >= 50",
        "includesHealthySubjects": False,
        "plannedEnrollmentNumber": make_quantity(300),
        "plannedCompletionNumber": None,
        "plannedSex": [
            make_code("C16576", "Female"),
            make_code("C20197", "Male"),
        ],
        "instanceType": "StudyDesignPopulation"
    }

    # --- Eligibility Criteria ---
    eligibility_criterion_items = []
    eligibility_criteria = []

    for inc in criteria_data["inclusion"]:
        item_id = gen_id()
        eligibility_criterion_items.append({
            "id": item_id,
            "name": inc["name"],
            "text": inc["text"],
            "instanceType": "EligibilityCriterionItem"
        })
        eligibility_criteria.append({
            "id": gen_id(),
            "name": inc["name"],
            "category": make_code("C25532", "Inclusion"),
            "identifier": inc["identifier"],
            "criterionItemId": item_id,
            "instanceType": "EligibilityCriterion"
        })

    for exc in criteria_data["exclusion"]:
        item_id = gen_id()
        eligibility_criterion_items.append({
            "id": item_id,
            "name": exc["name"],
            "text": exc["text"],
            "instanceType": "EligibilityCriterionItem"
        })
        eligibility_criteria.append({
            "id": gen_id(),
            "name": exc["name"],
            "category": make_code("C25370", "Exclusion"),
            "identifier": exc["identifier"],
            "criterionItemId": item_id,
            "instanceType": "EligibilityCriterion"
        })

    # --- Narrative Content Items (all protocol sections) ---
    narrative_content_items = []
    for section in narrative_sections:
        narrative_content_items.append({
            "id": gen_id(),
            "name": section["name"],
            "text": section["text"],
            "instanceType": "NarrativeContentItem"
        })

    # --- Interventional Study Design ---
    study_design = {
        "id": gen_id(),
        "name": "LZZT Study Design",
        "description": design_info["summary"][:500] if design_info["summary"] else None,
        "studyType": make_code("C98388", "Interventional"),
        "studyPhase": make_alias_code("C49686", "Phase III Trial"),
        "therapeuticAreas": [
            make_code("C71332", "Neurology")
        ],
        "characteristics": [
            make_code("C82639", "Randomized"),
            make_code("C15228", "Double Blind"),
            make_code("C82637", "Parallel Study"),
            make_code("C49648", "Placebo Controlled"),
        ],
        "arms": arms,
        "studyCells": study_cells,
        "rationale": design_info["summary"][:1000] if design_info["summary"] else "See protocol Section 3.2",
        "epochs": epochs,
        "elements": [],
        "indications": [indication],
        "objectives": objectives,
        "population": population,
        "eligibilityCriteria": eligibility_criteria,
        "model": make_code("C82639", "Parallel"),
        "blindingSchema": make_alias_code("C15228", "Double Blind"),
        "instanceType": "InterventionalStudyDesign"
    }

    # --- Study Definition Document ---
    doc_version_id = gen_id()
    study_def_doc = {
        "id": gen_id(),
        "name": "Protocol H2Q-MC-LZZT(c)",
        "label": "Clinical Study Protocol",
        "description": meta["fullTitle"],
        "language": make_code("en", "English", "ISO 639-1", "2002"),
        "type": make_code("C70817", "Protocol", "NCI Thesaurus", "24.04e"),
        "templateName": "ICH M11",
        "versions": [
            {
                "id": doc_version_id,
                "versionNumber": "c",
                "status": make_code("C132296", "Final"),
                "instanceType": "StudyDefinitionDocumentVersion"
            }
        ],
        "instanceType": "StudyDefinitionDocument"
    }

    # --- Study Version ---
    study_version = {
        "id": gen_id(),
        "versionIdentifier": "c",
        "rationale": "Protocol version c - Safety and Efficacy of Xanomeline TTS in Alzheimer's Disease",
        "documentVersionIds": [doc_version_id],
        "studyIdentifiers": [study_identifier],
        "titles": titles,
        "studyDesigns": [study_design],
        "eligibilityCriterionItems": eligibility_criterion_items,
        "narrativeContentItems": narrative_content_items,
        "organizations": [sponsor_org],
        "businessTherapeuticAreas": [
            make_code("C71332", "Neurology")
        ],
        "instanceType": "StudyVersion"
    }

    # --- Study ---
    study = {
        "id": gen_id(),
        "name": meta["studyName"],
        "description": meta["fullTitle"],
        "label": f"{meta['drugName']} - {meta['protocolId']}",
        "versions": [study_version],
        "documentedBy": [study_def_doc],
        "instanceType": "Study"
    }

    # --- Wrapper ---
    wrapper = {
        "study": study,
        "usdmVersion": "4.0.0",
        "systemName": "CDISC-to-USDM Converter",
        "systemVersion": "1.0.0"
    }

    return wrapper


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def convert(input_path: str, output_path: str = None) -> dict:
    """Convert a CDISC protocol JSON to USDM v4 format."""
    if not os.path.isfile(input_path):
        raise FileNotFoundError(f"Input file not found: {input_path}")

    print(f"Reading CDISC JSON: {input_path}")
    with open(input_path, "r", encoding="utf-8") as f:
        cdisc = json.load(f)

    print("Building USDM v4 structure...")
    usdm = build_usdm(cdisc)

    if output_path is None:
        base = os.path.splitext(input_path)[0]
        output_path = f"{base}_USDM.json"

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(usdm, f, indent=2, ensure_ascii=False)

    # Summary stats
    study = usdm["study"]
    version = study["versions"][0]
    design = version["studyDesigns"][0]
    n_objectives = len(design.get("objectives", []))
    n_criteria = len(design.get("eligibilityCriteria", []))
    n_arms = len(design.get("arms", []))
    n_epochs = len(design.get("epochs", []))
    n_narrative = len(version.get("narrativeContentItems", []))

    print(f"\nUSDM v4 JSON saved to: {output_path}")
    print(f"  Study: {study['name']}")
    print(f"  Objectives: {n_objectives}")
    print(f"  Eligibility Criteria: {n_criteria}")
    print(f"  Study Arms: {n_arms}")
    print(f"  Epochs: {n_epochs}")
    print(f"  Narrative Content Items: {n_narrative}")

    return usdm


def main():
    if len(sys.argv) < 2:
        print("Usage: python cdisc_to_usdm.py <CDISC_input.json> [output_USDM.json]")
        print("\nConverts a CDISC protocol JSON to USDM v4 format.")
        sys.exit(1)

    input_path = sys.argv[1]
    output_path = sys.argv[2] if len(sys.argv) > 2 else None
    convert(input_path, output_path)


if __name__ == "__main__":
    main()
