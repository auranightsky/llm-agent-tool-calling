import requests
from bs4 import BeautifulSoup
from io import BytesIO
from pypdf import PdfReader



# web scrapping
def fetch_webpage(url):

    response = requests.get(url, timeout=15)

    response.raise_for_status()

    soup = BeautifulSoup(response.text, "html.parser")

    for link in soup.find_all("a"):

        link_text = link.get_text(strip=True)

        link_url = link.get("href")

        if link_text and link_url:

            print(link_text, ":", link_url)

    webpage_text = soup.get_text(
        separator=" ",
        strip=True
    )

    return webpage_text


def extract_pdf_text(pdf_url):

    print("Downloading PDF...")

    # 1. Download PDF into memory
    response = requests.get(pdf_url, timeout=30)

    response.raise_for_status()

    pdf_data = BytesIO(response.content)

    print("PDF downloaded successfully!")

    # 2. Read PDF
    reader = PdfReader(pdf_data)

    print("Total pages:", len(reader.pages))

    # 3. Extract text
    extracted_text = ""

    for page_number, page in enumerate(reader.pages):

        page_text = page.extract_text() or ""

        extracted_text += page_text + "\n"

    print("PDF text extracted successfully!")

    return extracted_text


if __name__ == "__main__":

    pdf_url = "https://cse.pusan.ac.kr/bbs/cse/2058/1520167/download.do"

    result = extract_pdf_text(pdf_url)

    print("\n========== EXTRACTED TEXT ==========\n")

    print(result[:3000])