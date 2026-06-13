import json
import os
import shutil
from pathlib import Path
from collections import defaultdict
import requests


def find_all_json_files(parent_folder):
    """Recursively find all JSON files in the parent folder."""
    json_files = []
    for root, dirs, files in os.walk(parent_folder):
        for file in files:
            if file.endswith(".json"):
                json_files.append(os.path.join(root, file))
    return json_files


def load_json_file(file_path):
    """Load and parse a JSON file."""
    try:
        with open(file_path, "r") as f:
            return json.load(f)
    except (json.JSONDecodeError, IOError) as e:
        print(f"Error reading {file_path}: {e}")
        return None


def has_matching_words(case):
    """Check if a case has matching words on page 1."""
    found_words = case.get("found_words", [])
    if found_words and isinstance(found_words, list) and len(found_words) > 0:
        word_dict = found_words[0] if isinstance(found_words[0], dict) else {}
        has_matches = any(
            isinstance(pages, list) and 1 in pages for pages in word_dict.values()
        )
        return has_matches
    return False


def build_output_path(case, parent_json_path, base_output_folder="matched_pdfs"):
    """Build the output directory path maintaining the same structure."""
    # Extract the relative path from the original JSON file location
    relative_path = os.path.relpath(parent_json_path, "cases/2025")
    dir_path = os.path.dirname(relative_path)

    # Create output path structure
    output_dir = os.path.join(base_output_folder, dir_path)
    os.makedirs(output_dir, exist_ok=True)

    return output_dir


def copy_local_pdf(local_filename, output_dir):
    """Copy a local PDF file to the output directory."""
    try:
        if os.path.exists(local_filename):
            filename = os.path.basename(local_filename)
            output_path = os.path.join(output_dir, filename)
            shutil.copy2(local_filename, output_path)
            return True, output_path
        else:
            return False, f"File not found: {local_filename}"
    except Exception as e:
        return False, str(e)


def download_pdf(pdf_link, output_dir, case_number):
    """Download a PDF from a URL."""
    try:
        response = requests.get(pdf_link, timeout=30)
        response.raise_for_status()

        # Create filename from case number
        filename = f"{case_number}.pdf"
        output_path = os.path.join(output_dir, filename)

        with open(output_path, "wb") as f:
            f.write(response.content)

        return True, output_path
    except Exception as e:
        return False, str(e)


def process_and_fetch_documents(parent_folder, base_output_folder="matched_pdfs"):
    """Process JSON files and fetch PDFs for cases with matching words."""
    json_files = find_all_json_files(parent_folder)

    stats = {
        "total_json_files": len(json_files),
        "total_cases": 0,
        "cases_with_matches": 0,
        "pdfs_copied": 0,
        "pdfs_downloaded": 0,
        "errors": [],
    }

    print(f"🔍 Found {len(json_files)} JSON files in {parent_folder}\n")

    for json_file in json_files:
        data = load_json_file(json_file)

        if data is None:
            continue

        # Handle both single case (dict) and multiple cases (list)
        cases = (
            [data] if isinstance(data, dict) else data if isinstance(data, list) else []
        )

        for case in cases:
            if isinstance(case, dict) and "search_config" in case:
                stats["total_cases"] += 1

                # Check if case has matching words
                if has_matching_words(case):
                    stats["cases_with_matches"] += 1

                    # Check if case has PDF available
                    local_filename = case.get("local_filename")
                    pdf_link = case.get("pdf_link")

                    if not local_filename and not pdf_link:
                        error_msg = (
                            f"⚠️  No PDF available for case {case.get('case_number')}"
                        )
                        print(error_msg)
                        stats["errors"].append(error_msg)
                        continue

                    # Build output directory
                    output_dir = build_output_path(case, json_file, base_output_folder)

                    # Try local file first
                    if local_filename:
                        success, result = copy_local_pdf(local_filename, output_dir)
                        if success:
                            print(f"✅ Copied: {result}")
                            stats["pdfs_copied"] += 1
                        else:
                            print(f"❌ Failed to copy {local_filename}: {result}")
                            stats["errors"].append(result)

                    # If no local file, try downloading
                    elif pdf_link:
                        case_number = case.get("case_number", "unknown")
                        success, result = download_pdf(
                            pdf_link, output_dir, case_number
                        )
                        if success:
                            print(f"⬇️  Downloaded: {result}")
                            stats["pdfs_downloaded"] += 1
                        else:
                            print(f"❌ Failed to download {pdf_link}: {result}")
                            stats["errors"].append(result)

    return stats


def print_statistics(stats):
    """Print summary statistics."""
    print("\n" + "=" * 60)
    print("📊 FETCH DOCUMENTS SUMMARY")
    print("=" * 60)
    print(f"Total JSON Files Processed: {stats['total_json_files']}")
    print(f"Total Cases Found: {stats['total_cases']}")
    print(f"Cases with Matching Words: {stats['cases_with_matches']}")
    print(f"PDFs Copied: {stats['pdfs_copied']}")
    print(f"PDFs Downloaded: {stats['pdfs_downloaded']}")
    print(f"Total PDFs Fetched: {stats['pdfs_copied'] + stats['pdfs_downloaded']}")
    if stats["errors"]:
        print(f"\n⚠️  Errors encountered: {len(stats['errors'])}")
        for error in stats["errors"][:5]:  # Show first 5 errors
            print(f"   - {error}")
        if len(stats["errors"]) > 5:
            print(f"   ... and {len(stats['errors']) - 5} more errors")
    print("=" * 60 + "\n")


if __name__ == "__main__":
    parent_folder = "cases/"

    print(f"📥 Starting document fetch from {parent_folder}...\n")
    stats = process_and_fetch_documents(
        parent_folder, base_output_folder="matched_pdfs/"
    )

    print_statistics(stats)
