from server.scripts.chunking import parse_markdown_chunks_from_text


def test_chunker_yields_one_chunk_per_heading_block():
    markdown = """
# First Heading
This is content for the first heading.

## Second Heading
This is content for the second heading.

### Third Heading
This is content for the third heading.
"""

    chunks = parse_markdown_chunks_from_text(markdown)

    assert len(chunks) == 3
    assert chunks[0]["section_title"] == "First Heading"
    assert chunks[1]["section_title"] == "Second Heading"
    assert chunks[2]["section_title"] == "Third Heading"
    assert chunks[0]["text"].splitlines()[0].startswith("# First Heading")
    assert chunks[1]["text"].splitlines()[0].startswith("## Second Heading")
    assert chunks[2]["text"].splitlines()[0].startswith("### Third Heading")


def test_chunker_splits_long_heading_block_and_repeats_heading():
    long_body = " ".join(["This paragraph contains repeated words for testing split behavior."] * 80)
    markdown = f"""
## Password Reset
{long_body}
"""

    chunks = parse_markdown_chunks_from_text(markdown, max_words=120, min_words=40)

    assert len(chunks) > 1
    for index, chunk in enumerate(chunks):
        first_line = chunk["text"].splitlines()[0]
        assert first_line.startswith("## Password Reset")
        assert chunk["section_title"] == "Password Reset"
        assert chunk["part_index"] == index
