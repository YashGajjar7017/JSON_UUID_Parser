"""Reporting and audit trail module for JSON Config Doctor.

Exports validation results and summaries in CSV, HTML, and JSON formats.
"""

from __future__ import annotations

import csv
import datetime
import html
import io
import json
from pathlib import Path
from typing import Any, Dict, List, Tuple

from src.core.models import (
    ComparisonResult,
    CorrectionItem,
    CorrectionReport,
    DiffType,
    IssueSeverity,
    ValidationResult,
)
from src.utils.logger import get_logger

logger = get_logger(__name__)

html_escape = html.escape


class ReportGenerator:
    """Generates structured HTML, CSV, and JSON audit reports."""

    @staticmethod
    def generate_validation_html(result: ValidationResult) -> str:
        """Generate a styled dark-theme HTML report for validation results."""
        timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        status_color = "#A6E3A1" if result.is_valid else "#F38BA8"
        status_text = "PASSED" if result.is_valid else "FAILED"

        rows_html = []
        for issue in result.issues:
            if issue.severity == IssueSeverity.ERROR:
                badge_color = "#F38BA8"
                badge_text_color = "#11111B"
            elif issue.severity == IssueSeverity.WARNING:
                badge_color = "#F9E2AF"
                badge_text_color = "#11111B"
            else:
                badge_color = "#89B4FA"
                badge_text_color = "#11111B"

            rows_html.append(
                f"""
                <tr>
                    <td><span style="background:{badge_color}; color:{badge_text_color}; padding:3px 8px; border-radius:4px; font-weight:bold; font-size:11px;">{issue.severity.value}</span></td>
                    <td><code>{issue.field}</code></td>
                    <td style="color:#89DCEB; font-weight:600;">{issue.tag_name}</td>
                    <td style="color:#BAC2DE;">{issue.expected or '-'}</td>
                    <td style="color:#F38BA8;">{issue.actual or '-'}</td>
                    <td>{issue.description}</td>
                    <td style="color:#A6E3A1;">{issue.suggestion or '-'}</td>
                </tr>
                """
            )

        html = f"""<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <title>JSON Validation Report - {Path(result.file_path).name if result.file_path else 'Config'}</title>
    <style>
        body {{
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif;
            background: #181825;
            color: #CDD6F4;
            padding: 24px;
            margin: 0;
        }}
        h1 {{ color: #CDD6F4; font-size: 24px; margin-bottom: 4px; }}
        .subtitle {{ color: #A6ADC8; font-size: 14px; margin-bottom: 24px; }}
        .badge {{
            display: inline-block;
            padding: 4px 12px;
            border-radius: 4px;
            font-weight: bold;
            color: #11111B;
            background: {status_color};
        }}
        .grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 16px;
            margin-bottom: 24px;
        }}
        .card {{
            background: #1E1E2E;
            border-radius: 8px;
            padding: 16px;
            border: 1px solid #313244;
        }}
        .card-num {{ font-size: 28px; font-weight: bold; margin-top: 4px; }}
        .card-label {{ font-size: 11px; text-transform: uppercase; color: #A6ADC8; font-weight: 600; }}
        table {{
            width: 100%;
            border-collapse: collapse;
            margin-top: 12px;
            font-size: 13px;
        }}
        th, td {{
            padding: 10px 12px;
            border-bottom: 1px solid #313244;
            text-align: left;
            vertical-align: top;
        }}
        th {{
            background: #11111B;
            color: #BAC2DE;
            font-weight: 600;
        }}
        tr:hover {{ background: #24253a; }}
        code {{
            background: #313244;
            padding: 2px 6px;
            border-radius: 3px;
            font-family: Consolas, monospace;
            font-size: 12px;
            color: #F5C2E7;
        }}
    </style>
</head>
<body>
    <h1>JSON Validation Audit Report</h1>
    <div class="subtitle">Generated on {timestamp} using profile: <strong>{result.profile_name}</strong></div>

    <div class="grid">
        <div class="card">
            <div class="card-label">Total Checks</div>
            <div class="card-num" style="color: #89B4FA;">{result.total_checks}</div>
        </div>
        <div class="card">
            <div class="card-label">Passed Checks</div>
            <div class="card-num" style="color: #A6E3A1;">{result.passed_checks}</div>
        </div>
        <div class="card">
            <div class="card-label">Errors Detected</div>
            <div class="card-num" style="color: #F38BA8;">{result.error_count}</div>
        </div>
        <div class="card">
            <div class="card-label">Warnings</div>
            <div class="card-num" style="color: #F9E2AF;">{result.warning_count}</div>
        </div>
    </div>

    <div class="card">
        <p><strong>Inspected File:</strong> <code>{result.file_path or 'In-Memory Configuration'}</code></p>
        <p><strong>Overall Status:</strong> <span class="badge">{status_text}</span></p>
    </div>

    <h2 style="color:#CDD6F4; font-size: 18px; margin-top: 28px;">Detailed Findings ({len(result.issues)})</h2>
    <div class="card" style="padding: 0; overflow-x: auto;">
        <table>
            <thead>
                <tr>
                    <th>Severity</th>
                    <th>Field</th>
                    <th>TagName</th>
                    <th>Expected</th>
                    <th>Actual</th>
                    <th>Description</th>
                    <th>Suggested Correction</th>
                </tr>
            </thead>
            <tbody>
                {''.join(rows_html) if rows_html else '<tr><td colspan="7" style="text-align:center; padding: 24px; color:#A6E3A1; font-weight: bold;">All checks passed! No issues or irregularities detected.</td></tr>'}
            </tbody>
        </table>
    </div>
</body>
</html>
"""
        return html

    @staticmethod
    def generate_validation_csv(result: ValidationResult) -> str:
        """Generate CSV string of validation findings."""
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow([
            "Severity",
            "Field",
            "TagName",
            "Expected",
            "Actual",
            "Description",
            "Suggested Correction",
            "Line",
            "Column",
            "Code",
        ])

        for issue in result.issues:
            writer.writerow([
                issue.severity.value,
                issue.field,
                issue.tag_name,
                issue.expected,
                issue.actual,
                issue.description,
                issue.suggestion,
                issue.line,
                issue.column,
                issue.code,
            ])

        return output.getvalue()

    @staticmethod
    def generate_validation_json(result: ValidationResult) -> Dict[str, Any]:
        """Generate structured JSON representation for programmatic export."""
        return {
            "file": result.file_path,
            "timestamp": datetime.datetime.now().isoformat(),
            "profile": result.profile_name,
            "is_valid": result.is_valid,
            "summary": {
                "total_checks": result.total_checks,
                "passed_checks": result.passed_checks,
                "errors": result.error_count,
                "warnings": result.warning_count,
                "info": result.info_count,
            },
            "issues": [i.to_dict() for i in result.issues],
        }

    @staticmethod
    def export_report(result: ValidationResult, target_path: str | Path) -> Tuple[bool, str | None]:
        """Export report to file detecting format from extension (.html, .csv, .json)."""
        path = Path(target_path)
        ext = path.suffix.lower()

        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            if ext == ".csv":
                content = ReportGenerator.generate_validation_csv(result)
                with open(path, "w", encoding="utf-8", newline="") as f:
                    f.write(content)
            elif ext == ".json":
                data = ReportGenerator.generate_validation_json(result)
                with open(path, "w", encoding="utf-8") as f:
                    json.dump(data, f, indent=2)
            else:  # Default to HTML
                content = ReportGenerator.generate_validation_html(result)
                with open(path, "w", encoding="utf-8") as f:
                    f.write(content)

            logger.info("Exported validation report to %s", path)
            return True, None
        except Exception as err:
            logger.error("Failed to export report to %s: %s", path, err)
            return False, str(err)

    @staticmethod
    def generate_comparison_html(result: ComparisonResult) -> str:
        """Generate styled dark-theme HTML report for comparison results."""
        timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        status_colors = {
            DiffType.UNCHANGED.value: ("#A6E3A1", "#11111B"),
            DiffType.MODIFIED.value: ("#F9E2AF", "#11111B"),
            DiffType.MISSING.value: ("#F38BA8", "#11111B"),
            DiffType.ADDED.value: ("#89DCEB", "#11111B"),
            DiffType.INVALID.value: ("#F38BA8", "#11111B"),
            DiffType.AMBIGUOUS.value: ("#CBA6F7", "#11111B"),
        }

        rows_html = []
        for d in result.diffs:
            bg_col, txt_col = status_colors.get(d.diff_type.value, ("#89B4FA", "#11111B"))
            rows_html.append(
                f"""
                <tr>
                    <td style="color:#89DCEB; font-weight:600;">{d.tag_name}</td>
                    <td><code>{d.field}</code></td>
                    <td style="color:#BAC2DE;">{'-' if d.ref_value is None else str(d.ref_value)}</td>
                    <td style="color:#CDD6F4;">{'-' if d.target_value is None else str(d.target_value)}</td>
                    <td><span style="background:{bg_col}; color:{txt_col}; padding:3px 8px; border-radius:4px; font-weight:bold; font-size:11px;">{d.diff_type.value}</span></td>
                    <td style="color:#A6ADC8; font-size:12px;">{d.details}</td>
                </tr>
                """
            )

        html = f"""<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <title>JSON Configuration Comparison Report</title>
    <style>
        body {{
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif;
            background: #181825;
            color: #CDD6F4;
            padding: 24px;
            margin: 0;
        }}
        h1 {{ color: #CDD6F4; font-size: 24px; margin-bottom: 4px; }}
        .subtitle {{ color: #A6ADC8; font-size: 14px; margin-bottom: 24px; }}
        .grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
            gap: 16px;
            margin-bottom: 24px;
        }}
        .card {{
            background: #1E1E2E;
            border-radius: 8px;
            padding: 16px;
            border: 1px solid #313244;
        }}
        .card-num {{ font-size: 26px; font-weight: bold; margin-top: 4px; }}
        .card-label {{ font-size: 11px; text-transform: uppercase; color: #A6ADC8; font-weight: 600; }}
        table {{
            width: 100%;
            border-collapse: collapse;
            margin-top: 12px;
            font-size: 13px;
        }}
        th, td {{
            padding: 10px 12px;
            border-bottom: 1px solid #313244;
            text-align: left;
            vertical-align: top;
        }}
        th {{
            background: #11111B;
            color: #BAC2DE;
            font-weight: 600;
        }}
        tr:hover {{ background: #24253a; }}
        code {{
            background: #313244;
            padding: 2px 6px;
            border-radius: 3px;
            font-family: Consolas, monospace;
            font-size: 12px;
            color: #F5C2E7;
        }}
    </style>
</head>
<body>
    <h1>JSON Configuration Comparison Report</h1>
    <div class="subtitle">Generated on {timestamp} using matching key: <strong>{result.matching_key}</strong></div>

    <div class="grid">
        <div class="card">
            <div class="card-label">Total Fields Compared</div>
            <div class="card-num" style="color: #89B4FA;">{result.total_compared}</div>
        </div>
        <div class="card">
            <div class="card-label">Unchanged</div>
            <div class="card-num" style="color: #A6E3A1;">{result.unchanged_count}</div>
        </div>
        <div class="card">
            <div class="card-label">Modified</div>
            <div class="card-num" style="color: #F9E2AF;">{result.modified_count}</div>
        </div>
        <div class="card">
            <div class="card-label">Missing in Target</div>
            <div class="card-num" style="color: #F38BA8;">{result.missing_count}</div>
        </div>
        <div class="card">
            <div class="card-label">Added in Target</div>
            <div class="card-num" style="color: #89DCEB;">{result.added_count}</div>
        </div>
        <div class="card">
            <div class="card-label">Ambiguous / Invalid</div>
            <div class="card-num" style="color: #CBA6F7;">{result.ambiguous_count + result.invalid_count}</div>
        </div>
    </div>

    <div class="card">
        <p><strong>Reference File:</strong> <code>{result.ref_path}</code></p>
        <p><strong>Target File:</strong> <code>{result.target_path}</code></p>
    </div>

    <h2 style="color:#CDD6F4; font-size: 18px; margin-top: 28px;">Comparison Differences Table ({len(result.diffs)})</h2>
    <div class="card" style="padding: 0; overflow-x: auto;">
        <table>
            <thead>
                <tr>
                    <th>TagName</th>
                    <th>Field</th>
                    <th>Reference Value</th>
                    <th>Target Value</th>
                    <th>Difference Status</th>
                    <th>Details</th>
                </tr>
            </thead>
            <tbody>
                {''.join(rows_html) if rows_html else '<tr><td colspan="6" style="text-align:center; padding: 24px; color:#A6E3A1; font-weight: bold;">No differences found. Configurations are identical!</td></tr>'}
            </tbody>
        </table>
    </div>
</body>
</html>
"""
        return html

    @staticmethod
    def generate_comparison_csv(result: ComparisonResult) -> str:
        """Generate CSV string of comparison findings."""
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow([
            "TagName",
            "Field",
            "Reference Value",
            "Target Value",
            "Difference Status",
            "Details",
        ])

        for d in result.diffs:
            writer.writerow([
                d.tag_name,
                d.field,
                str(d.ref_value) if d.ref_value is not None else "",
                str(d.target_value) if d.target_value is not None else "",
                d.diff_type.value,
                d.details,
            ])

        return output.getvalue()

    @staticmethod
    def generate_comparison_json(result: ComparisonResult) -> Dict[str, Any]:
        """Generate structured JSON representation of comparison result."""
        return {
            "reference_file": result.ref_path,
            "target_file": result.target_path,
            "matching_key": result.matching_key,
            "timestamp": datetime.datetime.now().isoformat(),
            "summary": {
                "total_compared": result.total_compared,
                "unchanged": result.unchanged_count,
                "modified": result.modified_count,
                "missing": result.missing_count,
                "added": result.added_count,
                "invalid": result.invalid_count,
                "ambiguous": result.ambiguous_count,
                "changes_count": result.changes_count,
            },
            "differences": [d.to_dict() for d in result.diffs],
        }

    @staticmethod
    def export_comparison_report(result: ComparisonResult, target_path: str | Path) -> Tuple[bool, str | None]:
        """Export comparison results to HTML, CSV, or JSON file."""
        path = Path(target_path)
        ext = path.suffix.lower()

        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            if ext == ".csv":
                content = ReportGenerator.generate_comparison_csv(result)
                with open(path, "w", encoding="utf-8", newline="") as f:
                    f.write(content)
            elif ext == ".json":
                data = ReportGenerator.generate_comparison_json(result)
                with open(path, "w", encoding="utf-8") as f:
                    json.dump(data, f, indent=2)
            else:  # HTML default
                content = ReportGenerator.generate_comparison_html(result)
                with open(path, "w", encoding="utf-8") as f:
                    f.write(content)

            logger.info("Exported comparison report to %s", path)
            return True, None
        except Exception as err:
            logger.error("Failed to export comparison report to %s: %s", path, err)
            return False, str(err)

    @staticmethod
    def generate_correction_html(report: CorrectionReport) -> str:
        """Generate a styled dark-theme HTML report for correction results."""
        timestamp = report.timestamp or datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        target_name = Path(report.target_file).name if report.target_file else "Configuration"

        applied_rows = []
        for item in report.applied_corrections:
            badge_color = "#A6E3A1" if item.is_safe else "#F9E2AF"
            orig_val = html_escape(json.dumps(item.original_value) if item.original_value is not None else "<none>")
            corr_val = html_escape(json.dumps(item.corrected_value) if item.corrected_value is not None else "<deleted>")
            applied_rows.append(
                f"""
                <tr>
                    <td><span style="background:{badge_color}; color:#11111B; padding:3px 8px; border-radius:4px; font-weight:bold; font-size:11px;">{item.action}</span></td>
                    <td><code>{html_escape(item.path)}</code></td>
                    <td style="color:#89DCEB; font-weight:600;">{html_escape(item.tag_name)}</td>
                    <td style="color:#F38BA8; font-family:monospace;">{orig_val}</td>
                    <td style="color:#A6E3A1; font-family:monospace;">{corr_val}</td>
                    <td style="color:#BAC2DE;">{html_escape(item.reason)}</td>
                </tr>
                """
            )

        rejected_rows = []
        for item in report.rejected_corrections:
            orig_val = html_escape(json.dumps(item.original_value) if item.original_value is not None else "<none>")
            corr_val = html_escape(json.dumps(item.corrected_value) if item.corrected_value is not None else "<deleted>")
            rejected_rows.append(
                f"""
                <tr>
                    <td><span style="background:#6C7086; color:#CDD6F4; padding:3px 8px; border-radius:4px; font-weight:bold; font-size:11px;">{item.action}</span></td>
                    <td><code>{html_escape(item.path)}</code></td>
                    <td style="color:#89DCEB;">{html_escape(item.tag_name)}</td>
                    <td style="color:#BAC2DE; font-family:monospace;">{orig_val}</td>
                    <td style="color:#BAC2DE; font-family:monospace;">{corr_val}</td>
                    <td style="color:#A6ADC8;">{html_escape(item.reason)}</td>
                </tr>
                """
            )

        unresolved_list = []
        for issue in report.unresolved_issues:
            unresolved_list.append(f"<li style='margin-bottom:6px;'>{html_escape(issue)}</li>")

        html = f"""<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <title>JSON Correction Audit Report - {target_name}</title>
    <style>
        body {{
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif;
            background: #181825;
            color: #CDD6F4;
            padding: 24px;
            margin: 0;
        }}
        h1 {{ color: #CDD6F4; font-size: 24px; margin-bottom: 4px; }}
        .subtitle {{ color: #A6ADC8; font-size: 14px; margin-bottom: 24px; }}
        .grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
            gap: 16px;
            margin-bottom: 24px;
        }}
        .card {{
            background: #1E1E2E;
            border-radius: 8px;
            padding: 16px;
            border: 1px solid #313244;
        }}
        .card-num {{ font-size: 28px; font-weight: bold; margin-top: 4px; }}
        .card-label {{ font-size: 11px; text-transform: uppercase; color: #A6ADC8; font-weight: 600; }}
        table {{
            width: 100%;
            border-collapse: collapse;
            margin-top: 12px;
            font-size: 13px;
        }}
        th, td {{
            padding: 10px 14px;
            text-align: left;
            border-bottom: 1px solid #313244;
        }}
        th {{
            background: #1E1E2E;
            color: #BAC2DE;
            font-size: 11px;
            text-transform: uppercase;
            font-weight: 700;
        }}
        tr:hover {{ background: #1E1E2E80; }}
        code {{
            background: #11111B;
            padding: 2px 6px;
            border-radius: 4px;
            font-size: 12px;
            color: #F5C2E7;
        }}
        .section-box {{
            background: #1E1E2E;
            border-radius: 8px;
            border: 1px solid #313244;
            padding: 20px;
            margin-bottom: 24px;
        }}
        .warning-box {{
            background: #2a1f26;
            border: 1px solid #F38BA8;
            border-radius: 8px;
            padding: 16px;
            margin-bottom: 24px;
        }}
    </style>
</head>
<body>
    <h1>Automatic JSON Correction Audit Report</h1>
    <div class="subtitle">
        Target File: <b>{html_escape(report.target_file)}</b> &nbsp;|&nbsp;
        Mode: <b>{report.mode}</b> &nbsp;|&nbsp;
        Timestamp: <b>{timestamp}</b>
        {f"<br>Reference File: <b>{html_escape(report.reference_file)}</b>" if report.reference_file else ""}
        {f"<br>Backup File: <b>{html_escape(report.backup_file)}</b>" if report.backup_file else ""}
        {f"<br>Saved File: <b>{html_escape(report.output_file)}</b>" if report.output_file else ""}
    </div>

    <div class="grid">
        <div class="card">
            <div class="card-label">Proposed Corrections</div>
            <div class="card-num" style="color: #89B4FA;">{report.total_proposed}</div>
        </div>
        <div class="card">
            <div class="card-label">Applied Corrections</div>
            <div class="card-num" style="color: #A6E3A1;">{report.total_applied}</div>
        </div>
        <div class="card">
            <div class="card-label">Rejected / Unapplied</div>
            <div class="card-num" style="color: #F9E2AF;">{report.total_rejected}</div>
        </div>
        <div class="card">
            <div class="card-label">Unresolved Issues</div>
            <div class="card-num" style="color: {'#F38BA8' if report.unresolved_issues else '#A6E3A1'};">{len(report.unresolved_issues)}</div>
        </div>
    </div>

    {f'''
    <div class="warning-box">
        <h3 style="margin-top:0; color:#F38BA8;">Unresolved Issues Requiring Attention</h3>
        <ul style="margin-bottom:0; padding-left:20px; color:#FAB387;">
            {''.join(unresolved_list)}
        </ul>
    </div>
    ''' if report.unresolved_issues else ''}

    <div class="section-box">
        <h3 style="margin-top:0;">Applied Corrections ({len(report.applied_corrections)})</h3>
        {f'''
        <table>
            <thead>
                <tr>
                    <th>Action</th>
                    <th>Key Path</th>
                    <th>Tag / Field</th>
                    <th>Original Value</th>
                    <th>Corrected Value</th>
                    <th>Reason</th>
                </tr>
            </thead>
            <tbody>
                {''.join(applied_rows)}
            </tbody>
        </table>
        ''' if applied_rows else '<p style="color:#A6ADC8;">No corrections were applied.</p>'}
    </div>

    {f'''
    <div class="section-box">
        <h3 style="margin-top:0; color:#BAC2DE;">Rejected / Skipped Corrections ({len(report.rejected_corrections)})</h3>
        <table>
            <thead>
                <tr>
                    <th>Action</th>
                    <th>Key Path</th>
                    <th>Tag / Field</th>
                    <th>Original Value</th>
                    <th>Proposed Value</th>
                    <th>Reason</th>
                </tr>
            </thead>
            <tbody>
                {''.join(rejected_rows)}
            </tbody>
        </table>
    </div>
    ''' if rejected_rows else ''}
</body>
</html>
"""
        return html

    @staticmethod
    def generate_correction_csv(report: CorrectionReport) -> str:
        """Export applied and rejected corrections to CSV format."""
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(["Status", "Action", "Path", "Tag", "Original Value", "Corrected Value", "Reason", "Is Safe"])

        for item in report.applied_corrections:
            writer.writerow([
                "APPLIED",
                item.action,
                item.path,
                item.tag_name,
                json.dumps(item.original_value) if item.original_value is not None else "",
                json.dumps(item.corrected_value) if item.corrected_value is not None else "",
                item.reason,
                "YES" if item.is_safe else "NO",
            ])

        for item in report.rejected_corrections:
            writer.writerow([
                "REJECTED",
                item.action,
                item.path,
                item.tag_name,
                json.dumps(item.original_value) if item.original_value is not None else "",
                json.dumps(item.corrected_value) if item.corrected_value is not None else "",
                item.reason,
                "YES" if item.is_safe else "NO",
            ])

        return output.getvalue()

    @staticmethod
    def generate_correction_json(report: CorrectionReport) -> Dict[str, Any]:
        """Export correction results in structured JSON dictionary."""
        return report.to_dict()

    @staticmethod
    def export_correction_report(report: CorrectionReport, target_path: str | Path) -> Tuple[bool, str | None]:
        """Export correction results to HTML, CSV, or JSON file."""
        path = Path(target_path)
        ext = path.suffix.lower()

        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            if ext == ".csv":
                content = ReportGenerator.generate_correction_csv(report)
                with open(path, "w", encoding="utf-8", newline="") as f:
                    f.write(content)
            elif ext == ".json":
                data = ReportGenerator.generate_correction_json(report)
                with open(path, "w", encoding="utf-8") as f:
                    json.dump(data, f, indent=2)
            else:  # HTML default
                content = ReportGenerator.generate_correction_html(report)
                with open(path, "w", encoding="utf-8") as f:
                    f.write(content)

            logger.info("Exported correction report to %s", path)
            return True, None
        except Exception as err:
            logger.error("Failed to export correction report to %s: %s", path, err)
            return False, str(err)
