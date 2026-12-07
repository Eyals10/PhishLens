from scoring import score_signals
from signals import check_wording
from wording import plain_text


def kinds(subject, body):
    return {s.reason.split(" (")[0]: s.points for s in check_wording(subject, body)}


def test_plain_text_drops_tags_styles_and_extra_spaces():
    assert plain_text("<style>p{color:red}</style><p>Verify   YOUR<br>account</p>") == "verify your account"


def test_asks_for_details():
    [signal] = check_wording("", "<p>Please verify your account today.</p>")
    assert signal.points == 15 and '"verify your account"' in signal.reason


def test_subject_counts_too():
    assert [s.points for s in check_wording("Final notice", "<p>Hello</p>")] == [10]


def test_hebrew_phrases():
    signals = check_wording("החשבון שלך ייחסם", "<p>אנא אמתו את פרטיכם בקישור. קבלו את הפרס!</p>")
    assert sorted(s.points for s in signals) == [10, 15, 15]


def test_invisible_characters_dont_hide_a_phrase():
    assert [s.points for s in check_wording("", "ver​ify your acc­ount")] == [15]


def test_many_phrases_of_one_kind_make_one_signal():
    [signal] = check_wording("", "gift card, bitcoin and a wire transfer")
    assert signal.points == 15 and "(and 2 more)" in signal.reason


def test_wording_alone_stays_below_suspicious():
    body = "Verify your account within 24 hours or claim your prize with a gift card."
    result = score_signals(check_wording("Urgent action", body))
    assert (result["score"], result["verdict"]) == (25, "Safe")


def test_normal_email_has_no_wording_signals():
    assert check_wording("Lunch tomorrow?", "<p>Want to grab lunch at 12:30?</p>") == []
