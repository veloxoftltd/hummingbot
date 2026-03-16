# Phase 9: Comprehensive Reporting - Context

**Gathered:** 2026-03-16
**Status:** Ready for planning

<domain>
## Phase Boundary

Users can generate professional-grade reports that consolidate all backtesting results. This includes quantstats tear sheets with 70+ metrics, regime-aware performance analysis, an index page linking all reports, and multi-format exports (HTML, markdown, JSON).

</domain>

<decisions>
## Implementation Decisions

### Quantstats Integration
- Standalone HTML tear sheet per strategy using `quantstats.reports.html()`
- Benchmark: buy-and-hold of the traded asset (not BTC)
- Include full monthly/yearly return tables and heatmaps (not charts-only)
- Output path: `data/reports/{strategy}_{date}.html`
- Leverage quantstats' built-in 70+ metrics (REPORT-02 satisfied by library)

### Report Consolidation
- Generate `index.html` that links to all reports (comparison, optimization, stress, tearsheets)
- Index shows summary metrics (Sharpe, PnL, drawdown) inline before link to full report
- Regenerate index automatically whenever any report is created
- Bidirectional linking: each report has "Related Reports" section linking to index and peers

### Export Formats
- Auto-generate triad of files: `.html` + `.md` + `.json` for each report
- Markdown contains tables + summary text (not embedded images)
- JSON contains raw metrics for programmatic access
- All three files saved in same folder: `data/reports/`

### Regime Analysis
- Separate equity curves per regime (trending-only and ranging-only side-by-side)
- Full metrics breakdown per regime: Sharpe, PF, win rate, drawdown for each
- ADX histogram showing distribution of values during trading periods
- Regime classification based on ADX at entry time (not position duration)
- Uses established ADX 25 threshold (from prior phases)

### Claude's Discretion
- Exact HTML styling for index page (follow existing dark theme pattern)
- ADX histogram bin size and styling
- Markdown table formatting details
- JSON schema structure for raw metrics export

</decisions>

<code_context>
## Existing Code Insights

### Reusable Assets
- `comparison_report.py`: NormalizedBacktestResult dataclass, HTML generation pattern, regime breakdown calculation
- `optimization_report.py`: Plotly scatter chart integration, trial results table, JSON params export
- `stress_test_report.py`: Monte Carlo confidence bands, metrics table formatting, worst-case callout
- All share consistent CSS dark theme styling with CSS variables

### Established Patterns
- HTML reports with inline CSS (no external dependencies except Plotly CDN)
- Plotly for interactive charts (fill='toself' for bands, scatter for comparison)
- Dark theme: `--bg-primary: #1a1a2e`, `--bg-secondary: #16213e`, accent colors
- `merge_asof` with direction="backward" for timestamp alignment
- Reports generated to `data/` subdirectories

### Integration Points
- Extend existing report modules with export_markdown() and export_json() functions
- Add index generation function that scans `data/reports/` directory
- Integrate quantstats for tear sheet generation
- Regime breakdown calculation already in comparison_report.py (reuse pattern)

</code_context>

<specifics>
## Specific Ideas

- quantstats handles 70+ metrics internally - no need to calculate manually (satisfies REPORT-02)
- Index page should use same dark theme as other reports for consistency
- JSON export enables future integrations (dashboards, automated analysis)
- Monthly returns heatmap from quantstats provides clear visual of performance patterns

</specifics>

<deferred>
## Deferred Ideas

None - discussion stayed within phase scope

</deferred>

---

*Phase: 09-comprehensive-reporting*
*Context gathered: 2026-03-16*
