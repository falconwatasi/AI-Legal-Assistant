#!/usr/bin/env python3
"""
Generate synthetic sample legal documents as PDFs for testing the
Legal Document Intelligence System.

Produces:
  1. ATTORNEY_CASE_NOTES.pdf       — attorney case notes (PSL-2024-0347)
  2. ATTORNEY_CASE_NOTES_2.pdf     — second case notes (PSL-2024-0521)
  3. PROFESSIONAL_SERVICES_AGREEMENT.pdf — multi-party service contract
  4. RESIDENTIAL_LEASE_AGREEMENT.pdf    — residential lease agreement

Run from the project root:
    python sample_data/generate_samples.py
"""

from pathlib import Path
from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, HRFlowable
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib import colors

OUTPUT_DIR = Path(__file__).parent


def make_styles():
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        'DocTitle',
        parent=styles['Normal'],
        fontSize=13,
        fontName='Courier-Bold',
        spaceAfter=4,
        leading=16,
    )
    heading_style = ParagraphStyle(
        'DocHeading',
        parent=styles['Normal'],
        fontSize=10,
        fontName='Courier-Bold',
        spaceBefore=10,
        spaceAfter=4,
        leading=14,
    )
    body_style = ParagraphStyle(
        'DocBody',
        parent=styles['Normal'],
        fontSize=9,
        fontName='Courier',
        spaceAfter=3,
        leading=13,
    )
    return title_style, heading_style, body_style


