"""화자 분리: 목소리가 같은 구간끼리 묶어 전사 구간마다 '화자 1', '화자 2' 표시를 붙인다.

sherpa-onnx(오픈소스)로 PC 안에서만 처리한다. 녹음은 밖으로 나가지 않는다.
- 말소리 구간 찾기: pyannote segmentation 3.0 (ONNX 변환본)
- 목소리 특징: 3D-Speaker ERes2Net
두 모델은 처음 한 번 GitHub(k2-fsa/sherpa-onnx 릴리스)에서 받는다. 가입이나 토큰은 필요 없다.
"""

from __future__ import annotations

import logging
import os
import tarfile
import time
import urllib.request
import wave
from dataclasses import dataclass
from pathlib import Path

from .transcribe import Segment, Transcript

log = logging.getLogger(__name__)

MODEL_DIR = Path(os.environ.get("DRIVE2NOTION_DIARIZATION_DIR", "~/.cache/drive2notion/diarization")).expanduser()
_RELEASES = "https://github.com/k2-fsa/sherpa-onnx/releases/download"
SEGMENTATION_DIR = "sherpa-onnx-pyannote-segmentation-3-0"
SEGMENTATION_URL = f"{_RELEASES}/speaker-segmentation-models/{SEGMENTATION_DIR}.tar.bz2"
EMBEDDING_FILE = "3dspeaker_speech_eres2net_base_sv_zh-cn_3dspeaker_16k.onnx"
# 릴리스 태그 이름의 철자(recongition)는 원래 그렇다
EMBEDDING_URL = f"{_RELEASES}/speaker-recongition-models/{EMBEDDING_FILE}"

# 한 단어짜리처럼 아주 짧게 다른 화자로 튀는 조각은 앞 화자에 붙인다
MIN_TURN_WORDS = 2
MIN_TURN_SEC = 0.6


@dataclass
class Turn:
    start: float
    end: float
    speaker: int


def _download(url: str, dst: Path) -> None:
    tmp = dst.with_name(dst.name + ".part")
    log.info("화자 분리 모델 내려받는 중: %s", url.rsplit("/", 1)[-1])
    with urllib.request.urlopen(url, timeout=120) as r, open(tmp, "wb") as f:
        while chunk := r.read(1 << 20):
            f.write(chunk)
    tmp.replace(dst)


def ensure_models(model_dir: Path = MODEL_DIR) -> tuple[Path, Path]:
    """두 모델 파일 경로를 돌려준다. 없으면 받는다."""
    model_dir.mkdir(parents=True, exist_ok=True)
    seg = model_dir / SEGMENTATION_DIR / "model.onnx"
    if not seg.exists():
        archive = model_dir / f"{SEGMENTATION_DIR}.tar.bz2"
        _download(SEGMENTATION_URL, archive)
        with tarfile.open(archive, "r:bz2") as tar:
            tar.extractall(model_dir, filter="data")
        archive.unlink(missing_ok=True)
    emb = model_dir / EMBEDDING_FILE
    if not emb.exists():
        _download(EMBEDDING_URL, emb)
    return seg, emb


def _read_wav(path: Path):  # noqa: ANN202 - numpy 배열
    import numpy as np

    with wave.open(str(path), "rb") as w:
        if w.getnchannels() != 1 or w.getsampwidth() != 2:
            raise ValueError("16비트 모노 WAV가 아닙니다.")
        rate = w.getframerate()
        data = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16)
    return data.astype(np.float32) / 32768.0, rate


