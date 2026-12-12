"""Validate zero-merge checkpoints before treating staging bytes as complete."""


def restore_layout(meta, planned):
    """Return indexed intervals and their saved prefix lengths for partmap v1 or v2."""
    if not isinstance(meta, dict) or not isinstance(meta.get("progress"), list):
        raise ValueError("Invalid partmap progress")
    progress = meta["progress"]
    if meta.get("version") == 1:
        ranges = planned
    elif meta.get("version") == 2:
        spans = meta.get("ranges")
        if not isinstance(spans, list) or not len(planned) < len(spans) <= 2 * len(planned):
            raise ValueError("Invalid split partmap length")
        ranges = []
        for idx, span in enumerate(spans):
            if (not isinstance(span, list) or len(span) != 2
                    or any(type(offset) is not int for offset in span)):
                raise ValueError("Invalid split partmap interval")
            start, end = span
            ranges.append((idx, start, end))
        ordered = iter(sorted(ranges, key=lambda span: span[1]))
        for _, start, end in planned:
            _, first, last = next(ordered, (None, -1, -1))
            if first != start or not first <= last <= end:
                raise ValueError("Split partmap has gaps or overlapping ranges")
            if last < end:
                _, first, second_end = next(ordered, (None, -1, -1))
                if first != last + 1 or second_end != end:
                    raise ValueError("Invalid split boundary")
        if next(ordered, None) is not None:
            raise ValueError("Split partmap exceeds the planned layout")
    else:
        raise ValueError("Unsupported partmap version")

    if len(progress) != len(ranges):
        raise ValueError("Partmap progress does not match its layout")
    sizes = {}
    for (idx, start, end), written in zip(ranges, progress):
        if type(written) is not int or not 0 <= written <= end - start + 1:
            raise ValueError("Invalid saved prefix length")
        sizes[idx] = written
    return ranges, sizes
