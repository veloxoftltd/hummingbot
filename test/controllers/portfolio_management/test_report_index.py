"""Tests for report_index.py - index generation and bidirectional linking."""
import json

from controllers.portfolio_management.report_index import (
    add_related_reports_section,
    regenerate_report_index,
    scan_reports,
)


class TestScanReports:
    """Tests for scan_reports() - Plan 09-04 Task 1"""

    def test_scans_json_files_in_directory(self, tmp_path):
        """regenerate_report_index() scans data/reports/*.json for report metadata"""
        # Create sample JSON files
        report1 = {
            "report_type": "tearsheet",
            "strategy_name": "StrategyA",
            "date": "2026-03-16",
            "sharpe_ratio": 1.5,
            "net_pnl_pct": 0.15,
            "max_drawdown_pct": -0.08,
        }
        (tmp_path / "report1.json").write_text(json.dumps(report1))

        report2 = {
            "report_type": "comparison",
            "strategy_name": "StrategyB",
            "date": "2026-03-15",
            "sharpe_ratio": 1.2,
            "net_pnl_pct": 0.10,
            "max_drawdown_pct": -0.05,
        }
        (tmp_path / "report2.json").write_text(json.dumps(report2))

        # Scan reports
        reports = scan_reports(tmp_path)

        assert len(reports) == 2
        assert reports[0]["strategy_name"] in ["StrategyA", "StrategyB"]


class TestRegenerateReportIndex:
    """Tests for regenerate_report_index() - Plan 09-04 Task 1"""

    def test_groups_reports_by_type(self, tmp_path):
        """Index groups reports by type (tearsheet, comparison, optimization, stress)"""
        # Create reports of different types
        for i, report_type in enumerate(["tearsheet", "comparison", "optimization", "stress"]):
            report = {
                "report_type": report_type,
                "strategy_name": f"Strategy{i}",
                "date": f"2026-03-{15 + i}",
                "sharpe_ratio": 1.0 + i * 0.1,
                "net_pnl_pct": 0.10,
                "max_drawdown_pct": -0.05,
            }
            (tmp_path / f"report_{report_type}.json").write_text(json.dumps(report))
            # Also create corresponding HTML file
            (tmp_path / f"report_{report_type}.html").write_text("<html><body>Test</body></html>")

        # Generate index
        index_path = regenerate_report_index(tmp_path)

        assert index_path.exists()
        content = index_path.read_text()

        # Check for section headers
        assert "Tearsheets" in content or "tearsheet" in content.lower()
        assert "Comparison" in content or "comparison" in content.lower()
        assert "Optimization" in content or "optimization" in content.lower()
        assert "Stress" in content or "stress" in content.lower()

    def test_shows_inline_metrics(self, tmp_path):
        """Index shows Sharpe, PnL, drawdown inline for each report"""
        report = {
            "report_type": "tearsheet",
            "strategy_name": "TestStrategy",
            "date": "2026-03-16",
            "sharpe_ratio": 1.55,
            "net_pnl_pct": 0.1234,
            "max_drawdown_pct": -0.0856,
        }
        (tmp_path / "test_report.json").write_text(json.dumps(report))
        (tmp_path / "test_report.html").write_text("<html><body>Test</body></html>")

        index_path = regenerate_report_index(tmp_path)
        content = index_path.read_text()

        # Check for metrics display (Sharpe, PnL, drawdown)
        assert "1.55" in content or "1.5" in content  # Sharpe
        assert "TestStrategy" in content

    def test_sorted_by_date_newest_first(self, tmp_path):
        """Index sorted by date (newest first)"""
        # Create reports with different dates
        for i, date in enumerate(["2026-03-10", "2026-03-15", "2026-03-12"]):
            report = {
                "report_type": "tearsheet",
                "strategy_name": f"Strategy_{date}",
                "date": date,
                "sharpe_ratio": 1.0,
                "net_pnl_pct": 0.10,
                "max_drawdown_pct": -0.05,
            }
            (tmp_path / f"report_{i}.json").write_text(json.dumps(report))
            (tmp_path / f"report_{i}.html").write_text("<html><body>Test</body></html>")

        index_path = regenerate_report_index(tmp_path)
        content = index_path.read_text()

        # Find positions of strategy names in the content
        pos_15 = content.find("Strategy_2026-03-15")
        pos_12 = content.find("Strategy_2026-03-12")
        pos_10 = content.find("Strategy_2026-03-10")

        # Newest (03-15) should appear before older dates
        assert pos_15 < pos_12 < pos_10, "Reports should be sorted by date, newest first"

    def test_creates_index_with_empty_directory(self, tmp_path):
        """Creates index.html even with empty reports directory"""
        index_path = regenerate_report_index(tmp_path)

        assert index_path.exists()
        content = index_path.read_text()
        assert "Backtesting Reports" in content
        assert "0 reports" in content.lower() or "Total: 0" in content