def run_diarization(wav: Path, *, num_speakers: int = 0, threshold: float = 0.5) -> list[Turn]:
    """누가 언제 말했는지 (시작, 끝, 화자 번호) 목록. 화자 번호는 처음 말한 순서로 0, 1, 2…"""
    import sherpa_onnx

    seg_model, emb_model = ensure_models()
    threads = max(1, (os.cpu_count() or 2) // 2)
    config = sherpa_onnx.OfflineSpeakerDiarizationConfig(
        segmentation=sherpa_onnx.OfflineSpeakerSegmentationModelConfig(
            pyannote=sherpa_onnx.OfflineSpeakerSegmentationPyannoteModelConfig(model=str(seg_model)),
            num_threads=threads,
        ),
        embedding=sherpa_onnx.SpeakerEmbeddingExtractorConfig(model=str(emb_model), num_threads=threads),
        clustering=sherpa_onnx.FastClusteringConfig(
            num_clusters=num_speakers if num_speakers > 0 else -1, threshold=threshold
        ),
        min_duration_on=0.3,
        min_duration_off=0.5,
    )
    if not config.validate():
        raise RuntimeError("화자 분리 설정이 올바르지 않습니다 (모델 파일 확인).")
    sd = sherpa_onnx.OfflineSpeakerDiarization(config)
    samples, rate = _read_wav(wav)
    if rate != sd.sample_rate:
        raise ValueError(f"WAV 샘플레이트가 {rate}Hz입니다 ({sd.sample_rate}Hz 필요).")
    result = sd.process(samples).sort_by_start_time()

    order: dict[int, int] = {}
    turns = []
    for r in result:
        spk = order.setdefault(r.speaker, len(order))
        turns.append(Turn(float(r.start), float(r.end), spk))
    return turns


def _speaker_at(start: float, end: float, turns: list[Turn]) -> int | None:
    """구간과 가장 많이 겹치는 화자. 겹치는 화자가 없으면 1초 안의 가장 가까운 화자."""
    best, best_overlap = None, 0.0
    for t in turns:
        overlap = min(end, t.end) - max(start, t.start)
        if overlap > best_overlap:
            best, best_overlap = t.speaker, overlap
    if best is not None:
        return best
    mid = (start + end) / 2
    nearest = min(turns, key=lambda t: min(abs(mid - t.start), abs(mid - t.end)), default=None)
    if nearest and min(abs(mid - nearest.start), abs(mid - nearest.end)) <= 1.0:
        return nearest.speaker
    return None


def _split_by_words(seg: Segment, turns: list[Turn]) -> list[tuple[int | None, Segment]]:
    """단어 시각으로 한 구간 안에서 화자가 바뀌는 곳을 나눈다."""
    words = [w for w in seg.words or [] if (w.get("word") or "").strip()]
    if not words:
        return [(_speaker_at(seg.start, seg.end, turns), seg)]

    groups: list[list] = []  # [speaker, [words]]
    prev = None
    for w in words:
        spk = _speaker_at(float(w["start"]), float(w["end"]), turns)
        if spk is None:
            spk = prev
        if groups and groups[-1][0] == spk:
            groups[-1][1].append(w)
        else:
            groups.append([spk, [w]])
        prev = spk

    # 아주 짧게 튀는 조각은 앞(없으면 뒤) 조각에 붙인다
    # 단, 구간 맨 끝 조각은 다음 사람이 말을 시작한 것일 때가 많아 그대로 둔다
    merged: list[list] = []
    for i, g in enumerate(groups):
        dur = float(g[1][-1]["end"]) - float(g[1][0]["start"])
        is_last = i == len(groups) - 1
        if merged and not is_last and (len(g[1]) < MIN_TURN_WORDS and dur < MIN_TURN_SEC):
            merged[-1][1].extend(g[1])
        elif merged and merged[-1][0] == g[0]:
            merged[-1][1].extend(g[1])
        else:
            merged.append(g)
    if len(merged) > 1:
        first = merged[0]
        dur = float(first[1][-1]["end"]) - float(first[1][0]["start"])
        if len(first[1]) < MIN_TURN_WORDS and dur < MIN_TURN_SEC:
            merged[1][1][:0] = first[1]
            merged.pop(0)

    if len(merged) == 1:
        return [(merged[0][0], seg)]
    out = []
    for spk, ws in merged:
        text = "".join(w["word"] for w in ws).strip()
        out.append((spk, Segment(float(ws[0]["start"]), float(ws[-1]["end"]), text)))
    return out


def assign_speakers(segments: list[Segment], turns: list[Turn]) -> tuple[list[Segment], int]:
    """전사 구간에 화자 이름표를 붙인다. (새 구간 목록, 화자 수)를 돌려준다.

    화자가 한 명뿐이면 이름표를 붙이지 않는다.
    """
    pieces: list[tuple[int | None, Segment]] = []
    for seg in segments:
        pieces.extend(_split_by_words(seg, turns))
    # 처음 말한 순서대로 1, 2, 3… 번호를 다시 매긴다
    order: dict[int, int] = {}
    for spk, _ in pieces:
        if spk is not None:
            order.setdefault(spk, len(order) + 1)
    count = len(order)
    out = []
    for spk, seg in pieces:
        label = f"화자 {order[spk]}" if (count >= 2 and spk is not None) else None
        out.append(Segment(seg.start, seg.end, seg.text, label))
    return out, count


def add_speakers(
    transcript: Transcript, wav: Path, *, num_speakers: int = 0, threshold: float = 0.5
) -> Transcript:
    """화자 분리를 해서 transcript를 새로 만든다. 실패하면 경고만 남기고 원래 transcript를 돌려준다."""
    started = time.monotonic()
    try:
        turns = run_diarization(wav, num_speakers=num_speakers, threshold=threshold)
    except Exception as e:  # noqa: BLE001 - 화자 분리가 안 돼도 전사·정리는 계속한다
        log.warning("화자 분리 실패, 화자 표시 없이 진행합니다: %s", e)
        return transcript
    segments, count = assign_speakers(transcript.segments, turns)
    log.info("화자 분리 완료: %d명, %.1f초", count, time.monotonic() - started)
    return Transcript(
        segments,
        transcript.removed_hallucination,
        transcript.removed_repeat,
        transcript.elapsed_sec,
        speaker_count=count,
    )
