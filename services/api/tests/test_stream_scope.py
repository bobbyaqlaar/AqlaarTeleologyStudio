"""A disabled stream is not evidence that the workshop step is done."""

from stream_scope import all_streams_covered, enabled_stream_types, stream_is_enabled


def test_missing_config_stays_enabled() -> None:
    assert stream_is_enabled(None, "o2c") is True
    assert stream_is_enabled([], "o2c") is True


def test_explicit_off_is_off_and_a_missing_key_stays_on() -> None:
    config = [{"type": "o2c", "enabled": False}, {"type": "p2p"}]
    assert stream_is_enabled(config, "o2c") is False
    assert stream_is_enabled(config, "p2p") is True
    assert stream_is_enabled(config, "c2m") is True


def test_disabled_stream_is_not_progress_evidence() -> None:
    config = [
        {"type": "o2c", "enabled": False},
        {"type": "p2p", "enabled": True},
    ]
    counted = enabled_stream_types(config, ["o2c", "p2p"])
    assert counted == {"p2p"}


def test_one_covered_stream_does_not_complete_the_step() -> None:
    assert all_streams_covered({"o2c", "p2p"}, {"o2c"}) is False


def test_every_required_stream_completes_the_step() -> None:
    assert all_streams_covered({"o2c", "p2p"}, {"o2c", "p2p"}) is True


def test_no_loaded_streams_is_not_complete() -> None:
    assert all_streams_covered(set(), set()) is False
