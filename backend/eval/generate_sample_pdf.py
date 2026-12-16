"""Generate a 12-page original sample PDF for evaluation (100% self-authored, shareable)."""

from pathlib import Path
import textwrap


PAGES = [
    (
        "Page 1: Welcome and Working Hours",
        "Northbridge Tech operates on flexible core hours from 10:00 AM to 4:00 PM local time. "
        "Full-time staff work 40 hours per week across five business days. "
        "New hires complete a five-day orientation program covering workplace tools, team workflows, "
        "and safety procedures before joining project sprints. "
        "Office badge access is active from 7:00 AM to 9:00 PM under Building Pass Rule BLD-101."
    ),
    (
        "Page 2: Annual Leave and Time Off",
        "New employees receive 16 working days of paid annual leave during their first year of service. "
        "One additional leave day is earned for each completed year, up to a maximum of 24 days. "
        "Unused annual leave up to 5 days may be carried over into the first quarter of the next year. "
        "Leave requests longer than three consecutive days must be submitted under Form HR-204 at least "
        "ten business days in advance for manager approval."
    ),
    (
        "Page 3: Sick Leave and Medical Benefits",
        "Employees are entitled to 12 paid sick days per calendar year without requiring a doctor's note "
        "for absences of two days or fewer. Absences of three or more consecutive days require a medical "
        "certificate uploaded to the wellness portal under Policy MED-118. "
        "Outpatient dental and vision coverage begins on the first day of the month following hire, "
        "with annual reimbursement capped at 600 dollars per employee."
    ),
    (
        "Page 4: Remote Work and Equipment Stipend",
        "Hybrid team members work from the office on Tuesdays and Wednesdays and may work remotely on "
        "Mondays, Thursdays, and Fridays. Every new engineer receives a one-time home-office stipend of "
        "750 dollars for an ergonomic chair, monitor, or desk accessories. "
        "Receipts must be tagged with Expense Code EQP-305 within 30 days of purchase. "
        "Monthly broadband reimbursement of 50 dollars is processed automatically with payroll."
    ),
    (
        "Page 5: Security and Password Policy",
        "All corporate accounts require multi-factor authentication using a hardware security key or "
        "authenticator app; SMS verification is disabled. Passwords must be at least 14 characters long "
        "and stored exclusively in the approved vault. "
        "When connecting from public networks, engineers must use the corporate tunnel endpoint "
        "VPN-East-02 or VPN-West-04. Lost laptops must be reported within two hours via Hotline SEC-911."
    ),
    (
        "Page 6: Code Review and Git Workflow",
        "Every production change requires a pull request with at least one approval from a code owner "
        "and passing automated tests. Direct commits to the main branch are blocked by repository rules. "
        "Feature branches follow the naming format feat/ticket-id-short-slug and should be squashed "
        "before merging. Pull requests exceeding 400 lines should be split into smaller reviewable commits "
        "to keep review turnaround under 24 hours."
    ),
    (
        "Page 7: Deployment and Release Schedule",
        "Production deployments happen on Mondays through Thursdays between 9:00 AM and 3:00 PM UTC. "
        "Friday afternoon deployments are frozen unless approved by an incident commander for an urgent hotfix. "
        "Each release runs a canary rollout at 10 percent traffic for 20 minutes while monitoring error budgets. "
        "If error code ERR-4012 spikes above 0.5 percent of requests, the deployment script triggers an "
        "automatic rollback to the previous container digest."
    ),
    (
        "Page 8: Incident Response and On-Call",
        "On-call rotations run weekly from Monday 9:00 AM to the following Monday 9:00 AM. "
        "Severity-1 outages affecting customer sign-in or payments require acknowledgment within 10 minutes "
        "and escalation to Tier-3 Escalation Lead if unresolved after 45 minutes. "
        "Every Severity-1 or Severity-2 incident must have a blameless postmortem published within 48 hours "
        "using Postmortem Template INC-700, tracking concrete prevention tasks."
    ),
    (
        "Page 9: Travel and Expense Reimbursement",
        "Business travel must be booked at least 14 days before departure using the company travel portal. "
        "Standard meal allowances are capped at 65 dollars per day for domestic trips and 90 dollars per day "
        "for international travel. Hotel stays should not exceed 220 dollars per night without prior VP sign-off. "
        "All travel claims must reference Cost Center FIN-88 and include itemized receipts."
    ),
    (
        "Page 10: Learning Budget and Conferences",
        "Northbridge Tech provides an annual learning budget of 1,200 dollars per employee for courses, "
        "technical books, certifications, and conference tickets. "
        "Employees attending an approved conference receive up to three paid conference days that do not "
        "count against annual leave. After attending, staff share a 15-minute summary talk with their team "
        "under Knowledge Program LRN-502."
    ),
    (
        "Page 11: Data Retention and Customer Privacy",
        "Customer support transcripts are anonymized after 90 days and permanently purged after 365 days "
        "unless a legal hold is active. Personally identifiable information must never appear in application "
        "debug logs or local test fixtures. "
        "Database backups are encrypted at rest with AES-256 and rotated every 30 days under Audit Standard "
        "PRIV-904, with quarterly restore drills documented by infrastructure engineering."
    ),
    (
        "Page 12: Performance Reviews and Promotions",
        "Formal performance reviews take place twice a year in April and October. "
        "Employees submit a self-reflection two weeks before the review window, paired with peer feedback "
        "from three collaborators. Promotion packets for senior engineering roles require two consecutive "
        "cycles of exceeding expectations and a system design portfolio reviewed by the architecture panel "
        "under Career Rubric CR-610."
    ),
]


