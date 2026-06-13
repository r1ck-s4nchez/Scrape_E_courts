from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait, Select
from selenium.webdriver.support import expected_conditions as EC
import json
import os
import time
from urllib.parse import urljoin
from play_audio import play_audio
import sys
from ocr import check_pdf_type, search_words_in_pdf, ocr_search_keywords
from concurrent.futures import ThreadPoolExecutor, as_completed
import threading

SEARCH_STRINGS = [
    "Hyderabad",
    "Secunderabad",
    "Telangana",
    "Ranga Reddy",
    "Sangareddy",
    "Medchal",
    "Malkajgiri",
]


def open_link(
    url: str,
    headless: bool = False,
    use_hub: bool = False,
    hub_url: str = "http://localhost:4444",
):
    """
    Open a given link using Selenium WebDriver.

    Args:
        url: The URL to open (e.g., 'https://example.com')
        headless: If True, runs the browser in headless mode (no GUI)
        use_hub: If True, connects to Selenium Hub instead of local Chrome
        hub_url: The URL of the Selenium Hub (default: http://localhost:4444)

    Returns:
        driver: The Selenium WebDriver instance
    """
    try:
        if use_hub:
            # Connect to Selenium Hub
            print(f"Connecting to Selenium Hub at {hub_url}...")
            options = webdriver.ChromeOptions()
            options.add_argument("--start-maximized")
            options.add_argument("--no-sandbox")
            options.add_argument("--disable-dev-shm-usage")
            options.add_argument("--start-maximized")
            options.add_argument("--disable-gpu")
            driver = webdriver.Remote(
                command_executor=f"{hub_url}/wd/hub", options=options
            )
        else:
            # Configure Chrome options
            options = webdriver.ChromeOptions()
            if headless:
                options.add_argument("--headless")
            options.add_argument("--no-sandbox")
            options.add_argument("--disable-dev-shm-usage")
            options.add_argument("--start-maximized")
            options.add_argument("--disable-gpu")

            # Initialize the Chrome driver
            driver = webdriver.Chrome(options=options)

        # Open the URL
        driver.get(url)

        # Wait for page to load
        WebDriverWait(driver, 10).until(
            lambda driver: driver.execute_script("return document.readyState")
            == "complete"
        )

        return driver
    except Exception as e:
        print(f"Error opening link: {e}")
        raise


def load_existing_cases(filepath: str = "cases.json") -> dict:
    """Load existing cases from JSON file."""
    if os.path.exists(filepath):
        with open(filepath, "r") as f:
            return {case["case_number"]: case for case in json.load(f)}
    return {}


def save_cases(cases: list, filepath: str = "cases.json") -> None:
    """Save cases to JSON file."""
    with open(filepath, "w") as f:
        json.dump(cases, f, indent=2)


def create_case_folder(config):
    """Create folder structure for cases based on year and state from config."""
    year = config.get("year")
    state = config.get("state")
    district = config.get("district")
    cout_complex = config.get("court_complex")
    cout_establishment = config.get("court_establishment")
    case_type = config.get("case_type")

    folder_path = os.path.join("cases", str(year), state, district, cout_complex)
    if cout_establishment:
        folder_path = os.path.join(folder_path, cout_establishment)
    folder_path = os.path.join(folder_path, case_type)
    os.makedirs(folder_path, exist_ok=True)
    return folder_path


def create_case_data_file(folder_path, config):
    """Create a JSON file for storing case data in the specified folder."""
    case_data_file = os.path.join(
        folder_path,
        f"{config.get('district')}_{config.get('court_complex')}_{config.get('case_type')}.json",
    )
    if not os.path.exists(case_data_file):
        with open(case_data_file, "w") as f:
            json.dump([], f, indent=2)
    return case_data_file


def scroll_into_view(driver, element) -> None:
    """Scroll an element into view."""
    try:
        driver.execute_script("arguments[0].scrollIntoView(true);", element)
        time.sleep(1)
    except Exception as e:
        print(f"Error scrolling into view: {e}")


def extract_case_info(driver, row) -> dict:
    """Extract case information from a table row."""
    try:
        cells = row.find_elements(By.TAG_NAME, "td")

        case_type, case_number, case_year = cells[1].text.strip().split("/")
        petitioner_respondent = cells[2].text.strip()

        names = petitioner_respondent.split("Vs")
        petitioner_name = names[0].strip() if len(names) > 0 else ""
        respondent_name = names[-1].strip() if len(names) > 1 else ""

        return {
            "case_type": case_type,
            "case_number": case_number,
            "case_year": case_year,
            "petitioner_name": petitioner_name,
            "respondent_name": respondent_name,
            "pdf_link": "",
        }
    except Exception as e:
        print(f"Error extracting case info: {e}")
        return None


