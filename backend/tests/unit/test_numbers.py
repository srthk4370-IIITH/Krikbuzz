import pytest

from app.engine.types import InningsState


def make_innings(**changes) -> InningsState:
    values = {
        "number": 1, "batting_team": 1, "bowling_team": 2,
        "striker": 1, "non_striker": 2, "next_batter_index": 2,
    }
    return InningsState(**(values | changes))


@pytest.mark.parametrize(
    ("legal_balls", "text"),
    [(0, "0.0"), (5, "0.5"), (6, "1.0"), (45, "7.3"), (75, "12.3"), (120, "20.0")],
)
def test_overs_text(legal_balls, text):
    assert make_innings(legal_balls=legal_balls).overs_text == text


@pytest.mark.parametrize(
    ("legal_balls", "over"), [(0, 1), (5, 1), (6, 2), (119, 20), (120, 20)]
)
def test_current_over_is_the_next_balls_over(legal_balls, over):
    assert make_innings(legal_balls=legal_balls).current_over == over


def test_run_rate_uses_balls_not_overs_text():
    # 100 / 12.3 would wrongly give 8.13
    assert make_innings(runs=100, legal_balls=75).run_rate == 8.0


def test_run_rate_with_no_balls():
    assert make_innings().run_rate == 0


def test_required_rate():
    inn = make_innings(number=2, target=161, runs=81, legal_balls=60)
    assert inn.balls_left == 60
    assert inn.required_rate == 8.0


def test_required_rate_is_none_without_target_or_balls():
    assert make_innings().required_rate is None
    assert make_innings(target=100, legal_balls=120).required_rate is None
