"""Tests for report_index.py - index generation and bidirectional linking."""
import pytest

# Skip all tests until implementation exists
pytestmark = pytest.mark.skip(reason="Wave 0: stubs - implementation pending in Wave 2")


class TestScanReports:
    """Tests for scan_reports() - Plan 09-04 Task 1"""

    def test_scans_json_files_in_directory(self):
        """regenerate_report_index() scans data/reports/*.json for report metadata"""
        pass


class TestRegenerateReportIndex:
    """Tests for regenerate_report_index() - Plan 09-04 Task 1"""

    def test_groups_reports_by_type(self):
        """Index groups reports by type (tearsheet, comparison, optimization, stress)"""
        pass

    def test_shows_inline_metrics(self):
        """Index shows Sharpe, PnL, drawdown inline for each report"""
        pass

    def test_sorted_by_date_newest_first(self):
        """Index sorted by date (newest first)"""
        pass

    def test_creates_index_with_empty_directory(self):
        """Creates index.html even with empty reports directory"""
        pass


class TestAddRelatedReportsSection:
    """Tests for add_related_reports_section() - Plan 09-04 Task 2"""

    def test_inserts_related_reports_before_body_close(self):
        """add_related_reports_section() inserts 'Related Reports' before </body>"""
        pass

    def test_includes_link_to_index(self):
        """Related section includes link to index"""
        pass

    def test_includes_links_to_same_type_reports(self):
        """Related section includes links to same-type reports"""
        pass

    def test_idempotent_no_duplicate_sections(self):
        """Does not modify if section already exists"""
        pass