def process_pdf(pdf_path):
    """Process the PDF to determine if it's text-based or image-based."""

    results = {
        "is_text_based": False,
        "found_words": [],
    }
    try:
        if check_pdf_type(pdf_path):
            results["is_text_based"] = True
            results["found_words"].append(search_words_in_pdf(pdf_path, SEARCH_STRINGS))
        else:
            results["found_words"].append(ocr_search_keywords(pdf_path, SEARCH_STRINGS))
    except Exception as e:
        print(f"Error processing PDF: {e}")
        return {}

    return results


def download_pdf(driver, case_info: dict, folder_path: str) -> tuple:
    """Download PDF for a case and return the filename."""
    try:
        source_link, local_filename = None, None
        judgment_link = None

        # Step 1: Check for 'Judgment' or 'Judgements' link (case-insensitive)
        try:
            judgment_link = WebDriverWait(driver, 5).until(
                EC.presence_of_element_located(
                    (
                        By.XPATH,
                        "//a[contains(translate(normalize-space(.), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), 'judgment')]",
                    )
                )
            )
        except:
            try:
                judgment_link = WebDriverWait(driver, 5).until(
                    EC.presence_of_element_located(
                        (
                            By.XPATH,
                            "//a[contains(translate(normalize-space(.), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), 'judgements')]",
                        )
                    )
                )
            except:
                pass

        # Step 2: If not found, check for 'Final Orders' heading
        if not judgment_link:
            try:
                final_orders_heading = WebDriverWait(driver, 5).until(
                    EC.presence_of_element_located(
                        (By.XPATH, "//h3[contains(text(),'Final Orders')]")
                    )
                )
                # Find all tables, then get the last link in the last table
                try:
                    last_link = driver.find_element(
                        By.XPATH, "(//table)[last()]//tr[last()]//td[last()]//a"
                    )
                    judgment_link = last_link
                except:
                    print(
                        f"  No link found in Final Orders table for case {case_info['case_number']}"
                    )
                    return source_link, local_filename
            except:
                print(
                    f"  No 'Judgment', 'Judgements', or 'Final Orders' found for case {case_info['case_number']}"
                )
                return source_link, local_filename

        # Step 3: Click the found link
        try:
            scroll_into_view(driver, judgment_link)
            judgment_link.click()
        except Exception as e:
            print(f"  Error clicking judgment link: {e}")
            return source_link, local_filename

        # Wait for modal to open and PDF to load
        time.sleep(3)

        # Create filename
        filename = f"{case_info['case_type']}_{case_info['case_number']}_{case_info['case_year']}_{case_info['petitioner_name']} versus {case_info['respondent_name']}.pdf"
        # Clean filename
        filename = "".join(
            c for c in filename if c.isalnum() or c in (" ", "-", ".", ",")
        ).rstrip()
        filepath = os.path.join(folder_path, filename)

        # Try to find and save PDF from object tag
        try:
            pdf_object = WebDriverWait(driver, 5).until(
                EC.presence_of_element_located(
                    (By.XPATH, "//object[contains(@data, '.pdf')]")
                )
            )
            pdf_url = pdf_object.get_attribute("data")

            if pdf_url:
                import requests

                source_link = pdf_url
                print(f"  Downloading PDF from: {pdf_url}")

                # Get cookies from Selenium session
                cookies = {
                    cookie["name"]: cookie["value"] for cookie in driver.get_cookies()
                }

                # Set proper headers for the request
                headers = {
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
                    "Referer": driver.current_url,
                }

                response = requests.get(
                    pdf_url, cookies=cookies, headers=headers, timeout=30
                )
                if response.status_code == 200:
                    with open(filepath, "wb") as f:
                        f.write(response.content)

                    # Wait for file to be fully written
                    time.sleep(3)

                    # Verify file was downloaded successfully
                    if os.path.exists(filepath) and os.path.getsize(filepath) > 0:
                        print(f"  Downloaded: {filename}")
                        local_filename = filepath
                        return source_link, local_filename
                    else:
                        print(f"  Download failed: File not created or empty")
                else:
                    print(f"  Failed to download PDF: HTTP {response.status_code}")
            else:
                print("  PDF URL not found in object tag")
        except Exception as e:
            print(f"  Could not extract PDF from object tag: {e}")

        return source_link, local_filename

    except Exception as e:
        print(f"Error downloading PDF: {e}")
        return source_link, local_filename