def build_pdf(filename: str, sections: list):
    path = OUTPUT_DIR / filename
    doc = SimpleDocTemplate(
        str(path),
        pagesize=letter,
        leftMargin=1*inch,
        rightMargin=1*inch,
        topMargin=1*inch,
        bottomMargin=1*inch,
    )
    title_style, heading_style, body_style = make_styles()
    story = []

    for section in sections:
        if section['type'] == 'title':
            story.append(Paragraph(section['text'], title_style))
            story.append(HRFlowable(width="100%", thickness=1, color=colors.black, spaceAfter=6))
        elif section['type'] == 'heading':
            story.append(Spacer(1, 6))
            story.append(Paragraph(section['text'], heading_style))
        elif section['type'] == 'body':
            for line in section['lines']:
                if line.strip():
                    story.append(Paragraph(line.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;'), body_style))
                else:
                    story.append(Spacer(1, 4))
        elif section['type'] == 'spacer':
            story.append(Spacer(1, section.get('height', 8)))

    doc.build(story)
    print(f"  Created: {path}")


def generate_case_notes_1():
    build_pdf("ATTORNEY_CASE_NOTES.pdf", [
        {'type': 'title', 'text': 'ATTORNEY CASE NOTES — CONFIDENTIAL'},
        {'type': 'body', 'lines': [
            'File Reference: PSL-2024-0347',
            'Client: Meridian Technologies Inc.',
            'Matter: Employment Dispute — Wrongful Termination',
            'Attorney: Harvey Specter, Esq.',
            'Date of Notes: March 8, 2024',
        ]},
        {'type': 'heading', 'text': 'INITIAL CLIENT CONSULTATION — March 5, 2024'},
        {'type': 'body', 'lines': [
            'Client representative: Sandra Chen, VP of Human Resources',
            'Meeting location: Pearson Specter Litt offices, 42nd Floor',
            '',
            'Key facts obtained:',
            '- Employee: Marcus Webb, Senior Software Engineer',
            '- DOH (Date of Hire): June 12, 2019',
            '- Date of Termination: February 28, 2024',
            '- Termination reason given: "Performance issues"',
            '- Employee\'s annual salary: $185,000',
            '- Employee had NO prior performance warnings on file',
            '',
            'Client concerns:',
            '- Webb is claiming wrongful termination based on whistleblower retaliation',
            '- Webb filed an internal complaint on January 15, 2024 regarding alleged',
            '  accounting irregularities in the Q3 2023 reports',
            '- Termination came 44 days after complaint filing — suspicious timing',
            '- HR did NOT follow standard 3-step performance improvement plan (PIP) process',
        ]},
        {'type': 'heading', 'text': 'DOCUMENTS RECEIVED'},
        {'type': 'body', 'lines': [
            '1. Employment Contract dated June 12, 2019 — reviewed',
            '2. Employee handbook (2023 edition) — reviewed',
            '3. Webb\'s personnel file — INCOMPLETE, missing Q4 2023 review',
            '4. Termination letter dated February 28, 2024',
            '5. Webb\'s internal complaint email dated January 15, 2024',
        ]},
        {'type': 'heading', 'text': 'LEGAL ISSUES IDENTIFIED'},
        {'type': 'body', 'lines': [
            '1. Potential violation of Dodd-Frank whistleblower protections (15 U.S.C. § 78u-6)',
            '2. Possible breach of implied employment contract (handbook PIP provisions)',
            '3. Timing of termination creates strong inference of retaliation',
            '4. Missing Q4 2023 performance review weakens client\'s "performance" narrative',
        ]},
        {'type': 'heading', 'text': 'KEY DATES AND DEADLINES'},
        {'type': 'body', 'lines': [
            '- January 15, 2024: Webb files internal whistleblower complaint',
            '- February 28, 2024: Webb terminated (44 days after complaint)',
            '- March 8, 2024: Client retains PSL',
            '- April 7, 2024: EEOC filing deadline (90 days — verify jurisdiction)',
            '- June 12, 2024: Webb\'s 5-year anniversary — affects severance calculations',
        ]},
        {'type': 'heading', 'text': 'RISK ASSESSMENT'},
        {'type': 'body', 'lines': [
            'HIGH RISK for client. The 44-day window between complaint and termination',
            'is well within the "suspicious proximity" doctrine established in',
            'Burlington Northern & Santa Fe Railway Co. v. White (2006).',
            '',
            'Client should consider:',
            'A) Negotiated settlement (estimated range: $500K - $1.2M)',
            'B) Mediation through AAA Employment Panel',
            'C) Litigation (estimated duration: 18-24 months, costs: $200K+)',
        ]},
        {'type': 'heading', 'text': 'NEXT STEPS — ACTION ITEMS'},
        {'type': 'body', 'lines': [
            '[ ] Request complete Q4 2023 performance records from client by March 15',
            '[ ] Interview 3 former employees who can speak to Webb\'s performance',
            '[ ] Pull all communications between management and HR re: Webb (Jan-Feb 2024)',
            '[ ] Research whistleblower retaliation verdicts in SDNY (last 5 years)',
            '[ ] Draft demand letter to opposing counsel by March 22, 2024',
            '[ ] Schedule follow-up call with Sandra Chen for March 18, 2024',
        ]},
        {'type': 'heading', 'text': 'CONFIDENTIALITY NOTE'},
        {'type': 'body', 'lines': [
            'These notes are protected by attorney-client privilege. Do not distribute.',
            'Do not store in any shared drive or cloud service without encryption.',
            '',
            'Reviewed by: Mike Ross (Associate)',
        ]},
    ])


def generate_case_notes_2():
    build_pdf("ATTORNEY_CASE_NOTES_2.pdf", [
        {'type': 'title', 'text': 'ATTORNEY CASE NOTES — CONFIDENTIAL'},
        {'type': 'body', 'lines': [
            'File Reference: PSL-2024-0521',
            'Client: Harrington Capital Group LLC',
            'Matter: Breach of Contract — Investment Advisory Agreement',
            'Attorney: Jessica Pearson, Esq.',
            'Date of Notes: April 10, 2024',
        ]},
        {'type': 'heading', 'text': 'INITIAL CLIENT CONSULTATION — April 8, 2024'},
        {'type': 'body', 'lines': [
            'Client representative: Robert Harrington, CEO',
            'Meeting location: Pearson Specter Litt offices, 42nd Floor',
            '',
            'Key facts obtained:',
            '- Counterparty: Vanguard Advisory Partners Inc.',
            '- Contract executed: September 1, 2023',
            '- Breach identified: March 15, 2024',
            '- Nature of breach: Failure to deliver quarterly performance reports',
            '  as required under Section 4.2 of the Investment Advisory Agreement',
            '- Client suffered estimated losses of $2,300,000 due to delayed reporting',
            '- Counterparty had NO prior history of non-compliance',
            '',
            'Client concerns:',
            '- Vanguard Advisory Partners failed to deliver Q4 2023 and Q1 2024',
            '  performance reports (both overdue by more than 45 days each)',
            '- Client was unable to make informed investment decisions during this period',
            '- Counterparty claims reports were delayed due to "system migration issues"',
            '- No written notice of delay was provided to client as required by contract',
        ]},
        {'type': 'heading', 'text': 'DOCUMENTS RECEIVED'},
        {'type': 'body', 'lines': [
            '1. Investment Advisory Agreement dated September 1, 2023 — reviewed',
            '2. Email correspondence between client and counterparty (Sep 2023 - Mar 2024)',
            '3. Client\'s internal investment committee meeting minutes — INCOMPLETE',
            '4. Notice of breach letter sent by client on March 20, 2024',
            '5. Counterparty\'s response letter dated March 28, 2024',
        ]},
        {'type': 'heading', 'text': 'LEGAL ISSUES IDENTIFIED'},
        {'type': 'body', 'lines': [
            '1. Clear breach of Section 4.2 — quarterly reporting obligations',
            '2. Potential breach of implied covenant of good faith and fair dealing',
            '3. Counterparty\'s failure to provide written notice of delay violates Section 7.1',
            '4. Client\'s damages may include direct losses and consequential damages',
            '5. Force majeure clause (Section 9.3) may be invoked by counterparty —',
            '   "system migration" unlikely to qualify as force majeure event',
        ]},
        {'type': 'heading', 'text': 'KEY DATES AND DEADLINES'},
        {'type': 'body', 'lines': [
            '- September 1, 2023: Investment Advisory Agreement executed',
            '- December 31, 2023: Q4 2023 report due date (never delivered)',
            '- February 14, 2024: Q4 2023 report — 45 days overdue (breach threshold)',
            '- March 15, 2024: Client identifies breach',
            '- March 20, 2024: Client sends notice of breach letter',
            '- March 28, 2024: Counterparty responds, cites system migration',
            '- April 8, 2024: Client retains PSL',
            '- April 10, 2024: Date of Attorney Notes',
            '- May 20, 2024: Deadline to respond to counterparty\'s letter',
            '- June 1, 2024: Q1 2024 report due date (also not delivered)',
            '- September 1, 2024: Contract anniversary — renewal decision required',
        ]},
        {'type': 'heading', 'text': 'RISK ASSESSMENT'},
        {'type': 'body', 'lines': [
            'MODERATE-HIGH RISK for counterparty. The breach is well-documented with',
            'clear contractual obligations and defined deadlines. However, the force',
            'majeure defense and good faith arguments may complicate the claim.',
            '',
            'Client should consider:',
            'A) Demand letter requesting immediate delivery of overdue reports',
            '   and compensation for losses (estimated: $2.3M - $4.5M)',
            'B) Mediation through AAA Commercial Panel',
            'C) Arbitration per Section 11.2 of the Agreement',
            '   (estimated duration: 12-18 months, costs: $150K+)',
        ]},
        {'type': 'heading', 'text': 'NEXT STEPS — ACTION ITEMS'},
        {'type': 'body', 'lines': [
            '[ ] Review force majeure clause applicability by April 20',
            '[ ] Obtain expert witness on investment advisory industry standards',
            '[ ] Quantify client damages with financial expert by April 30',
            '[ ] Draft demand letter to Vanguard Advisory Partners by April 22',
            '[ ] Research "system migration" as force majeure precedent in SDNY',
            '[ ] Schedule follow-up call with Robert Harrington for April 15, 2024',
            '[ ] Request complete system migration documentation from counterparty',
        ]},
        {'type': 'heading', 'text': 'CONFIDENTIALITY NOTE'},
        {'type': 'body', 'lines': [
            'These notes are protected by attorney-client privilege. Do not distribute.',
            'Do not store in any shared drive or cloud service without encryption.',
            '',
            'Reviewed by: Rachel Zane (Associate)',
        ]},
    ])


def generate_psa():
    build_pdf("PROFESSIONAL_SERVICES_AGREEMENT.pdf", [
        {'type': 'title', 'text': 'PROFESSIONAL SERVICES AGREEMENT'},
        {'type': 'body', 'lines': [
            'Contract Reference: PSA-2024-088',
            'Effective Date: February 1, 2024',
            'Expiration Date: January 31, 2025',
        ]},
        {'type': 'heading', 'text': 'PARTIES TO THIS AGREEMENT'},
        {'type': 'body', 'lines': [
            'Service Provider: Nexus Analytics LLC',
            '  1 Technology Square, Boston, MA 02139',
            '  Federal Tax ID: 47-1234567',
            '  Contact: David Park, CEO',
            '  Email: d.park@nexusanalytics.com',
            '',
            'Client: Clearwater Financial Corp.',
            '  500 Park Avenue, New York, NY 10022',
            '  Federal Tax ID: 13-9876543',
            '  Contact: Patricia Moore, CFO',
            '  Email: p.moore@clearwaterfinancial.com',
        ]},
        {'type': 'heading', 'text': 'ARTICLE I — SCOPE OF SERVICES'},
        {'type': 'body', 'lines': [
            'Section 1.1 Services',
            'Nexus Analytics LLC ("Provider") agrees to provide the following services:',
            '(a) Real-time market data analytics platform — hosted SaaS solution',
            '(b) Custom risk modeling algorithms for fixed income portfolio',
            '(c) Monthly regulatory compliance reporting (SEC Form PF, CFTC)',
            '(d) 24/7 system monitoring and incident response (SLA: 99.9% uptime)',
            '(e) Quarterly strategy review sessions with Provider\'s analytics team',
            '',
            'Section 1.2 Deliverables',
            '- Platform access credentials by February 5, 2024',
            '- Risk model integration by February 28, 2024',
            '- First compliance report by March 31, 2024 (for Q4 2023 period)',
            '- Onboarding training sessions (4 sessions, 2 hours each)',
        ]},
        {'type': 'heading', 'text': 'ARTICLE II — COMPENSATION'},
        {'type': 'body', 'lines': [
            'Section 2.1 Fees',
            '- Platform License Fee: $45,000 per month',
            '- Implementation Fee (one-time): $120,000 due February 15, 2024',
            '- Training Fee: $5,000 per session ($20,000 total)',
            '- Annual Contract Value: $680,000',
            '',
            'Section 2.2 Payment Terms',
            '- Monthly fees are due on the 1st of each month',
            '- Payment terms: Net-30 from invoice date',
            '- Late payments accrue interest at 1.5% per month (18% per annum)',
            '',
            'Section 2.3 Expense Reimbursement',
            'Client shall reimburse Provider for pre-approved travel expenses within 30 days.',
            'Maximum monthly expense budget: $5,000.',
        ]},
        {'type': 'heading', 'text': 'ARTICLE III — TERM AND TERMINATION'},
        {'type': 'body', 'lines': [
            'Section 3.1 Term',
            'This Agreement is effective February 1, 2024 through January 31, 2025.',
            '',
            'Section 3.2 Renewal',
            'Agreement auto-renews for successive 1-year terms unless 90 days notice given.',
            '',
            'Section 3.3 Termination for Cause',
            'Either party may terminate immediately upon:',
            '(a) Material breach not cured within 30 days of written notice',
            '(b) Insolvency or bankruptcy filing',
            '(c) Assignment for benefit of creditors',
            '',
            'Section 3.4 Termination for Convenience',
            'Client may terminate with 90 days written notice. Termination fee applies:',
            '- Months 1-6: 50% of remaining contract value',
            '- Months 7-12: 25% of remaining contract value',
        ]},
        {'type': 'heading', 'text': 'ARTICLE IV — CONFIDENTIALITY'},
        {'type': 'body', 'lines': [
            'Section 4.1 Each party shall maintain strict confidentiality for 5 years following termination.',
            'Section 4.2 "Confidential Information" includes: trade secrets, pricing, client lists,',
            '  algorithms, source code, financial data, and all non-public business information.',
            'Section 4.3 Exceptions include information that becomes publicly available through',
            '  no breach of this Agreement, or is required to be disclosed by law or court order.',
        ]},
        {'type': 'heading', 'text': 'ARTICLE V — INTELLECTUAL PROPERTY'},
        {'type': 'body', 'lines': [
            'Section 5.1 Each party retains ownership of its pre-existing intellectual property.',
            'Section 5.2 Custom developments created specifically for Client shall be owned jointly.',
            'Section 5.3 Client retains ownership of all Client data processed by Provider\'s platform.',
        ]},
        {'type': 'heading', 'text': 'ARTICLE VI — LIABILITY AND INDEMNIFICATION'},
        {'type': 'body', 'lines': [
            'Section 6.1 Provider\'s total liability shall not exceed the fees paid in the prior 12 months.',
            'Section 6.2 Each party shall indemnify the other against third-party claims arising from:',
            '(a) Their own negligence or willful misconduct',
            '(b) Breach of this Agreement',
            '(c) Infringement of third-party intellectual property rights',
        ]},
        {'type': 'heading', 'text': 'ARTICLE VII — DISPUTE RESOLUTION'},
        {'type': 'body', 'lines': [
            'Section 7.1 Parties shall attempt good-faith negotiation for 30 days before escalating.',
            'Section 7.2 Disputes not resolved by negotiation shall be submitted to binding arbitration',
            '  under the AAA Commercial Arbitration Rules in New York, New York.',
            'Section 7.3 This Agreement is governed by the laws of the State of New York.',
        ]},
        {'type': 'heading', 'text': 'EXECUTION'},
        {'type': 'body', 'lines': [
            'IN WITNESS WHEREOF, the parties have executed this Agreement as of the date first written above.',
            '',
            'NEXUS ANALYTICS LLC                    CLEARWATER FINANCIAL CORP.',
            '',
            'By: ___________________________        By: ___________________________',
            '    David Park, CEO                        Patricia Moore, CFO',
            '    Date: February 1, 2024                Date: February 1, 2024',
            '',
            'Witnessed By:',
            'Attorney: Louis Litt, Esq.',
            'Pearson Specter Litt',
            '767 Fifth Avenue, New York, NY 10153',
            'Bar No.: NY-2024-4891',
            'Date: February 1, 2024',
        ]},
    ])


def generate_lease():
    build_pdf("RESIDENTIAL_LEASE_AGREEMENT.pdf", [
        {'type': 'title', 'text': 'RESIDENTIAL LEASE AGREEMENT'},
        {'type': 'body', 'lines': [
            'Case No.: LC-2024-001',
            'Date of Agreement: January 15, 2024',
        ]},
        {'type': 'heading', 'text': 'PARTIES'},
        {'type': 'body', 'lines': [
            'Landlord: John Smith',
            '  123 Main Street, New York, NY 10001',
            '  Tel: (212) 555-0101',
            '',
            'Tenant: Jane Doe',
            '  456 Oak Avenue, Brooklyn, NY 11201',
            '  Tel: (718) 555-0202',
        ]},
        {'type': 'heading', 'text': 'Section 1. LEASED PREMISES'},
        {'type': 'body', 'lines': [
            'The Landlord hereby leases to the Tenant the property located at:',
            '789 Elm Street, Apartment 4B, New York, NY 10003 (the "Premises").',
        ]},
        {'type': 'heading', 'text': 'Section 2. TERM'},
        {'type': 'body', 'lines': [
            '2.1 The lease term shall commence on February 1, 2024.',
            '2.2 The lease term shall terminate on January 31, 2025.',
            '2.3 Unless either party provides written notice of non-renewal at least 30 days',
            '    prior to the Termination Date, the lease shall automatically convert to a',
            '    month-to-month tenancy.',
        ]},
        {'type': 'heading', 'text': 'Section 3. RENT'},
        {'type': 'body', 'lines': [
            '3.1 Tenant agrees to pay monthly rent of TWO THOUSAND FIVE HUNDRED DOLLARS ($2,500.00).',
            '3.2 Rent is due on the FIRST (1st) day of each calendar month.',
            '3.3 Rent shall be paid to: John Smith, 123 Main Street, New York, NY 10001.',
            '3.4 A late fee of ONE HUNDRED DOLLARS ($100.00) per day shall be assessed for',
            '    payments received after the FIFTH (5th) day of the month.',
        ]},
        {'type': 'heading', 'text': 'Section 4. SECURITY DEPOSIT'},
        {'type': 'body', 'lines': [
            '4.1 Tenant shall deposit FIVE THOUSAND DOLLARS ($5,000.00) as a security deposit.',
            '4.2 The security deposit shall be held in a separate escrow account.',
            '4.3 The deposit shall be returned within 14 days of lease termination.',
        ]},
        {'type': 'heading', 'text': 'Section 5. UTILITIES'},
        {'type': 'body', 'lines': [
            '5.1 Tenant is responsible for: Electricity, Gas, Internet.',
            '5.2 Landlord is responsible for: Water, Trash Collection, Building Maintenance.',
        ]},
        {'type': 'heading', 'text': 'Section 6. MAINTENANCE AND REPAIRS'},
        {'type': 'body', 'lines': [
            '6.1 Tenant shall maintain the Premises in a clean and habitable condition.',
            '6.2 Tenant shall promptly notify Landlord of any needed repairs exceeding $100.',
            '6.3 Landlord shall respond to repair requests within 48 hours for urgent issues',
            '    and within 14 days for non-urgent issues.',
        ]},
        {'type': 'heading', 'text': 'Section 7. PETS'},
        {'type': 'body', 'lines': [
            '7.1 No pets are permitted without prior written consent of the Landlord.',
            '7.2 A non-refundable pet deposit of $500.00 is required for approved pets.',
        ]},
        {'type': 'heading', 'text': 'Section 8. SUBLETTING'},
        {'type': 'body', 'lines': [
            '8.1 Tenant may not sublet the Premises without prior written consent of the Landlord.',
        ]},
        {'type': 'heading', 'text': 'Section 9. TERMINATION'},
        {'type': 'body', 'lines': [
            '9.1 Either party may terminate this Agreement with 30 days written notice.',
            '9.2 Tenant shall vacate the Premises by the Termination Date.',
            '9.3 Failure to vacate shall result in holdover charges of $150.00 per day.',
        ]},
        {'type': 'heading', 'text': 'Section 10. DEFAULT'},
        {'type': 'body', 'lines': [
            '10.1 Failure to pay rent within 5 days of the due date constitutes default.',
            '10.2 Landlord may commence eviction proceedings after 3 days written notice.',
            '10.3 Tenant shall be responsible for all legal fees incurred in enforcing this Agreement.',
        ]},
        {'type': 'heading', 'text': 'Section 11. GOVERNING LAW'},
        {'type': 'body', 'lines': [
            'This Agreement shall be governed by the laws of the State of New York.',
            'Any disputes shall be resolved in the courts of New York County.',
        ]},
        {'type': 'heading', 'text': 'SIGNATURES'},
        {'type': 'body', 'lines': [
            'Landlord: _________________________    Date: January 15, 2024',
            '          John Smith',
            '',
            'Tenant:   _________________________    Date: January 15, 2024',
            '          Jane Doe',
            '',
            'Witness:  _________________________    Date: January 15, 2024',
            '          Robert Johnson, Esq.',
            '          Notary Public, State of New York',
            '          Commission Expires: December 31, 2025',
        ]},
    ])


def main():
    print("Generating sample legal PDF documents...")
    generate_case_notes_1()
    generate_case_notes_2()
    generate_psa()
    generate_lease()
    print(f"\nAll 4 sample PDFs created in: {OUTPUT_DIR}")
    print("\nDocuments:")
    print("  1. ATTORNEY_CASE_NOTES.pdf          — PSL-2024-0347 Webb wrongful termination")
    print("  2. ATTORNEY_CASE_NOTES_2.pdf         — PSL-2024-0521 Harrington breach of contract")
    print("  3. PROFESSIONAL_SERVICES_AGREEMENT.pdf — Nexus Analytics / Clearwater Financial")
    print("  4. RESIDENTIAL_LEASE_AGREEMENT.pdf   — Smith / Doe NYC lease")


if __name__ == "__main__":
    main()