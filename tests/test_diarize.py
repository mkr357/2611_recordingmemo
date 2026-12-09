"""화자 분리 결과를 전사 구간에 붙이는 부분 (모델 없이 시험)."""

from drive2notion.diarize import Turn, assign_speakers
from drive2notion.notion import transcript_paragraphs
from drive2notion.summarize import Summary
from drive2notion.transcribe import Segment, Transcript


def _w(start, end, word):
    return {"start": start, "end": end, "word": word}


def test_segments_get_speaker_labels_in_order_of_first_speech():
    turns = [Turn(0, 4, 7), Turn(4.5, 9, 3)]
    segs = [Segment(0, 4, "안녕하세요"), Segment(4.6, 9, "네 반갑습니다")]
    out, count = assign_speakers(segs, turns)
    assert count == 2
    assert [s.speaker for s in out] == ["화자 1", "화자 2"]


def test_single_speaker_gets_no_labels():
    out, count = assign_speakers([Segment(0, 3, "혼자 말함")], [Turn(0, 3, 0)])
    assert count == 1
    assert out[0].speaker is None


def test_segment_is_split_where_speaker_changes_mid_sentence():
    turns = [Turn(0, 3.0, 0), Turn(3.2, 6, 1)]
    words = [_w(0, 1, " 자료는"), _w(1, 2.9, " 준비됐어요?"), _w(3.3, 4, " 네,"), _w(4, 5.5, " 됐습니다.")]
    out, count = assign_speakers([Segment(0, 5.5, "자료는 준비됐어요? 네, 됐습니다.", words=words)], turns)
    assert count == 2
    assert [(s.speaker, s.text) for s in out] == [("화자 1", "자료는 준비됐어요?"), ("화자 2", "네, 됐습니다.")]


def test_short_blip_in_middle_is_merged_but_short_tail_starts_next_speaker():
    turns = [Turn(0, 2.0, 0), Turn(2.0, 2.3, 1), Turn(2.3, 5.0, 0), Turn(5.05, 8, 1)]
    words = [
        _w(0, 1, " 예산은"),
        _w(2.0, 2.25, " 음"),  # 가운데 짧게 튄 조각 → 앞 화자에 붙인다
        _w(2.4, 4.9, " 줄여 주세요."),
        _w(5.1, 5.4, " 그리고"),  # 맨 끝 짧은 조각 → 다음 화자의 시작
    ]
    seg = Segment(0, 5.4, "예산은 음 줄여 주세요. 그리고", words=words)
    out, _ = assign_speakers([seg, Segment(5.5, 8, "발표는 제가 할게요.")], turns)
    assert [(s.speaker, s.text) for s in out] == [
        ("화자 1", "예산은 음 줄여 주세요."),
        ("화자 2", "그리고"),
        ("화자 2", "발표는 제가 할게요."),
    ]


def test_notion_paragraphs_break_on_speaker_and_show_guessed_name():
    segs = [
        Segment(0, 2, "준비됐어요?", "화자 1"),
        Segment(2, 4, "네.", "화자 2"),
        Segment(4, 6, "목요일까지 할게요.", "화자 2"),
    ]
    paras = transcript_paragraphs(segs, names={"화자 2": "박지영 과장"})
    assert paras == [
        "[00:00:00] 화자 1: 준비됐어요?",
        "[00:00:02] 화자 2 (박지영 과장 추정): 네. 목요일까지 할게요.",
    ]


def test_transcript_json_round_trip_keeps_speaker_and_drops_words():
    t = Transcript([Segment(0, 1, "가", "화자 1", words=[_w(0, 1, "가")])], 0, 0, 1.0, speaker_count=2)
    data = t.to_json()
    assert "words" not in data["segments"][0]
    back = Transcript.from_json(data)
    assert back.segments[0].speaker == "화자 1" and back.speaker_count == 2
    assert back.labeled_text() == "[00:00] 화자 1: 가"


def test_old_summary_without_speakers_still_loads():
    s = Summary.model_validate({"title": "t", "summary": "s", "key_points": []})
    assert s.speakers == []