def close_pdf_modal(driver) -> None:
    """Close the PDF modal."""
    try:
        close_button = driver.find_element(By.XPATH, "//button[@onclick='closefile()']")
        scroll_into_view(driver, close_button)
        close_button.click()
        time.sleep(1)
    except Exception as e:
        print(f"Error closing modal: {e}")


def go_back_to_table(driver) -> None:
    """Click the back button to return to the case table."""
    try:
        back_button = driver.find_element(
            By.CSS_SELECTOR, 'button[onclick*="main_back"][id="main_back_caseType"]'
        )
        scroll_into_view(driver, back_button)
        back_button.click()
        time.sleep(1)
    except Exception as e:
        print(f"Error clicking back button: {e}")


def scrape_cases(driver, config) -> None:
    """Main function to scrape cases from the e-courts website."""
    # Create judgements folder
    folder_path = create_case_folder(config)
    case_file_path = create_case_data_file(folder_path, config)

    # Load existing cases
    existing_cases = load_existing_cases(case_file_path)
    cases_list = list(existing_cases.values())

    # Check for table
    try:
        table = WebDriverWait(driver, 10).until(
            EC.presence_of_element_located((By.ID, "dispTable"))
        )
        rows = table.find_elements(By.TAG_NAME, "tbody")[0].find_elements(
            By.TAG_NAME, "tr"
        )
        print(f"Found table with {len(rows)} row(s)")
    except Exception as e:
        print("Table not found")
        return

    # Process each row
    for idx, row in enumerate(rows):
        print(f"\nProcessing row {idx + 1}/{len(rows)}...")

        case_info = extract_case_info(driver, row)

        if not case_info:
            continue
        case_info["search_config"] = config
        # Check if case already exists
        if case_info["case_number"] in existing_cases:
            print(f"  Case {case_info['case_number']} already exists, skipping...")
            continue

        print(
            f"  Case: {case_info['case_type']} {case_info['case_number']}/{case_info['case_year']}"
        )
        print(
            f"  Petitioner vs Respondent: {case_info['petitioner_name']} versus {case_info['respondent_name']}"
        )

        # Click view details button
        try:
            view_button = row.find_elements(By.TAG_NAME, "td")[-1]
            if view_button:
                scroll_into_view(driver, view_button)
                view_button.find_element(By.TAG_NAME, "a").click()
                time.sleep(3)
                # Download PDF
                source_link, local_filename = download_pdf(
                    driver, case_info, folder_path
                )

                case_info["pdf_link"] = source_link
                case_info["local_filename"] = local_filename
                # Close modal
                close_pdf_modal(driver)

                if local_filename:
                    try:
                        processed_pdf_info = process_pdf(local_filename)
                        case_info = {**case_info, **processed_pdf_info}
                    except Exception as e:
                        print(f"  Error processing PDF: {e}")
                # Go back to table
                go_back_to_table(driver)

                # Add to cases list
                cases_list.append(case_info)

                # Save all cases
                save_cases(cases_list, case_file_path)
        except Exception as e:
            print(f"  Error clicking view details: {e}")
            continue

    print(f"\nSaved {len(cases_list)} cases to cases.json")


