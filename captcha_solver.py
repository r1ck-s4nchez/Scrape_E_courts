from PIL import Image
import pytesseract


def solve_captcha(image_path):
    img = Image.open(image_path)
    text = pytesseract.image_to_string(img, config='--psm 8 --oem 3 -c tessedit_char_whitelist=abcdefghijklmnopqrstuvwxyz0123456789')
    return text.strip()
