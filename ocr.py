import PyPDF2
import fitz
import easyocr

PAGES_TO_CHECK = 2


def check_pdf_type(file_path):
    doc = fitz.open(file_path)

    for page_num in range(min(len(doc), PAGES_TO_CHECK)):
        page = doc[page_num]

        # Extract text from the page
        text = page.get_text().strip()

        if text:
            return True

    return False


def search_pdf(file_path, search_term):
    # Open the PDF document
    doc = fitz.open(file_path)
    results = []

    for page_num, page in enumerate(doc):
        # Search for the string on the current page
        text_instances = page.search_for(search_term)

        if text_instances:
            # Store page number (1-indexed) and count of matches
            results.append({"page": page_num + 1, "matches": len(text_instances)})

    doc.close()
    return results


def search_words_in_pdf(pdf_path, search_words):
    results = {word: [] for word in search_words}

    try:
        for search_word in search_words:
            matches = search_pdf(pdf_path, search_word)
            if matches:
                results[search_word] = matches
    except FileNotFoundError:
        return None

    return results


def ocr_search_keywords(pdf_path, keywords):

    reader = easyocr.Reader(["en"])
    doc = fitz.open(pdf_path)
    results = {keyword: [] for keyword in keywords}

    try:
        for page_num in range(min(len(doc), PAGES_TO_CHECK)):
            pix = doc[page_num].get_pixmap(matrix=fitz.Matrix(2, 2))
            img_data = pix.tobytes("ppm")

            ocr_result = reader.readtext(img_data)
            page_text = " ".join([text[1] for text in ocr_result]).lower()

            for keyword in keywords:
                if keyword.lower() in page_text:
                    results[keyword].append(page_num + 1)

    except Exception as e:
        return None

    finally:
        doc.close()

    return results
