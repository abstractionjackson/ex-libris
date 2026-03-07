"""Tests for shared utility functions."""

from ex_libris.utils import format_author_name, parse_author_name


class TestParseAuthorName:
    """Tests for parse_author_name()."""

    def test_first_last(self):
        last, first, middle = parse_author_name("Frank Herbert")
        assert last == "Herbert"
        assert first == "Frank"
        assert middle is None

    def test_first_middle_last(self):
        last, first, middle = parse_author_name("Mary Wollstonecraft Shelley")
        assert last == "Shelley"
        assert first == "Mary"
        assert middle == "Wollstonecraft"

    def test_last_comma_first(self):
        last, first, middle = parse_author_name("Herbert, Frank")
        assert last == "Herbert"
        assert first == "Frank"
        assert middle is None

    def test_single_token_falls_back_to_last(self):
        last, first, middle = parse_author_name("Asimov")
        assert last == "Asimov"
        assert first is None
        assert middle is None

    def test_strips_whitespace(self):
        last, first, middle = parse_author_name("  Frank Herbert  ")
        assert last == "Herbert"
        assert first == "Frank"


class TestFormatAuthorName:
    """Tests for format_author_name()."""

    def test_first_and_last(self):
        assert format_author_name("Herbert", "Frank") == "Frank Herbert"

    def test_first_middle_last(self):
        assert format_author_name("Shelley", "Mary", "Wollstonecraft") == "Mary Wollstonecraft Shelley"

    def test_last_only(self):
        assert format_author_name("Asimov") == "Asimov"

    def test_none_parts_omitted(self):
        assert format_author_name("Herbert", None, None) == "Herbert"
