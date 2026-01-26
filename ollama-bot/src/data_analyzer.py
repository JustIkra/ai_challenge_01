"""Data analyzer module for parsing and summarizing data files."""

import csv
import json
import re
from collections import Counter
from dataclasses import dataclass
from io import StringIO
from typing import Any


@dataclass
class DataSummary:
    """Summary of analyzed data."""

    file_type: str
    row_count: int
    columns: list[str] | None
    sample_data: str
    statistics: dict[str, Any]


class DataAnalyzer:
    """Analyze CSV, JSON, and log files."""

    MAX_SAMPLE_ROWS = 10
    MAX_CONTEXT_CHARS = 3000  # Limit context size for LLM

    def analyze(self, content: bytes, filename: str) -> DataSummary:
        """Analyze file content and return summary."""
        text = content.decode("utf-8", errors="ignore")

        if filename.endswith(".csv"):
            return self._analyze_csv(text)
        elif filename.endswith(".json"):
            return self._analyze_json(text)
        elif filename.endswith(".log") or "log" in filename.lower():
            return self._analyze_log(text)
        else:
            # Try to detect format
            if text.strip().startswith("[") or text.strip().startswith("{"):
                return self._analyze_json(text)
            elif "," in text.split("\n")[0]:
                return self._analyze_csv(text)
            else:
                return self._analyze_log(text)

    def _analyze_csv(self, text: str) -> DataSummary:
        """Analyze CSV data."""
        reader = csv.DictReader(StringIO(text))
        rows = list(reader)

        if not rows:
            return DataSummary(
                file_type="csv",
                row_count=0,
                columns=[],
                sample_data="Empty file",
                statistics={},
            )

        columns = list(rows[0].keys())
        stats = self._compute_csv_stats(rows, columns)

        # Sample data
        sample_rows = rows[: self.MAX_SAMPLE_ROWS]
        sample = self._format_csv_sample(sample_rows, columns)

        return DataSummary(
            file_type="csv",
            row_count=len(rows),
            columns=columns,
            sample_data=sample,
            statistics=stats,
        )

    def _compute_csv_stats(
        self, rows: list[dict], columns: list[str]
    ) -> dict[str, Any]:
        """Compute statistics for CSV data."""
        stats = {}

        for col in columns:
            values = [r.get(col, "") for r in rows if r.get(col)]

            # Count unique values
            counter = Counter(values)

            # For columns with few unique values, show distribution
            if len(counter) <= 10:
                stats[f"{col}_distribution"] = dict(counter.most_common(10))
            else:
                stats[f"{col}_unique_count"] = len(counter)
                stats[f"{col}_top_5"] = dict(counter.most_common(5))

            # Try numeric stats
            numeric_values = []
            for v in values:
                try:
                    numeric_values.append(float(v))
                except (ValueError, TypeError):
                    pass

            if numeric_values and len(numeric_values) > len(values) * 0.5:
                stats[f"{col}_avg"] = round(
                    sum(numeric_values) / len(numeric_values), 2
                )
                stats[f"{col}_min"] = min(numeric_values)
                stats[f"{col}_max"] = max(numeric_values)

        return stats

    def _format_csv_sample(
        self, rows: list[dict], columns: list[str]
    ) -> str:
        """Format CSV sample as readable text."""
        lines = [", ".join(columns)]
        for row in rows:
            line = ", ".join(str(row.get(c, "")) for c in columns)
            lines.append(line)
        return "\n".join(lines)

    def _analyze_json(self, text: str) -> DataSummary:
        """Analyze JSON data."""
        try:
            data = json.loads(text)
        except json.JSONDecodeError as e:
            return DataSummary(
                file_type="json",
                row_count=0,
                columns=None,
                sample_data=f"Invalid JSON: {e}",
                statistics={},
            )

        if isinstance(data, list):
            return self._analyze_json_array(data)
        elif isinstance(data, dict):
            return self._analyze_json_object(data)
        else:
            return DataSummary(
                file_type="json",
                row_count=1,
                columns=None,
                sample_data=str(data)[:500],
                statistics={},
            )

    def _analyze_json_array(self, data: list) -> DataSummary:
        """Analyze JSON array."""
        if not data:
            return DataSummary(
                file_type="json",
                row_count=0,
                columns=None,
                sample_data="Empty array",
                statistics={},
            )

        # Get keys from first object
        columns = None
        if isinstance(data[0], dict):
            columns = list(data[0].keys())

        # Compute stats for object arrays
        stats = {}
        if columns:
            for col in columns:
                values = [
                    item.get(col)
                    for item in data
                    if isinstance(item, dict) and item.get(col) is not None
                ]
                if values:
                    counter = Counter(str(v) for v in values)
                    if len(counter) <= 10:
                        stats[f"{col}_distribution"] = dict(counter.most_common(10))
                    else:
                        stats[f"{col}_top_5"] = dict(counter.most_common(5))

        # Sample
        sample = json.dumps(data[: self.MAX_SAMPLE_ROWS], indent=2, default=str)
        if len(sample) > self.MAX_CONTEXT_CHARS:
            sample = sample[: self.MAX_CONTEXT_CHARS] + "\n..."

        return DataSummary(
            file_type="json",
            row_count=len(data),
            columns=columns,
            sample_data=sample,
            statistics=stats,
        )

    def _analyze_json_object(self, data: dict) -> DataSummary:
        """Analyze single JSON object."""
        sample = json.dumps(data, indent=2, default=str)
        if len(sample) > self.MAX_CONTEXT_CHARS:
            sample = sample[: self.MAX_CONTEXT_CHARS] + "\n..."

        return DataSummary(
            file_type="json",
            row_count=1,
            columns=list(data.keys()),
            sample_data=sample,
            statistics={"keys": list(data.keys())},
        )

    def _analyze_log(self, text: str) -> DataSummary:
        """Analyze log file."""
        lines = text.strip().split("\n")

        # Common patterns
        error_pattern = re.compile(r"\b(error|exception|fail|fatal)\b", re.I)
        warn_pattern = re.compile(r"\b(warn|warning)\b", re.I)
        status_pattern = re.compile(r"\b([45]\d{2})\b")
        ip_pattern = re.compile(r"\b(\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})\b")

        stats = {
            "total_lines": len(lines),
            "error_lines": 0,
            "warning_lines": 0,
            "status_codes": Counter(),
            "ips": Counter(),
            "error_samples": [],
        }

        for line in lines:
            if error_pattern.search(line):
                stats["error_lines"] += 1
                if len(stats["error_samples"]) < 5:
                    stats["error_samples"].append(line[:200])

            if warn_pattern.search(line):
                stats["warning_lines"] += 1

            for status in status_pattern.findall(line):
                stats["status_codes"][status] += 1

            for ip in ip_pattern.findall(line):
                stats["ips"][ip] += 1

        # Convert counters to dicts
        stats["status_codes"] = dict(stats["status_codes"].most_common(10))
        stats["ips"] = dict(stats["ips"].most_common(10))

        # Sample
        sample = "\n".join(lines[: self.MAX_SAMPLE_ROWS])

        return DataSummary(
            file_type="log",
            row_count=len(lines),
            columns=None,
            sample_data=sample,
            statistics=stats,
        )

    def format_for_llm(self, summary: DataSummary, filename: str) -> str:
        """Format data summary as context for LLM."""
        parts = [
            f"=== Data Analysis: {filename} ===",
            f"File type: {summary.file_type}",
            f"Total records: {summary.row_count}",
        ]

        if summary.columns:
            parts.append(f"Columns: {', '.join(summary.columns)}")

        parts.append("\n--- Statistics ---")
        for key, value in summary.statistics.items():
            if isinstance(value, dict):
                parts.append(f"{key}:")
                for k, v in list(value.items())[:10]:
                    parts.append(f"  {k}: {v}")
            elif isinstance(value, list):
                parts.append(f"{key}: {', '.join(str(v) for v in value[:10])}")
            else:
                parts.append(f"{key}: {value}")

        parts.append("\n--- Sample Data ---")
        parts.append(summary.sample_data)

        result = "\n".join(parts)

        # Ensure we don't exceed context limits
        if len(result) > self.MAX_CONTEXT_CHARS:
            result = result[: self.MAX_CONTEXT_CHARS] + "\n... (truncated)"

        return result


# Global instance
data_analyzer = DataAnalyzer()
