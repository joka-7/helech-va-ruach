"""Tests for app/process_memory.py."""

import pytest

from app.process_memory import current_memory, parse_status

STATUS = "Name:\tuvicorn\nVmHWM:\t  387072 kB\nVmRSS:\t  325632 kB\nThreads:\t4\n"


class TestParseStatus:
    def test_reads_resident_and_peak_in_megabytes(self):
        assert parse_status(STATUS) == {"residentMb": 318, "peakMb": 378}

    @pytest.mark.parametrize(
        "text",
        [
            "",
            "VmRSS:\t100 kB\n",  # no peak
            "VmHWM:\t100 kB\n",  # no resident
            "VmRSS:\tmany kB\nVmHWM:\t1 kB\n",  # not a number
            "VmRSS:\t100 MB\nVmHWM:\t1 kB\n",  # not kilobytes
        ],
    )
    def test_is_none_when_a_figure_is_missing_or_malformed(self, text):
        assert parse_status(text) is None


class TestCurrentMemory:
    def test_reads_the_given_status_file(self, tmp_path):
        path = tmp_path / "status"
        path.write_text(STATUS)
        assert current_memory(path) == {"residentMb": 318, "peakMb": 378}

    def test_is_none_where_there_is_no_proc(self, tmp_path):
        assert current_memory(tmp_path / "missing") is None
