from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter

OUT_DIR = Path(__file__).resolve().parent / "sample_docs"
OUT_DIR.mkdir(parents=True, exist_ok=True)


def create_doc_image(filename: str, title: str, lines: list[str], blur: bool = False) -> None:
    img = Image.new("RGB", (820, 480), color=(255, 255, 255))
    draw = ImageDraw.Draw(img)
    draw.rectangle([20, 20, 800, 460], outline=(30, 58, 138), width=3)
    draw.rectangle([20, 20, 800, 85], fill=(30, 58, 138))
    draw.text((40, 42), f"SYNTHETIC DEMO DOCUMENT - {title}", fill=(255, 255, 255))

    y = 115
    for line in lines:
        draw.text((45, y), line, fill=(15, 23, 42))
        y += 42

    draw.text((45, 420), "FICTIONAL SAMPLE FOR PRAJAAI HACKATHON DEMO ONLY", fill=(100, 116, 139))
    if blur:
        img = img.filter(ImageFilter.GaussianBlur(radius=6))

    img.save(OUT_DIR / filename)


if __name__ == "__main__":
    create_doc_image(
        "1_valid_photo_id.png",
        "CITIZEN IDENTITY CARD",
        [
            "Applicant Name: Ramesh Kumar",
            "Date of Birth: 14-05-2004 (Age: 22)",
            "Document ID: DEMO-ID-90812",
            "State: Telangana",
        ],
    )
    create_doc_image(
        "2_valid_address_proof.png",
        "RESIDENCE UTILITY STATEMENT",
        [
            "Applicant Name: Ramesh Kumar",
            "Address: House No 12-4, Gandhi Nagar, Hyderabad, Telangana",
            "Residency Status: Permanent Resident",
        ],
    )
    create_doc_image(
        "3_valid_income_slip.png",
        "ANNUAL INCOME DECLARATION",
        [
            "Applicant Name: Ramesh Kumar",
            "Annual Income: Rs. 180000",
            "Financial Year: 2025-2026",
            "Employer / Source: Local Retail Enterprise",
        ],
    )
    create_doc_image(
        "4_mismatch_income_slip.png",
        "ANNUAL INCOME DECLARATION (CONFLICT CASE)",
        [
            "Applicant Name: Ramesh Kumar",
            "Annual Income: Rs. 450000",
            "Financial Year: 2025-2026",
        ],
    )
    create_doc_image(
        "5_blurry_unreadable_scan.png",
        "BLURRY SCAN",
        [
            "Applicant Name: Ramesh Kumar",
            "Annual Income: Rs. 180000",
        ],
        blur=True,
    )
    print("Generated 5 synthetic sample images in tests/sample_docs/")
    create_doc_image(
        "6_synthetic_white_ration_card.png",
        "WHITE RATION CARD - FICTIONAL DEMO",
        [
            "Applicant Name: Ramesh Kumar",
            "Ration Card Number: DEMO-AP-90812",
            "Household Category: BPL",
            "Card Type: White Ration Card",
            "District: Nellore",
            "State: Andhra Pradesh",
        ],
    )