def _escape_pdf_text(text: str) -> str:
    return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def build_pdf(output_path: Path) -> None:
    objects: list[bytes] = []

    # 1: Catalog, 2: Pages, 3: Font
    objects.append(b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n")
    page_obj_ids = [4 + i * 2 for i in range(len(PAGES))]
    kids = " ".join(f"{pid} 0 R" for pid in page_obj_ids)
    objects.append(f"2 0 obj << /Type /Pages /Kids [{kids}] /Count {len(PAGES)} >> endobj\n".encode("latin-1"))
    objects.append(b"3 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n")

    for i, (title, body) in enumerate(PAGES):
        page_id = 4 + i * 2
        content_id = page_id + 1
        lines = [title, ""] + textwrap.wrap(body, width=78)

        commands = ["BT", "/F1 13 Tf", "72 740 Td"]
        commands.append(f"({_escape_pdf_text(lines[0])}) Tj")
        commands.append("/F1 11 Tf")
        commands.append("0 -24 Td")
        for line in lines[2:]:
            commands.append(f"({_escape_pdf_text(line)}) Tj")
            commands.append("0 -16 Td")
        commands.append("ET")
        stream = "\n".join(commands).encode("latin-1")

        objects.append(
            f"{page_id} 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            f"/Contents {content_id} 0 R /Resources << /Font << /F1 3 0 R >> >> >> endobj\n".encode("latin-1")
        )
        objects.append(
            f"{content_id} 0 obj << /Length {len(stream)} >> stream\n".encode("latin-1")
            + stream
            + b"\nendstream endobj\n"
        )

    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for obj in objects:
        offsets.append(len(out))
        out.extend(obj)

    xref_pos = len(out)
    out.extend(f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode("latin-1"))
    for off in offsets:
        out.extend(f"{off:010d} 00000 n \n".encode("latin-1"))
    out.extend(
        f"trailer << /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("latin-1")
    )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_bytes(bytes(out))


if __name__ == "__main__":
    target = Path(__file__).parent / "sample_handbook.pdf"
    build_pdf(target)
    print(f"Generated {target} ({len(PAGES)} pages)")