class TestAddRelatedReportsSection:
    """Tests for add_related_reports_section() - Plan 09-04 Task 2"""

    def test_inserts_related_reports_before_body_close(self, tmp_path):
        """add_related_reports_section() inserts 'Related Reports' before </body>"""
        # Create report JSON and HTML
        report = {
            "report_type": "tearsheet",
            "strategy_name": "TestStrategy",
            "date": "2026-03-16",
        }
        (tmp_path / "test_report.json").write_text(json.dumps(report))
        (tmp_path / "test_report.html").write_text("<html><body><h1>Test</h1></body></html>")

        # Add related reports section
        add_related_reports_section(tmp_path / "test_report.html", tmp_path)

        content = (tmp_path / "test_report.html").read_text()
        assert "Related Reports" in content
        # Section should appear before </body>
        related_pos = content.find("Related Reports")
        body_close_pos = content.find("</body>")
        assert related_pos < body_close_pos

    def test_includes_link_to_index(self, tmp_path):
        """Related section includes link to index"""
        report = {
            "report_type": "tearsheet",
            "strategy_name": "TestStrategy",
            "date": "2026-03-16",
        }
        (tmp_path / "test_report.json").write_text(json.dumps(report))
        (tmp_path / "test_report.html").write_text("<html><body><h1>Test</h1></body></html>")

        add_related_reports_section(tmp_path / "test_report.html", tmp_path)

        content = (tmp_path / "test_report.html").read_text()
        assert 'href="index.html"' in content
        assert "Back to Index" in content

    def test_includes_links_to_same_type_reports(self, tmp_path):
        """Related section includes links to same-type reports"""
        # Create two reports of the same type
        for name in ["report_a", "report_b"]:
            report = {
                "report_type": "tearsheet",
                "strategy_name": name.replace("_", " ").title(),
                "date": "2026-03-16",
            }
            (tmp_path / f"{name}.json").write_text(json.dumps(report))
            (tmp_path / f"{name}.html").write_text("<html><body><h1>Test</h1></body></html>")

        # Add related reports to first report
        add_related_reports_section(tmp_path / "report_a.html", tmp_path)

        content = (tmp_path / "report_a.html").read_text()
        # Should link to report_b (same type)
        assert "report_b.html" in content

    def test_idempotent_no_duplicate_sections(self, tmp_path):
        """Does not modify if section already exists"""
        report = {
            "report_type": "tearsheet",
            "strategy_name": "TestStrategy",
            "date": "2026-03-16",
        }
        (tmp_path / "test_report.json").write_text(json.dumps(report))
        (tmp_path / "test_report.html").write_text("<html><body><h1>Test</h1></body></html>")

        # Call twice
        add_related_reports_section(tmp_path / "test_report.html", tmp_path)
        first_content = (tmp_path / "test_report.html").read_text()

        add_related_reports_section(tmp_path / "test_report.html", tmp_path)
        second_content = (tmp_path / "test_report.html").read_text()

        # Content should be identical (no duplicate sections)
        assert first_content == second_content
        # Should only have one "Related Reports" section
        assert second_content.count("Related Reports") == 1