# def wait_for_table_with_retry(driver, max_retries: int = 3) -> bool:

    # for attempt in range(max_retries):
    #     try:
    #         # Download and save captcha image
    #         captcha_image = WebDriverWait(driver, 10).until(
    #             EC.presence_of_element_located((By.ID, "captcha_image"))
    #         )
    #         scroll_into_view(driver, captcha_image)

    #         captcha_url = captcha_image.get_attribute("src")
    #         if captcha_url:
    #             # Resolve relative URLs
    #             if not captcha_url.startswith("http"):
    #                 captcha_url = urljoin(driver.current_url, captcha_url)

    #             # Download captcha image
    #             import requests

    #             cookies = {
    #                 cookie["name"]: cookie["value"] for cookie in driver.get_cookies()
    #             }
    #             headers = {
    #                 "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    #                 "Referer": driver.current_url,
    #             }

    #             response = requests.get(
    #                 captcha_url, cookies=cookies, headers=headers, timeout=30
    #             )
    #             if response.status_code == 200:
    #                 captcha_path = "captcha_temp.png"
    #                 with open(captcha_path, "wb") as f:
    #                     f.write(response.content)

    #                 # Read CAPTCHA using OCR
    #                 from captcha_solver import solve_captcha

    #                 captcha_text = solve_captcha(captcha_path)

    #                 print(f"  CAPTCHA recognized as: {captcha_text}")

    #                 # Enter CAPTCHA in text box
    #                 captcha_input = WebDriverWait(driver, 10).until(
    #                     EC.presence_of_element_located((By.ID, "ct_captcha_code"))
    #                 )
    #                 scroll_into_view(driver, captcha_input)
    #                 captcha_input.clear()
    #                 captcha_input.send_keys(captcha_text)
    #                 time.sleep(1)

    #                 # Clean up temp file
    #                 os.remove(captcha_path)
    #             else:
    #                 print(f"  Failed to download CAPTCHA: HTTP {response.status_code}")
    #                 continue

    #             # Step 16: Click the Go button
    #             print("Clicking Go button to search")
    #             go_button = WebDriverWait(driver, 10).until(
    #                 EC.element_to_be_clickable(
    #                     (
    #                         By.XPATH,
    #                         "//button[@onclick='submitCaseType();' and normalize-space()='Go']",
    #                     )
    #                 )
    #             )
    #             scroll_into_view(driver, go_button)
    #             go_button.click()
    #             time.sleep(5)

    #             print(f"Attempt {attempt + 1}/{max_retries}: Waiting for dispTable...")

    #             # Check for dispTable
    #             table = WebDriverWait(driver, 5).until(
    #                 EC.presence_of_element_located((By.ID, "dispTable"))
    #             )
    #             print("✓ dispTable found successfully!")
    #             return True

    #     except Exception as e:
    #         print(f"  dispTable not found on attempt {attempt + 1}: {e}")

    #         # Check if close button is visible and click it
    #         try:
    #             close_button = driver.find_element(By.XPATH, "//*[@aria-label='Close']")
    #             if close_button.is_displayed():
    #                 print(f"  Found close button, clicking it...")
    #                 scroll_into_view(driver, close_button)
    #                 close_button.click()
    #                 time.sleep(2)
    #                 print(f"  Close button clicked, retrying...")
    #                 continue
    #         except:
    #             print(f"  No close button found")
    #             pass

    #         # If this is not the last attempt, wait before retrying
    #         if attempt < max_retries - 1:
    #             print(f"  Waiting before retry {attempt + 2}...")
    #             time.sleep(2)

    # print(f"✗ Failed to find dispTable after {max_retries} retries")
    # return False


def add_filters(driver, config) -> None:
    """
    Apply filters to search for cases:
    - State: Tamil Nadu
    - District: Chennai
    - Court Complex: City Civil Court Complex
    - Case Type: Commercial Original Suit
    - Year: 2025
    - Status: Disposed
    - Solve CAPTCHA
    """
    try:
        # Step 1-2: Select State - Tamil Nadu
        print(f"Selecting state: {config.get('state')}")
        state_select = WebDriverWait(driver, 10).until(
            EC.presence_of_element_located((By.ID, "sess_state_code"))
        )
        scroll_into_view(driver, state_select)
        state_select.click()  # Click to load options
        state_select.send_keys(config.get("state"))
        state_select.send_keys(Keys.ENTER)
        time.sleep(2)

        # Step 3-4: Select District - Chennai
        print(f"Selecting district: {config.get('district')}")
        dist_select = WebDriverWait(driver, 10).until(
            EC.presence_of_element_located((By.ID, "sess_dist_code"))
        )
        scroll_into_view(driver, dist_select)
        dist_select.click()  # Click to load options
        dist_select.send_keys(config.get("district"))
        dist_select.send_keys(Keys.ENTER)
        # Select(dist_select).select_by_visible_text(config.get("district"))
        time.sleep(2)

        # Step 5-6: Select Court Complex - City Civil Court Complex
        print(f"Selecting court complex: {config.get('court_complex')}")
        complex_select = WebDriverWait(driver, 10).until(
            EC.presence_of_element_located((By.ID, "court_complex_code"))
        )
        scroll_into_view(driver, complex_select)
        complex_select.click()  # Click to load options
        # Select(complex_select).select_by_visible_text("City Civil Court Complex")
        complex_select.send_keys(config.get("court_complex"))
        complex_select.send_keys(Keys.ENTER)
        # time.sleep(2)
        time.sleep(2)

        if config.get("court_establishment"):
            establishment_select = WebDriverWait(driver, 10).until(
                EC.presence_of_element_located((By.ID, "court_est_code"))
            )
            scroll_into_view(driver, establishment_select)
            establishment_select.click()  # Click to load options
            # Select(establishment_select).select_by_visible_text("City Civil Court Complex")
            establishment_select.send_keys(config.get("court_establishment"))
            establishment_select.send_keys(Keys.ENTER)
            time.sleep(2)

        # Step 7: Click on Case Type tab
        print("Clicking on Case Type tab")
        casetype_tab = WebDriverWait(driver, 10).until(
            EC.element_to_be_clickable((By.ID, "casetype-tabMenu"))
        )
        scroll_into_view(driver, casetype_tab)
        casetype_tab.click()
        time.sleep(2)

        # Step 8-9: Select Case Type - Commercial Original Suit
        print(f"Selecting case type: {config.get('case_type')}")
        casetype_select = WebDriverWait(driver, 10).until(
            EC.presence_of_element_located((By.ID, "case_type_2"))
        )
        scroll_into_view(driver, casetype_select)
        casetype_select.click()  # Click to load options
        casetype_select.send_keys(config.get("case_type"))
        time.sleep(1)
        casetype_select.send_keys(Keys.ENTER)

        # Select(casetype_select).select_by_visible_text("Commercial original suit")
        time.sleep(1)

        # Step 10-11: Select Year - 2025

        print(f"Entering year: {config.get('year')}")
        year_input = WebDriverWait(driver, 10).until(
            EC.presence_of_element_located((By.ID, "search_year"))
        )
        scroll_into_view(driver, year_input)
        year_input.clear()
        year_input.send_keys(config.get("year"))
        time.sleep(1)

        # Step 12: Click on Disposed radio button
        print("Selecting case status: Disposed")
        disposed_radio = WebDriverWait(driver, 10).until(
            EC.presence_of_element_located((By.ID, "radDCT"))
        )
        scroll_into_view(driver, disposed_radio)
        disposed_radio.click()
        time.sleep(1)

        # Step 13-15: Handle CAPTCHA
        # if not wait_for_table_with_retry(driver, max_retries=3):
            # print("Unable to locate case table after retries")
        play_audio("notification.mpeg")

        print("Filters applied successfully!")

    except Exception as e:
        print(f"Error applying filters: {e}")


