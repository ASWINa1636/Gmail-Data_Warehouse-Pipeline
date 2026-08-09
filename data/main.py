import mailbox
import email
import re
from email.header import decode_header
from bs4 import BeautifulSoup
import pandas as pd
from pathlib import Path


# ============================================================
# CONFIGURATION
# ============================================================

MBOX_FILE = Path("gmail.mbox")
OUTPUT_FILE = Path("gmail_emails.xlsx")


# ============================================================
# HEADER DECODER
# ============================================================

def decode_mime_header(value):
    """Decode Gmail MIME headers safely."""

    if not value:
        return ""

    try:
        decoded_parts = decode_header(value)
        result = []

        for part, encoding in decoded_parts:
            if isinstance(part, bytes):
                result.append(
                    part.decode(encoding or "utf-8", errors="replace")
                )
            else:
                result.append(part)

        return "".join(result)

    except Exception:
        return str(value)


# ============================================================
# EXTRACT TEXT FROM EMAIL BODY
# ============================================================

def get_email_body(message):
    """Extract plain text or HTML body from an email."""

    plain_text = []
    html_text = []

    if message.is_multipart():

        for part in message.walk():

            content_type = part.get_content_type()
            disposition = str(part.get("Content-Disposition", ""))

            # Skip attachments
            if "attachment" in disposition.lower():
                continue

            try:
                payload = part.get_payload(decode=True)

                if not payload:
                    continue

                charset = part.get_content_charset() or "utf-8"

                text = payload.decode(
                    charset,
                    errors="replace"
                )

                if content_type == "text/plain":
                    plain_text.append(text)

                elif content_type == "text/html":
                    html_text.append(text)

            except Exception:
                continue

    else:

        try:
            payload = message.get_payload(decode=True)

            if payload:

                charset = message.get_content_charset() or "utf-8"

                text = payload.decode(
                    charset,
                    errors="replace"
                )

                if message.get_content_type() == "text/html":
                    html_text.append(text)
                else:
                    plain_text.append(text)

        except Exception:
            pass

    # Prefer plain text
    if plain_text:
        body = "\n".join(plain_text)

    elif html_text:
        soup = BeautifulSoup(
            "\n".join(html_text),
            "html.parser"
        )

        body = soup.get_text(
            separator="\n",
            strip=True
        )

    else:
        body = ""

    # Clean excessive blank lines
    body = re.sub(r"\n\s*\n+", "\n\n", body)

    return body.strip()


# ============================================================
# EXTRACT ATTACHMENT NAMES
# ============================================================

def get_attachments(message):
    """Return attachment filenames."""

    attachments = []

    for part in message.walk():

        filename = part.get_filename()

        if filename:
            filename = decode_mime_header(filename)
            attachments.append(filename)

    return ", ".join(attachments)


# ============================================================
# MAIN EXTRACTION
# ============================================================

def main():

    if not MBOX_FILE.exists():

        print("ERROR: MBOX file not found.")
        print(f"Expected file: {MBOX_FILE.absolute()}")
        return

    print("=" * 60)
    print("GMAIL MBOX → EXCEL")
    print("=" * 60)

    print(f"\nMBOX file: {MBOX_FILE.absolute()}")

    print("\nOpening MBOX file...")

    mbox = mailbox.mbox(
        str(MBOX_FILE),
        create=False
    )

    total = len(mbox)

    print(f"Emails found: {total:,}")
    print("\nExtracting emails...\n")

    records = []

    for index, message in enumerate(mbox, start=1):

        try:

            # -------------------------
            # Basic information
            # -------------------------

            message_id = message.get("Message-ID", "")

            date = message.get("Date", "")

            sender = decode_mime_header(
                message.get("From", "")
            )

            recipient = decode_mime_header(
                message.get("To", "")
            )

            cc = decode_mime_header(
                message.get("Cc", "")
            )

            bcc = decode_mime_header(
                message.get("Bcc", "")
            )

            subject = decode_mime_header(
                message.get("Subject", "")
            )

            # -------------------------
            # Gmail labels
            # -------------------------

            labels = message.get(
                "X-Gmail-Labels",
                ""
            )

            labels = decode_mime_header(labels)

            # -------------------------
            # Body
            # -------------------------

            body = get_email_body(message)

            # Excel has a 32,767 character
            # limit per cell.

            body = body[:30000]

            # -------------------------
            # Attachments
            # -------------------------

            attachments = get_attachments(message)

            # -------------------------
            # Save record
            # -------------------------

            records.append({
                "Date": date,
                "From": sender,
                "To": recipient,
                "CC": cc,
                "BCC": bcc,
                "Subject": subject,
                "Labels": labels,
                "Attachments": attachments,
                "Body": body,
                "Message ID": message_id
            })

        except Exception as error:

            print(
                f"Warning: Could not process email "
                f"{index}: {error}"
            )

        # Progress
        if index % 100 == 0 or index == total:

            percentage = (index / total) * 100

            print(
                f"Processed {index:,}/{total:,} "
                f"({percentage:.1f}%)"
            )

    # ========================================================
    # CREATE DATAFRAME
    # ========================================================

    print("\nCreating Excel file...")

    df = pd.DataFrame(records)

    # ========================================================
    # SAVE EXCEL
    # ========================================================

    df.to_excel(
        OUTPUT_FILE,
        index=False,
        engine="openpyxl"
    )

    print("\n" + "=" * 60)
    print("SUCCESS")
    print("=" * 60)

    print(f"\nEmails exported: {len(df):,}")

    print(
        f"\nExcel file:\n"
        f"{OUTPUT_FILE.absolute()}"
    )

    print("\nDone!")


if __name__ == "__main__":
    main()