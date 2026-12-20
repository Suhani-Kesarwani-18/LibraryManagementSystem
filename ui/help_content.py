"""HTML text for the Help screen (FAQ, TQM principles, data-accuracy features)."""

_STYLE = """
<style>
    body {
        font-family: 'Segoe UI', Arial, sans-serif;
        color: #1e293b;
        line-height: 1.6;
        padding: 16px;
    }
    h2 {
        color: #0f172a;
        font-size: 15pt;
        border-bottom: 2px solid #e2e8f0;
        padding-bottom: 6px;
        margin-top: 0;
    }
    h3 {
        color: #0f766e;
        font-size: 11pt;
        margin-top: 18px;
        margin-bottom: 4px;
    }
    p, li {
        font-size: 10pt;
        color: #334155;
    }
    b {
        color: #0f172a;
    }
    code {
        background-color: #f1f5f9;
        color: #0f172a;
        padding: 2px 6px;
        border-radius: 4px;
        font-family: Consolas, monospace;
    }
    table {
        width: 100%;
        border-collapse: collapse;
        margin-top: 12px;
        background-color: #ffffff;
    }
    th {
        background-color: #f8fafc;
        color: #475569;
        text-align: left;
        padding: 10px 14px;
        border: 1px solid #e2e8f0;
        font-size: 9.5pt;
        font-weight: 600;
        text-transform: uppercase;
    }
    td {
        padding: 10px 14px;
        border: 1px solid #e2e8f0;
        font-size: 9.5pt;
        color: #334155;
    }
    ol li {
        margin-bottom: 8px;
    }
    .tip-box {
        background-color: #f0fdfa;
        border-left: 4px solid #0d9488;
        padding: 10px 14px;
        border-radius: 4px;
        margin-top: 16px;
        color: #0f766e;
    }
</style>
"""

FAQ_HTML = _STYLE + """
<h2>Frequently Asked Questions</h2>
<h3>How do I add a new book to the catalog?</h3>
<p>Navigate to <b>Books</b> &rarr; fill in bibliographic details &rarr; click <b>Add New Book</b>. A <i>Search-Before-Add</i> dialog will open to verify whether the title or ISBN already exists in the catalog.</p>

<h3>The book already exists, but I received more copies. What should I do?</h3>
<p>Select the existing book in the table and click <b>Add Copies</b>. Never register a second record for the same ISBN, as this degrades catalog integrity.</p>

<h3>Why was my ISBN rejected with a red border?</h3>
<p>ISBN-10 and ISBN-13 use weighted check-digit algorithms (Mod-11 and Mod-10). The live tooltip displays the mathematically expected check digit so you can spot typing mistakes immediately.</p>

<h3>Why can't I delete a book or member record?</h3>
<p>In accordance with Total Quality Management audit principles, records with active or past loan transactions are permanently protected by database constraints (<code>RESTRICT</code>). You may mark copies as <b>WITHDRAWN</b> or <b>LOST</b>, or deactivate members instead.</p>

<h3>How are overdue loan fines computed?</h3>
<p>Overdue days = <code>Return Date &minus; Due Date</code> (minimum 0). Fine = <code>Overdue Days &times; Daily Rate</code> (capped at maximum limit configured in <code>config/settings.py</code>).</p>

<h3>What is the distinction between 'Existing Issues' and 'Prevented Attempts'?</h3>
<p><b>Existing Issues</b> represent records currently stored in the database that fail data rules. <b>Prevented Attempts</b> are invalid or duplicate inputs blocked at entry time (Poka-Yoke).</p>

<h3>Where is application data persisted?</h3>
<p>All data is maintained locally in <code>data/library.db</code> (SQLite). Operation audit logs are written to <code>logs/library.log</code>.</p>
"""

TQM_HTML = _STYLE + """
<h2>Total Quality Management (TQM) Principles Applied</h2>
<ul>
    <li><b>Defect Prevention at the Source (Poka-Yoke)</b>: Input masking, format constraints, check-digit validation, and uniqueness verification eliminate bad data before saving.</li>
    <li><b>Standardization</b>: Centralized configuration (<code>config/settings.py</code>) and unified validators guarantee identical business rules across all modules.</li>
    <li><b>Fact-Based Decision Making</b>: Real-time quality metric calculation and automated audit logging ensure zero subjective or simulated statistics.</li>
    <li><b>Customer Focus & Usability</b>: Auto-complete suggestions, live calculation previews, and helpful error guidance reduce operator cognitive load.</li>
    <li><b>Process Automation & Consistency</b>: Automated due date determination and fine calculations prevent manual operational slips.</li>
    <li><b>Continuous Improvement (PDCA)</b>: Plan quality benchmarks, Do everyday circulation, Check quality pass rates via snapshots, and Act on flagged issues.</li>
</ul>
"""

FEATURES_HTML = _STYLE + """
<h2>Data Accuracy & Defect Prevention Matrix</h2>
<table>
    <tr><th>Feature</th><th>Poka-Yoke Mechanism</th></tr>
    <tr><td><b>Input Masking</b></td><td>Restricts keystrokes to valid formats (10-digit mobile, <code>MEM-00000</code> pattern, 4-digit year, ISBN).</td></tr>
    <tr><td><b>Controlled Vocabularies</b></td><td>Drop-down selection restricts categories, member types, and copy conditions to approved standards.</td></tr>
    <tr><td><b>Live Auto-Complete</b></td><td>Database-driven suggestions allow operators to choose existing records rather than re-entering duplicates.</td></tr>
    <tr><td><b>Default-Safe Confirmations</b></td><td>Destructive dialogs default focus to 'Cancel', preventing accidental execution via Enter or Space.</td></tr>
    <tr><td><b>Search Before Add</b></td><td>Forces pre-creation verification to prevent accidental duplicate titles and patrons.</td></tr>
    <tr><td><b>Dual-Layer Duplicate Guard</b></td><td>Service-level fuzzy detection combined with database <code>UNIQUE</code> constraints prevents duplicate records.</td></tr>
    <tr><td><b>Centralized Validation</b></td><td>Single source of truth for business rules across forms, services, and reports.</td></tr>
    <tr><td><b>Quality Trend Monitoring</b></td><td>Continuous measurement of pass rate and defect tracking over time.</td></tr>
</table>
"""

GUIDE_HTML = _STYLE + """
<h2>Quick Start Workflow</h2>
<ol>
    <li><b>Register a Patron</b>: Go to <i>Members</i>, enter full details, and click <b>Register New Member</b>.</li>
    <li><b>Catalog a Title</b>: Go to <i>Books</i>, fill in book details, and click <b>Add New Book</b>.</li>
    <li><b>Circulate Books</b>: Go to <i>Issue / Return</i>, choose an active member and available book copy, then confirm.</li>
    <li><b>Process Returns</b>: Type or select the issued copy barcode in the Return panel to calculate overdue status and fines.</li>
    <li><b>Monitor Data Quality</b>: Open <i>Data Quality</i>, click <b>Run Quality Check</b>, and save a baseline snapshot.</li>
    <li><b>Generate Reports</b>: Open <i>Reports</i>, choose any of the 9 live reports, preview, and export to PDF or Excel.</li>
</ol>
<div class="tip-box">
    <b>Poka-Yoke Tip:</b> A red input outline indicates an invalid format. Hover over the field to see specific correction instructions.
</div>
"""
