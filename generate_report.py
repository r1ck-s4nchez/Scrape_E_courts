
import json
import os
from collections import defaultdict
from pathlib import Path


def find_all_json_files(parent_folder):
    """Recursively find all JSON files in the parent folder."""
    json_files = []
    for root, dirs, files in os.walk(parent_folder):
        for file in files:
            if file.endswith('.json'):
                json_files.append(os.path.join(root, file))
    return json_files


def load_json_file(file_path):
    """Load and parse a JSON file."""
    try:
        with open(file_path, 'r') as f:
            return json.load(f)
    except (json.JSONDecodeError, IOError) as e:
        print(f"Error reading {file_path}: {e}")
        return None


def process_json_files(parent_folder):
    """Process all JSON files and organize by search config (grouped by year)."""
    json_files = find_all_json_files(parent_folder)
    
    # Dictionary to store results organized by config and year
    configs_data = defaultdict(lambda: defaultdict(lambda: {
        'total_cases': 0,
        'cases_with_judgements': 0,
        'cases_with_found_words': [],
    }))
    
    print(f"Found {len(json_files)} JSON files")
    
    for json_file in json_files:
        data = load_json_file(json_file)
        
        if data is None:
            continue
        
        # Handle both single case (dict) and multiple cases (list)
        cases = [data] if isinstance(data, dict) else data if isinstance(data, list) else []
        
        for case in cases:
            if isinstance(case, dict) and 'search_config' in case:
                search_config = case['search_config']
                year = search_config.get('year', 'Unknown')
                
                # Create a unique key for the search config WITHOUT year
                config_without_year = {k: v for k, v in search_config.items() if k != 'year'}
                config_key = json.dumps(config_without_year, sort_keys=True)
                
                # Count total cases
                configs_data[config_key][year]['total_cases'] += 1
                
                # Count cases with judgements (has local_filename or pdf_link)
                if case.get('local_filename') or case.get('pdf_link'):
                    configs_data[config_key][year]['cases_with_judgements'] += 1
                
                # Check if found_words has any matches on page 1
                found_words = case.get('found_words', [])
                if found_words and isinstance(found_words, list) and len(found_words) > 0:
                    # The found_words is a list with a dictionary
                    word_dict = found_words[0] if isinstance(found_words[0], dict) else {}
                    # Check if any word has page 1 matches
                    has_matches = any(
                        isinstance(pages, list) and any(
                            isinstance(p, dict) and p.get('page') == 1 
                            for p in pages
                        )
                        for pages in word_dict.values()
                    )
                    if has_matches:
                        configs_data[config_key][year]['cases_with_found_words'].append({
                            'case_number': case.get('case_number'),
                            'case_type': case.get('case_type'),
                            'petitioner_name': case.get('petitioner_name'),
                            'respondent_name': case.get('respondent_name'),
                            'found_words': word_dict,
                        })
    
    return configs_data


def generate_markdown_report(configs_data, output_file='report.md'):
    """Generate a markdown report from the processed data, grouped by config with years."""
    with open(output_file, 'w') as f:
        f.write("# E-Courts Case Search Report\n\n")
        f.write("This report summarizes case data organized by search configuration with year-wise breakdown.\n\n")
        f.write("---\n\n")
        
        config_count = 0
        for config_json, year_data in sorted(configs_data.items()):
            config_count += 1
            config = json.loads(config_json)
            
            # Build location string
            location = f"{config.get('state', 'Unknown')}"
            if config.get('district'):
                location += f" - {config.get('district')}"
            
            f.write(f"## {config_count}. {location}\n\n")
            
            if config.get('court_complex'):
                f.write(f"**Court Complex:** {config.get('court_complex')}\n\n")
            
            if config.get('court_establishment'):
                f.write(f"**Court Establishment:** {config.get('court_establishment')}\n\n")
            
            if config.get('case_type'):
                f.write(f"**Case Type:** {config.get('case_type')}\n\n")
            
            # Iterate through years for this config
            for year in sorted(year_data.keys(), key=lambda x: (isinstance(x, str) and x != 'Unknown', x)):
                data = year_data[year]
                
                f.write(f"### Year {year}\n\n")
                
                # Statistics section
                f.write("#### Statistics\n\n")
                f.write(f"| Metric | Count |\n")
                f.write(f"|--------|-------|\n")
                f.write(f"| Total Cases Found | {data['total_cases']} |\n")
                f.write(f"| Cases with Judgements Available | {data['cases_with_judgements']} |\n")
                f.write(f"| Cases with Matching Words | {len(data['cases_with_found_words'])} |\n\n")
                
                # Cases with matching words
                if data['cases_with_found_words']:
                    f.write("#### Cases with Matching Words\n\n")
                    for idx, case in enumerate(data['cases_with_found_words'], 1):
                        f.write(f"##### Case {idx}\n\n")
                        f.write(f"- **Case Number:** {case['case_number']}\n")
                        f.write(f"- **Case Type:** {case['case_type']}\n")
                        f.write(f"- **Petitioner:** {case['petitioner_name']}\n")
                        f.write(f"- **Respondent:** {case['respondent_name']}\n")
                        f.write(f"- **Matching Words Found:**\n")
                        
                        for word, pages in case['found_words'].items():
                            if isinstance(pages, list) and pages:
                                # Extract only page 1 match
                                page_1_data = next(
                                    (p for p in pages if isinstance(p, dict) and p.get('page') == 1),
                                    None
                                )
                                if page_1_data:
                                    f.write(f"  - `{word}`: Pages {page_1_data}\n")
                        
                        f.write("\n")
                else:
                    f.write("*No cases with matching words found for this year.*\n\n")
                
                f.write("\n")
            
            f.write("---\n\n")
    
    print(f"✅ Report generated: {output_file}")


if __name__ == "__main__":
    parent_folder = "cases"
    
    print(f"🔍 Processing JSON files in {parent_folder}...\n")
    configs_data = process_json_files(parent_folder)
    
    print(f"📊 Found {len(configs_data)} unique search configurations\n")
    
    generate_markdown_report(configs_data, output_file='Complete_5_year_report.md')
