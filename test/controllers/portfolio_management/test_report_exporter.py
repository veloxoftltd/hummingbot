"""Tests for report_exporter.py - multi-format export system."""
import json
import tempfile
from decimal import Decimal
from pathlib import Path

import numpy as np
import pytest


class TestDecimalEncoder:
    """Tests for DecimalEncoder JSON encoder - Plan 09-02 Task 1"""

    def test_serializes_decimal_to_float(self):
        """DecimalEncoder serializes Decimal to float"""
        from controllers.portfolio_management.report_exporter import DecimalEncoder

        data = {"value": Decimal("3.14159")}
        result = json.dumps(data, cls=DecimalEncoder)
        parsed = json.loads(result)

        assert parsed["value"] == pytest.approx(3.14159)

    def test_serializes_numpy_types(self):
        """Handle numpy types in JSON serialization (np.float64, np.int64)"""
        from controllers.portfolio_management.report_exporter import DecimalEncoder

        data = {
            "float_val": np.float64(3.14159),
            "int_val": np.int64(42),
        }
        result = json.dumps(data, cls=DecimalEncoder)
        parsed = json.loads(result)

        assert parsed["float_val"] == pytest.approx(3.14159)
        assert parsed["int_val"] == 42

    def test_fallback_to_str_for_unknown_types(self):
        """Non-serializable types fall back to str()"""
        from controllers.portfolio_management.report_exporter import DecimalEncoder

        class CustomObj:
            def __str__(self):
                return "custom_value"

        data = {"obj": CustomObj()}
        result = json.dumps(data, cls=DecimalEncoder)
        parsed = json.loads(result)

        assert parsed["obj"] == "custom_value"


class TestGenerateMarkdown:
    """Tests for generate_markdown() - Plan 09-02 Task 1"""

    def test_creates_valid_markdown_with_tables(self):
        """generate_markdown() creates valid markdown with tables"""
        from controllers.portfolio_management.report_exporter import generate_markdown

        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = Path(tmpdir) / "test_report.md"
            metrics = {
                "sharpe_ratio": 1.5,
                "profit_factor": 2.0,
                "max_drawdown": -0.15,
            }

            result_path = generate_markdown(
                title="Test Report",
                metrics=metrics,
                output_path=output_path,
            )

            assert result_path.exists()
            content = result_path.read_text()

            # Check for markdown table markers
            assert "|" in content
            assert "Test Report" in content
            assert "sharpe_ratio" in content

    def test_includes_title_and_timestamp(self):
        """Markdown includes title and generation timestamp"""
        from controllers.portfolio_management.report_exporter import generate_markdown

        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = Path(tmpdir) / "test_report.md"
            metrics = {"value": 1.0}

            result_path = generate_markdown(
                title="My Custom Title",
                metrics=metrics,
                output_path=output_path,
            )

            content = result_path.read_text()
            assert "My Custom Title" in content
            assert "Generated" in content

    def test_includes_optional_sections(self):
        """Markdown includes optional text sections"""
        from controllers.portfolio_management.report_exporter import generate_markdown

        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = Path(tmpdir) / "test_report.md"
            metrics = {"value": 1.0}
            sections = {
                "Summary": "This is a summary section.",
                "Notes": "These are some notes.",
            }

            result_path = generate_markdown(
                title="Test Report",
                metrics=metrics,
                sections=sections,
                output_path=output_path,
            )

            content = result_path.read_text()
            assert "## Summary" in content
            assert "This is a summary section." in content
            assert "## Notes" in content


class TestGenerateJson:
    """Tests for generate_json() - Plan 09-02 Task 1"""

    def test_creates_valid_json_with_metrics(self):
        """generate_json() creates valid JSON with metrics"""
        from controllers.portfolio_management.report_exporter import generate_json

        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = Path(tmpdir) / "test_report.json"
            metrics = {
                "sharpe_ratio": 1.5,
                "profit_factor": 2.0,
            }

            result_path = generate_json(
                report_type="comparison",
                strategy_name="test_strategy",
                metrics=metrics,
                output_path=output_path,
            )

            assert result_path.exists()
            with open(result_path) as f:
                data = json.load(f)

            assert data["sharpe_ratio"] == 1.5
            assert data["profit_factor"] == 2.0

    def test_includes_report_type_and_date(self):
        """JSON includes report_type, strategy_name, date"""
        from controllers.portfolio_management.report_exporter import generate_json

        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = Path(tmpdir) / "test_report.json"
            metrics = {"value": 1.0}

            result_path = generate_json(
                report_type="optimization",
                strategy_name="my_strategy",
                metrics=metrics,
                output_path=output_path,
            )

            with open(result_path) as f:
                data = json.load(f)

            assert data["report_type"] == "optimization"
            assert data["strategy_name"] == "my_strategy"
            assert "date" in data

    def test_merges_extra_data(self):
        """JSON merges extra_data into output"""
        from controllers.portfolio_management.report_exporter import generate_json

        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = Path(tmpdir) / "test_report.json"
            metrics = {"value": 1.0}
            extra_data = {"custom_field": "custom_value", "nested": {"key": "val"}}

            result_path = generate_json(
                report_type="test",
                strategy_name="test",
                metrics=metrics,
                output_path=output_path,
                extra_data=extra_data,
            )

            with open(result_path) as f:
                data = json.load(f)

            assert data["custom_field"] == "custom_value"
            assert data["nested"]["key"] == "val"


class TestExportReportTriad:
    """Tests for export_report_triad() - Plan 09-02 Task 1"""

    def test_creates_all_three_files(self):
        """export_report_triad() creates all three files (.html, .md, .json)"""
        from controllers.portfolio_management.report_exporter import export_report_triad

        with tempfile.TemporaryDirectory() as tmpdir:
            base_path = Path(tmpdir) / "test_report"
            metrics = {"sharpe_ratio": 1.5}
            html_content = "<html><body>Test</body></html>"

            export_report_triad(
                report_type="comparison",
                strategy_name="test_strategy",
                metrics=metrics,
                html_content=html_content,
                base_path=base_path,
            )

            assert (base_path.parent / (base_path.name + ".html")).exists()
            assert (base_path.parent / (base_path.name + ".md")).exists()
            assert (base_path.parent / (base_path.name + ".json")).exists()

    def test_returns_path_dict(self):
        """Returns dict mapping format to path"""
        from controllers.portfolio_management.report_exporter import export_report_triad

        with tempfile.TemporaryDirectory() as tmpdir:
            base_path = Path(tmpdir) / "test_report"
            metrics = {"value": 1.0}
            html_content = "<html><body>Test</body></html>"

            paths = export_report_triad(
                report_type="comparison",
                strategy_name="test_strategy",
                metrics=metrics,
                html_content=html_content,
                base_path=base_path,
            )

            assert "html" in paths
            assert "md" in paths
            assert "json" in paths
            assert paths["html"].suffix == ".html"
            assert paths["md"].suffix == ".md"
            assert paths["json"].suffix == ".json"

    def test_handles_decimal_in_metrics(self):
        """Handles Decimal values in metrics for JSON export"""
        from controllers.portfolio_management.report_exporter import export_report_triad

        with tempfile.TemporaryDirectory() as tmpdir:
            base_path = Path(tmpdir) / "test_report"
            metrics = {"value": Decimal("3.14159")}
            html_content = "<html><body>Test</body></html>"

            paths = export_report_triad(
                report_type="comparison",
                strategy_name="test_strategy",
                metrics=metrics,
                html_content=html_content,
                base_path=base_path,
            )

            with open(paths["json"]) as f:
                data = json.load(f)

            assert data["value"] == pytest.approx(3.14159)
