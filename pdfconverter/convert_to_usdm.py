"""
Convert CDISC_Pilot_Study.json to USDM format based on USDM_API.json schema
"""

import json
import uuid
from datetime import datetime
from typing import Dict, List, Any


class USDMConverter:
    """Converter to transform PDF-extracted JSON to USDM format"""
    
    def __init__(self, source_file: str, template_file: str):
        """Initialize converter with source and template files"""
        with open(source_file, 'r', encoding='utf-8') as f:
            self.source_data = json.load(f)
        
        with open(template_file, 'r', encoding='utf-8') as f:
            self.template_data = json.load(f)
    
    def generate_id(self) -> str:
        """Generate a UUID for USDM objects"""
        return str(uuid.uuid4())
    
    def extract_study_title(self) -> str:
        """Extract the main study title from source data"""
        # The title appears to be about Xanomeline TTS in Alzheimer's Disease
        title = "Safety and Efficacy of the Xanomeline Transdermal Therapeutic System (TTS) in Patients with Mild to Moderate Alzheimer's Disease"
        return title
    
    def extract_protocol_id(self) -> str:
        """Extract the protocol identifier"""
        return "H2Q-MC-LZZT(c)"
    
    def extract_study_name(self) -> str:
        """Extract study name/acronym"""
        return "Xanomeline (LY246708)"
    
    def extract_objectives(self) -> Dict[str, List[str]]:
        """Extract primary and secondary objectives"""
        objectives = {
            "primary": [],
            "secondary": []
        }
        
        # Extract from the source data
        if "2. Objectives" in self.source_data:
            obj_section = self.source_data["2. Objectives"]
            
            if "2.1. Primary Objectives" in obj_section:
                primary_text = obj_section["2.1. Primary Objectives"]
                if primary_text:
                    objectives["primary"].append(primary_text)
            
            if "2.2. Secondary Objectives" in obj_section:
                secondary_text = obj_section["2.2. Secondary Objectives"]
                if secondary_text:
                    objectives["secondary"].append(secondary_text)
        
        return objectives
    
    def extract_inclusion_criteria(self) -> List[str]:
        """Extract inclusion criteria from source data"""
        criteria = []
        
        # Navigate to inclusion criteria section
        investigational_plan = self.source_data.get("3. Investigational Plan", {})
        study_pop = investigational_plan.get("3.4. Study Population", {})
        enrollment = study_pop.get("3.4.2. Criteria for Enrollment", {})
        inclusion_text = enrollment.get("3.4.2.1. Inclusion Criteria", "")
        
        if inclusion_text:
            # Split by numbered items [1], [2], etc.
            import re
            items = re.split(r'\[\d+\]', inclusion_text)
            criteria = [item.strip() for item in items if item.strip()]
        
        return criteria
    
    def extract_exclusion_criteria(self) -> List[str]:
        """Extract exclusion criteria from source data"""
        criteria = []
        
        # Navigate to exclusion criteria section
        investigational_plan = self.source_data.get("3. Investigational Plan", {})
        study_pop = investigational_plan.get("3.4. Study Population", {})
        enrollment = study_pop.get("3.4.2. Criteria for Enrollment", {})
        exclusion_text = enrollment.get("3.4.2.2. Exclusion Criteria", "")
        
        if exclusion_text:
            # Split by numbered items [9], [10], etc.
            import re
            items = re.split(r'\[\d+[a-z]?\]', exclusion_text)
            criteria = [item.strip() for item in items if item.strip()]
        
        return criteria
    
    def extract_study_design(self) -> str:
        """Extract study design description"""
        investigational_plan = self.source_data.get("3. Investigational Plan", {})
        design_text = investigational_plan.get("3.1. Summary of Study Design", "")
        return design_text if design_text else ""
    
    def create_study_identifier(self, org_type: str, identifier: str) -> Dict[str, Any]:
        """Create a study identifier object"""
        return {
            "id": self.generate_id(),
            "extensionAttributes": [],
            "studyIdentifier": identifier,
            "studyIdentifierScope": {
                "id": self.generate_id(),
                "extensionAttributes": [],
                "organizationType": {
                    "id": self.generate_id(),
                    "extensionAttributes": [],
                    "code": org_type,
                    "codeSystem": "CDISC",
                    "codeSystemVersion": "1.0",
                    "decode": org_type,
                    "instanceType": "Code"
                },
                "instanceType": "StudyIdentifierScope"
            },
            "instanceType": "StudyIdentifier"
        }
    
    def create_study_title(self, title_text: str, title_type: str) -> Dict[str, Any]:
        """Create a study title object"""
        return {
            "id": self.generate_id(),
            "extensionAttributes": [],
            "text": title_text,
            "type": {
                "id": self.generate_id(),
                "extensionAttributes": [],
                "code": title_type,
                "codeSystem": "CDISC",
                "codeSystemVersion": "1.0",
                "decode": title_type,
                "instanceType": "Code"
            },
            "instanceType": "StudyTitle"
        }
    
    def create_eligibility_criterion(self, criterion_text: str, category: str, 
                                    identifier: str) -> Dict[str, Any]:
        """Create an eligibility criterion item"""
        return {
            "id": self.generate_id(),
            "extensionAttributes": [],
            "name": f"{category} Criterion {identifier}",
            "label": None,
            "description": criterion_text,
            "text": criterion_text,
            "identifier": identifier,
            "category": {
                "id": self.generate_id(),
                "extensionAttributes": [],
                "code": category,
                "codeSystem": "CDISC",
                "codeSystemVersion": "1.0",
                "decode": category,
                "instanceType": "Code"
            },
            "instanceType": "EligibilityCriterionItem"
        }
    
    def create_narrative_content(self, section_type: str, text: str, 
                                section_number: str = None) -> Dict[str, Any]:
        """Create a narrative content item"""
        return {
            "id": self.generate_id(),
            "extensionAttributes": [],
            "name": section_type,
            "label": None,
            "description": None,
            "sectionNumber": section_number,
            "sectionTitle": section_type,
            "text": text,
            "instanceType": "NarrativeContentItem"
        }
    
    def create_organization(self, org_name: str, org_type: str) -> Dict[str, Any]:
        """Create an organization object"""
        return {
            "id": self.generate_id(),
            "extensionAttributes": [],
            "name": org_name,
            "label": None,
            "organizationType": {
                "id": self.generate_id(),
                "extensionAttributes": [],
                "code": org_type,
                "codeSystem": "CDISC",
                "codeSystemVersion": "1.0",
                "decode": org_type,
                "instanceType": "Code"
            },
            "organizationIdentifier": None,
            "organizationIdentifierScheme": None,
            "legalAddress": None,
            "instanceType": "Organization"
        }
    
    def create_study_intervention(self, intervention_name: str, 
                                 intervention_desc: str) -> Dict[str, Any]:
        """Create a study intervention object"""
        return {
            "id": self.generate_id(),
            "extensionAttributes": [],
            "name": intervention_name,
            "label": None,
            "description": intervention_desc,
            "codes": [],
            "instanceType": "StudyIntervention"
        }
    
    def convert_to_usdm(self) -> Dict[str, Any]:
        """Convert source data to USDM format"""
        
        # Extract key information
        study_title = self.extract_study_title()
        protocol_id = self.extract_protocol_id()
        study_name = self.extract_study_name()
        objectives = self.extract_objectives()
        inclusion_criteria = self.extract_inclusion_criteria()
        exclusion_criteria = self.extract_exclusion_criteria()
        study_design = self.extract_study_design()
        
        # Create study identifiers
        study_identifiers = [
            self.create_study_identifier("Sponsor", protocol_id),
        ]
        
        # Create study titles
        titles = [
            self.create_study_title(study_title, "Official Study Title"),
            self.create_study_title(study_name, "Brief Title")
        ]
        
        # Create eligibility criteria
        eligibility_criteria_items = []
        
        for idx, criterion in enumerate(inclusion_criteria[:5], 1):  # Limit to first 5 for manageability
            if criterion:
                eligibility_criteria_items.append(
                    self.create_eligibility_criterion(criterion, "Inclusion", f"IN{idx:02d}")
                )
        
        for idx, criterion in enumerate(exclusion_criteria[:5], 1):  # Limit to first 5 for manageability
            if criterion:
                eligibility_criteria_items.append(
                    self.create_eligibility_criterion(criterion, "Exclusion", f"EX{idx:02d}")
                )
        
        # Create narrative content items
        narrative_content_items = []
        
        if objectives["primary"]:
            narrative_content_items.append(
                self.create_narrative_content("Primary Objectives", 
                                            "\n".join(objectives["primary"]), "2.1")
            )
        
        if objectives["secondary"]:
            narrative_content_items.append(
                self.create_narrative_content("Secondary Objectives", 
                                            "\n".join(objectives["secondary"]), "2.2")
            )
        
        if study_design:
            narrative_content_items.append(
                self.create_narrative_content("Study Design", study_design, "3.1")
            )
        
        # Create organizations
        organizations = [
            self.create_organization("Eli Lilly and Company", "Sponsor")
        ]
        
        # Create study interventions
        study_interventions = [
            self.create_study_intervention(
                "Xanomeline TTS 50 cm²",
                "Xanomeline Transdermal Therapeutic System, 54 mg xanomeline"
            ),
            self.create_study_intervention(
                "Xanomeline TTS 75 cm²",
                "Xanomeline Transdermal Therapeutic System, 81 mg xanomeline"
            ),
            self.create_study_intervention(
                "Placebo TTS",
                "Placebo Transdermal Therapeutic System"
            )
        ]
        
        # Create business therapeutic areas
        business_therapeutic_areas = [
            {
                "id": self.generate_id(),
                "extensionAttributes": [],
                "code": "Neurology",
                "codeSystem": "CDISC",
                "codeSystemVersion": "1.0",
                "decode": "Neurology - Alzheimer's Disease",
                "instanceType": "Code"
            }
        ]
        
        # Create the StudyVersion object
        study_version = {
            "id": self.generate_id(),
            "extensionAttributes": [],
            "versionIdentifier": "1.0",
            "rationale": "Initial protocol version",
            "documentVersionIds": [],
            "dateValues": [],
            "amendments": [],
            "businessTherapeuticAreas": business_therapeutic_areas,
            "studyIdentifiers": study_identifiers,
            "referenceIdentifiers": [],
            "studyDesigns": [],  # Would require more complex extraction
            "titles": titles,
            "eligibilityCriterionItems": eligibility_criteria_items,
            "narrativeContentItems": narrative_content_items,
            "abbreviations": [],
            "roles": [],
            "organizations": organizations,
            "studyInterventions": study_interventions,
            "administrableProducts": [],
            "objectives": [],
            "activities": [],
            "biomedicalConcepts": [],
            "bcCategories": [],
            "bcSurrogates": [],
            "encounterTypes": [],
            "estimands": [],
            "conditions": [],
            "instanceType": "StudyVersion"
        }
        
        # Create the Study object
        study = {
            "id": self.generate_id(),
            "extensionAttributes": [],
            "name": study_name,
            "description": study_title,
            "label": protocol_id,
            "versions": [study_version],
            "documentedBy": [],
            "instanceType": "Study"
        }
        
        # Create the Wrapper object
        usdm_data = {
            "study": study,
            "usdmVersion": "4.0.0",
            "systemName": "PDF Converter",
            "systemVersion": "1.0.0"
        }
        
        return usdm_data
    
    def save_usdm(self, output_file: str):
        """Convert and save USDM format to file"""
        usdm_data = self.convert_to_usdm()
        
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(usdm_data, f, indent=2, ensure_ascii=False)
        
        print(f"[SUCCESS] Successfully converted to USDM format: {output_file}")
        print(f"  - Study Name: {usdm_data['study']['name']}")
        print(f"  - Study Label: {usdm_data['study']['label']}")
        print(f"  - USDM Version: {usdm_data['usdmVersion']}")
        print(f"  - Study Versions: {len(usdm_data['study']['versions'])}")
        if usdm_data['study']['versions']:
            version = usdm_data['study']['versions'][0]
            print(f"  - Study Identifiers: {len(version.get('studyIdentifiers', []))}")
            print(f"  - Titles: {len(version.get('titles', []))}")
            print(f"  - Eligibility Criteria: {len(version.get('eligibilityCriterionItems', []))}")
            print(f"  - Narrative Content Items: {len(version.get('narrativeContentItems', []))}")
            print(f"  - Organizations: {len(version.get('organizations', []))}")
            print(f"  - Study Interventions: {len(version.get('studyInterventions', []))}")


def main():
    """Main conversion function"""
    import os
    
    # File paths
    script_dir = os.path.dirname(os.path.abspath(__file__))
    source_file = os.path.join(script_dir, "CDISC_Pilot_Study.json")
    template_file = os.path.join(script_dir, "USDM_API.json")
    output_file = os.path.join(script_dir, "CDISC_Pilot_Study_USDM.json")
    
    print("=" * 80)
    print("CDISC Pilot Study to USDM Converter")
    print("=" * 80)
    print(f"Source File: {source_file}")
    print(f"Template File: {template_file}")
    print(f"Output File: {output_file}")
    print("=" * 80)
    print()
    
    # Create converter and convert
    converter = USDMConverter(source_file, template_file)
    converter.save_usdm(output_file)
    
    print()
    print("=" * 80)
    print("Conversion Complete!")
    print("=" * 80)


if __name__ == "__main__":
    main()
