"""Tests for report_exporter.py - multi-format export system."""
import pytest

# Skip all tests until implementation exists
pytestmark = pytest.mark.skip(reason="Wave 0: stubs - implementation pending in Wave 1")


class TestDecimalEncoder:
    """Tests for DecimalEncoder JSON encoder - Plan 09-02 Task 1"""

    def test_serializes_decimal_to_float(self):
        """DecimalEncoder serializes Decimal to float"""
        pass

    def test_serializes_numpy_types(self):
        """Handle numpy types in JSON serialization (np.float64, np.int64)"""
        pass

    def test_fallback_to_str_for_unknown_types(self):
        """Non-serializable types fall back to str()"""
        pass


class TestGenerateMarkdown:
    """Tests for generate_markdown() - Plan 09-02 Task 1"""

    def test_creates_valid_markdown_with_tables(self):
        """generate_markdown() creates valid markdown with tables"""
        pass

    def test_includes_title_and_timestamp(self):
        """Markdown includes title and generation timestamp"""
        pass


class TestGenerateJson:
    """Tests for generate_json() - Plan 09-02 Task 1"""

    def test_creates_valid_json_with_metrics(self):
        """generate_json() creates valid JSON with metrics"""
        pass

    def test_includes_report_type_and_date(self):
        """JSON includes report_type, strategy_name, date"""
        pass


class TestExportReportTriad:
    """Tests for export_report_triad() - Plan 09-02 Task 1"""

    def test_creates_all_three_files(self):
        """export_report_triad() creates all three files (.html, .md, .json)"""
        pass

    def test_returns_path_dict(self):
        """Returns dict mapping format to path"""
        pass
