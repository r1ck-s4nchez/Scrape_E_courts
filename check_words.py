import json
import os
import fitz  # PyMuPDF

SEARCH_STRINGS = [
    "Hyderabad",
    "Secunderabad",
    "Telangana",
    "Ranga Reddy",
    "Sangareddy",
    "Medchal",
    "Malkajgiri",
]


def search_pdf_for_keywords(file_path, search_terms):
    """
    Search a PDF file for multiple keywords on page 1 only.

    Returns: {
        "keyword1": [1],
        "keyword2": [1],
        ...
    }
    """
    doc = fitz.open(file_path)
    results = {}

    for term in search_terms:
        pages_found = []
        # Only search in page 1 (index 0)
        if len(doc) > 0:
            page = doc[0]
            text_instances = page.search_for(term)
            if text_instances:
                pages_found.append(1)  # Page 1

        if pages_found:
            results[term] = pages_found

    doc.close()
    return results


def get_all_pdfs(folder):
    """Get all PDF files from the given folder."""
    if not os.path.exists(folder):
        print(f"Folder '{folder}' does not exist.")
        return []

    pdf_files = [f for f in os.listdir(folder) if f.lower().endswith(".pdf")]
    return pdf_files


def search_pdfs_in_folder(folder, search_strings=None, output_file="results.json"):
    """
    Search all PDFs in a folder for keywords and save results.

    Args:
        folder: Path to folder containing PDFs
        search_strings: List of keywords to search for (defaults to SEARCH_STRINGS)
        output_file: Output JSON filename
    """
    if search_strings is None:
        search_strings = SEARCH_STRINGS

    pdf_files = get_all_pdfs(folder)

    if not pdf_files:
        print(f"No PDF files found in '{folder}'")
        return

    print(f"Found {len(pdf_files)} PDF file(s)")
    print(f"Searching for: {', '.join(search_strings)}\n")

    results = []
    for pdf_file in pdf_files:
        pdf_path = os.path.join(folder, pdf_file)
        try:
            keywords_found = search_pdf_for_keywords(pdf_path, search_strings)

            if keywords_found:
                print(f"✓ {pdf_file}: Found {len(keywords_found)} keyword(s)")
                results.append(
                    {
                        "file": pdf_file,
                        "path": pdf_path,
                        "keywords_found": keywords_found,
                    }
                )
            else:
                print(f"  {pdf_file}: No keywords found")

        except Exception as e:
            print(f"✗ Error processing {pdf_file}: {e}")

    # Save results
    with open(output_file, "w") as f:
        json.dump(results, f, indent=2)

    print(f"\nResults saved to '{output_file}'")


def search_pdfs_recursive(
    root_folder, search_strings=None, output_file="results_recursive.json"
):
    """
    Recursively search all PDFs in a folder and its subdirectories for keywords.
    Prints results organized by folder.

    Args:
        root_folder: Root path to search recursively
        search_strings: List of keywords to search for (defaults to SEARCH_STRINGS)
        output_file: Output JSON filename
    """
    if search_strings is None:
        search_strings = SEARCH_STRINGS

    print(f"🔍 Starting recursive search in: {root_folder}")
    print(f"📝 Searching for: {', '.join(search_strings)}\n")
    print("=" * 80)

    all_results = {}
    total_pdfs_found = 0
    total_pdfs_with_keywords = 0

    # Walk through all directories
    for root, dirs, files in os.walk(root_folder):
        pdf_files = [f for f in files if f.lower().endswith(".pdf")]

        if pdf_files:
            # Get relative path for better readability
            rel_path = os.path.relpath(root, root_folder)
            print(f"\n📁 {rel_path}")
            print("-" * 80)

            folder_results = []
            folder_pdfs_with_keywords = 0

            for pdf_file in pdf_files:
                total_pdfs_found += 1
                pdf_path = os.path.join(root, pdf_file)
                try:
                    keywords_found = search_pdf_for_keywords(pdf_path, search_strings)

                    if keywords_found:
                        folder_pdfs_with_keywords += 1
                        total_pdfs_with_keywords += 1
                        print(f"  ✓ {pdf_file}")
                        for keyword, pages in keywords_found.items():
                            print(f"      - {keyword}: pages {pages}")
                        folder_results.append(
                            {
                                "file": pdf_file,
                                "path": pdf_path,
                                "keywords_found": keywords_found,
                            }
                        )
                    else:
                        print(f"  ○ {pdf_file}: No keywords found")

                except Exception as e:
                    print(f"  ✗ {pdf_file}: Error - {e}")

            all_results[rel_path] = {
                "folder_path": root,
                "pdfs_with_keywords": folder_pdfs_with_keywords,
                "total_pdfs": len(pdf_files),
                "results": folder_results,
            }

    # Print summary
    print("\n" + "=" * 80)
    print("📊 SUMMARY")
    print("=" * 80)
    print(f"Total PDFs scanned: {total_pdfs_found}")
    print(f"PDFs with keywords found: {total_pdfs_with_keywords}")
    print(f"Folders searched: {len(all_results)}")

    # Save results
    with open(output_file, "w") as f:
        json.dump(all_results, f, indent=2)

    print(f"\n✅ Results saved to '{output_file}'")


if __name__ == "__main__":
    search_pdfs_recursive(root_folder="/home/rick/projects/ecourts/cases")