def run_search(idx, search, config_len, use_hub=False, hub_url="http://localhost:4444"):
    """
    Run a single search in a separate thread.

    Args:
        idx: Search index
        search: Search configuration
        config_len: Total number of searches
        use_hub: Whether to use Selenium Hub
        hub_url: URL of Selenium Hub
    """
    try:
        print(
            f"\n--- Search {idx + 1}/{config_len} (Thread: {threading.current_thread().name}) ---"
        )
        print(f"Config: {search}")

        driver = open_link(
            "https://services.ecourts.gov.in/ecourtindia_v6/?p=casestatus/index&app_token=#?app_token=",
            use_hub=use_hub,
            hub_url=hub_url,
        )

        try:
            add_filters(driver, search)
            time.sleep(5)
            scrape_cases(driver, search)
            print(f"Search {idx + 1}/{config_len} completed successfully")
        except KeyboardInterrupt:
            print(f"\nSearch {idx + 1}/{config_len} interrupted by user")
        except Exception as e:
            print(f"Error in search {idx + 1}/{config_len}: {e}")
            import traceback

            traceback.print_exc()
        finally:
            try:
                driver.quit()
            except:
                pass
    except Exception as e:
        print(f"Fatal error in search {idx + 1}/{config_len}: {e}")
        import traceback

        traceback.print_exc()


if __name__ == "__main__":
    config_file = sys.argv[1] if len(sys.argv) > 1 else ""
    use_hub = "--hub" in sys.argv  # Use --hub flag to enable Selenium Hub
    hub_url = "http://localhost:4444"  # Default hub URL
    max_workers = 3  # Number of parallel browsers

    # Check if hub URL is provided
    for i, arg in enumerate(sys.argv):
        if arg == "--hub-url" and i + 1 < len(sys.argv):
            hub_url = sys.argv[i + 1]
        if arg == "--workers" and i + 1 < len(sys.argv):
            max_workers = int(sys.argv[i + 1])

    with open(config_file, "r") as f:
        config = json.load(f)
        config =config[::-1]

    print(f"Found {len(config)} search(es) in {config_file}")
    print(
        f"Running mode: {'Selenium Hub (Parallel)' if use_hub else 'Local (Sequential)'}"
    )
    if use_hub:
        print(f"Hub URL: {hub_url}")
        print(f"Max parallel workers: {max_workers}")

    if use_hub:
        # Run searches in parallel using ThreadPoolExecutor
        print(f"\nStarting parallel execution with {max_workers} workers...")
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            futures = [
                executor.submit(run_search, idx, search, len(config), use_hub, hub_url)
                for idx, search in enumerate(config)
            ]

            # Wait for all tasks to complete
            for future in as_completed(futures):
                try:
                    future.result()
                except Exception as e:
                    print(f"Task failed: {e}")
    else:
        # Run searches sequentially (original behavior)
        for idx, search in enumerate(config):
            run_search(idx, search, len(config), use_hub=False)

    print("\nAll searches completed!")
