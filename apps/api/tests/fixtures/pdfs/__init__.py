from __future__ import annotations

import fitz

BODY_SIZE = 11
H1_SIZE = 20
H2_SIZE = 15

PAGE = fitz.paper_rect("a4")

RUNNING_HEADER = "NovaForge Ltd — Confidential"


def normal() -> bytes:
    doc = fitz.open()
    page = doc.new_page(width=PAGE.width, height=PAGE.height)
    page.insert_text((60, 140), "Billing", fontsize=H1_SIZE, fontname="hebo")
    page.insert_text((60, 190), "Refund Policy", fontsize=H2_SIZE, fontname="hebo")
    page.insert_text(
        (60, 220),
        "Refunds are accepted within 30 days of delivery.",
        fontsize=BODY_SIZE,
    )
    return _bytes(doc)


def multi_page() -> bytes:
    doc = fitz.open()
    bodies = [
        ("Shipping", "We ship worldwide from two warehouses."),
        ("Returns", "Unopened goods may be returned within 14 days."),
        None,
        ("Warranty", "Hardware carries a 24 month warranty."),
    ]
    for index, body in enumerate(bodies):
        page = doc.new_page(width=PAGE.width, height=PAGE.height)
        page.insert_text((60, 40), RUNNING_HEADER, fontsize=8)
        page.insert_text((60, 810), f"Page {index + 1} of 4", fontsize=8)
        if body is None:
            continue
        heading, text = body
        page.insert_text((60, 160), heading, fontsize=H2_SIZE, fontname="hebo")
        page.insert_text((60, 200), text, fontsize=BODY_SIZE)
    return _bytes(doc)


def tabular() -> bytes:
    doc = fitz.open()
    page = doc.new_page(width=PAGE.width, height=PAGE.height)
    page.insert_text((60, 140), "Pricing", fontsize=H2_SIZE, fontname="hebo")

    rows = [
        ["Plan", "Monthly", "Refund window"],
        ["Standard", "£19", "14 days"],
        ["Pro", "£49", "30 days"],
        ["Enterprise", "£99", "60 days"],
    ]
    x0, y0 = 60, 180
    col_x = [0, 130, 240, 380]
    row_h = 26

    for r in range(len(rows) + 1):
        page.draw_line((x0, y0 + r * row_h), (x0 + col_x[-1], y0 + r * row_h))
    for c in col_x + [col_x[-1]]:
        page.draw_line((x0 + c, y0), (x0 + c, y0 + len(rows) * row_h))

    for ri, row in enumerate(rows):
        for ci, cell in enumerate(row):
            page.insert_text(
                (x0 + col_x[ci] + 6, y0 + ri * row_h + 17), cell, fontsize=10
            )
    return _bytes(doc)


def scanned() -> bytes:
    source = fitz.open()
    page = source.new_page(width=PAGE.width, height=PAGE.height)
    page.insert_text((60, 160), "Warranty Terms", fontsize=H2_SIZE, fontname="hebo")
    page.insert_text(
        (60, 200), "Hardware carries a 24 month warranty.", fontsize=BODY_SIZE
    )
    pixmap = page.get_pixmap(dpi=72)
    source.close()

    doc = fitz.open()
    scan = doc.new_page(width=PAGE.width, height=PAGE.height)
    scan.insert_image(scan.rect, pixmap=pixmap)
    return _bytes(doc)


def unicode_doc() -> bytes:
    """CJK and accented Latin only: the built-in Helvetica writes Cyrillic, Greek and the em dash as dots."""
    doc = fitz.open()
    page = doc.new_page(width=PAGE.width, height=PAGE.height)
    page.insert_text((60, 160), "退款政策", fontsize=H2_SIZE, fontname="china-s")
    page.insert_text((60, 200), "Café naïve façade", fontsize=BODY_SIZE)
    return _bytes(doc)


def headings_over_pages() -> bytes:
    doc = fitz.open()
    for index in range(3):
        page = doc.new_page(width=PAGE.width, height=PAGE.height)
        if index == 0:
            page.insert_text((60, 140), "Refund Policy", fontsize=H2_SIZE, fontname="hebo")
        y = 180
        for para in range(12):
            page.insert_text(
                (60, y),
                f"Clause {index + 1}.{para} of the refund policy, stated at length.",
                fontsize=BODY_SIZE,
            )
            y += 40
    return _bytes(doc)


def corrupt() -> bytes:
    return b"%PDF-1.7\n" + b"\x00\xff not a pdf at all " * 40


def empty() -> bytes:
    return b""


def encrypted(password: str = "secret") -> bytes:
    doc = fitz.open()
    page = doc.new_page(width=PAGE.width, height=PAGE.height)
    page.insert_text((60, 160), "Confidential", fontsize=H2_SIZE, fontname="hebo")
    page.insert_text((60, 200), "Internal pricing model.", fontsize=BODY_SIZE)
    return doc.tobytes(
        encryption=fitz.PDF_ENCRYPT_AES_256, user_pw=password, owner_pw=password
    )


def _bytes(doc: fitz.Document) -> bytes:
    try:
        return doc.tobytes()
    finally:
        doc.close()
