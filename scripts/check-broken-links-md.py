#!/usr/bin/env python
"""Check for broken links in markdown files using linkcheckmd.

This script uses the linkcheckmd tool to validate URLs in markdown files,
filters results based on configuration (whitelist, status codes), and reports
any errors found.
"""

import re
import subprocess
import sys
from typing import Dict, List

# Configuration constants
TOO_MANY_REQUESTS_STATUS = 429
WHITELIST_DOMAINS = [
    "localhost",
    "127.0.0.1",
]


def run_linkcheck_command() -> tuple[int, str]:
    """Execute the linkcheckmd command on all markdown files.

    Returns:
        Tuple of (exit_code, output_string) from linkcheckmd

    Raises:
        FileNotFoundError: If linkcheckmd is not installed
    """
    try:
        result = subprocess.run(
            ["linkcheckmd", "."],
            capture_output=True,
            text=True,
            timeout=300,
        )
        return result.returncode, result.stdout + result.stderr
    except FileNotFoundError:
        print("[ERROR] linkcheckmd not found. Install with: pip install linkcheckmd")
        sys.exit(1)


def extract_link_info(line: str) -> Dict[str, str] | None:
    """Parse a linkcheckmd output line and extract link information.

    Expected format: (status_code) filename | url
    Example: (404) docs/guide.md | https://example.com/missing

    Args:
        line: A single line from linkcheckmd output

    Returns:
        Dictionary with keys: 'status_code', 'file', 'url'
        None if line cannot be parsed
    """
    # Pattern: (status_code) filename | url
    pattern = r"\((\d+)\)\s+([^|]+)\|\s*(.+)"
    match = re.match(pattern, line.strip())

    if not match:
        return None

    status_code, filename, url = match.groups()
    return {
        "status_code": int(status_code),
        "file": filename.strip(),
        "url": url.strip(),
    }


def is_url_whitelisted(url: str) -> bool:
    """Check if a URL should be ignored based on whitelist.

    Args:
        url: The URL to check

    Returns:
        True if URL should be whitelisted, False otherwise
    """
    for domain in WHITELIST_DOMAINS:
        if domain in url:
            return True
    return False


def filter_errors(error_lines: List[str]) -> List[Dict[str, str]]:
    """Filter and parse error lines from linkcheckmd output.

    Filters out:
        - HTTP 429 (Too Many Requests) responses
        - Malformed lines that don't match expected format

    Args:
        error_lines: List of output lines from linkcheckmd

    Returns:
        List of error dictionaries with flagged issues
    """
    flagged_errors = []

    for line in error_lines:
        line = line.strip()

        if not line:
            continue

        # Skip lines that don't start with '('
        if not line.startswith("("):
            continue

        # Parse the line using regex
        link_info = extract_link_info(line)

        if not link_info:
            continue

        # Skip HTTP 429 (Too Many Requests)
        if link_info["status_code"] == TOO_MANY_REQUESTS_STATUS:
            continue

        # Skip whitelisted URLs (FIXED: was inverted logic before)
        if is_url_whitelisted(link_info["url"]):
            continue

        flagged_errors.append(link_info)

    return flagged_errors


def report_results(flagged_errors: List[Dict]) -> int:
    """Report results and return appropriate exit code.

    Args:
        flagged_errors: List of error dictionaries to report

    Returns:
        0 if no errors, 1 if errors were found
    """
    if not flagged_errors:
        print("[II] All links are ok.")
        return 0

    print("[EE] Errors flagged for the following URLs:")
    for error in flagged_errors:
        print(
            f" File: {error['file']} "
            f"| URL: {error['url']} "
            f"| Status: {error['status_code']}"
        )

    return 1


def process_log() -> None:
    """Run the link check command and process the output.

    Executes linkcheckmd, filters results based on configuration,
    and reports any flagged errors.

    Raises:
        SystemExit: Exits with code 1 if errors are found (FIXED: was os._exit)
    """
    exit_code, output = run_linkcheck_command()

    if exit_code == 0:
        print("[II] All links are ok.")
        return

    # Filter and process errors
    error_lines = output.splitlines()
    flagged_errors = filter_errors(error_lines)

    # Report results and exit appropriately
    result_code = report_results(flagged_errors)
    if result_code != 0:
        # FIXED: Changed from os._exit(1) to sys.exit(1) for safe termination
        sys.exit(result_code)


if __name__ == "__main__":
    process_log()
