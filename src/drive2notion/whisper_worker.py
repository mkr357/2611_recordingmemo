"""Whisper 전사를 별도 프로세스에서 실행한다.

Mac(Apple 칩)에서는 mlx-whisper, 그 밖의 OS(Windows 등)에서는 faster-whisper를 쓴다.
사용: python -m drive2notion.whisper_worker <wav> <out.json> <model> <language> [initial_prompt]
끝나면 프로세스가 종료되므로 모델 메모리(약 3~4GB)가 바로 반환된다.
"""

from __future__ import annotations

import json
import os
import sys

# mlx 모델 이름을 faster-whisper 모델 이름으로 바꾼다 (Mac용 config를 그대로 써도 되도록)
_MLX_TO_FASTER = {
    "mlx-community/whisper-large-v3-mlx": "large-v3",
    "mlx-community/whisper-large-v3-turbo": "large-v3-turbo",
}


def _faster_model_name(model: str) -> str:
    if model in _MLX_TO_FASTER:
        return _MLX_TO_FASTER[model]
    if model.startswith("mlx-community/"):  # 다른 mlx 모델: 끝부분에서 이름만 추린다
        return model.split("/")[-1].removeprefix("whisper-").removesuffix("-mlx")
    return model  # "turbo", "large-v3" 같은 이름이나 Hugging Face 경로는 그대로


def _transcribe_mlx(wav: str, model: str, language: str, prompt: str | None) -> dict:
    import mlx_whisper

    result = mlx_whisper.transcribe(
        wav,
        path_or_hf_repo=model,
        language=language,
        initial_prompt=prompt,
        condition_on_previous_text=False,  # 같은 문장 반복 현상 방지
        word_timestamps=True,  # hallucination_silence_threshold에 필요
        hallucination_silence_threshold=2.0,  # 무음 구간의 지어낸 문장 억제
        verbose=None,
    )
    return {
        "language": result.get("language"),
        "segments": [
            {
                "start": s["start"],
                "end": s["end"],
                "text": s["text"],
                "words": [{"start": w["start"], "end": w["end"], "word": w["word"]} for w in s.get("words") or []],
            }
            for s in result.get("segments", [])
        ],
    }


def _transcribe_faster(wav: str, model: str, language: str, prompt: str | None) -> dict:
    from faster_whisper import WhisperModel

    # 기본은 CPU + int8 (그래픽카드 없이도 빠름). 쓸 만한 NVIDIA GPU가 있으면
    # DRIVE2NOTION_WHISPER_DEVICE=cuda, DRIVE2NOTION_WHISPER_COMPUTE=float16 으로 바꿀 수 있다.
    device = os.environ.get("DRIVE2NOTION_WHISPER_DEVICE", "cpu")
    compute = os.environ.get("DRIVE2NOTION_WHISPER_COMPUTE", "int8")
    m = WhisperModel(_faster_model_name(model), device=device, compute_type=compute)
    segments, info = m.transcribe(
        wav,
        language=language,
        initial_prompt=prompt,
        condition_on_previous_text=False,  # 같은 문장 반복 현상 방지
        word_timestamps=True,  # hallucination_silence_threshold에 필요
        hallucination_silence_threshold=2.0,  # 무음 구간의 지어낸 문장 억제
    )
    return {
        "language": info.language,
        "segments": [
            {
                "start": s.start,
                "end": s.end,
                "text": s.text,
                "words": [{"start": w.start, "end": w.end, "word": w.word} for w in s.words or []],
            }
            for s in segments
        ],
    }


def main() -> int:
    wav, out, model, language = sys.argv[1:5]
    prompt = sys.argv[5] if len(sys.argv) > 5 and sys.argv[5] else None

    if sys.platform == "darwin":
        result = _transcribe_mlx(wav, model, language, prompt)
    else:
        result = _transcribe_faster(wav, model, language, prompt)

    # 단어별 시각은 화자 분리 때 문장 중간에 화자가 바뀌는 곳을 찾는 데 쓴다
    segments = [
        {
            "start": round(s["start"], 2),
            "end": round(s["end"], 2),
            "text": s["text"].strip(),
            "words": [
                {"start": round(w["start"], 2), "end": round(w["end"], 2), "word": w["word"]}
                for w in s.get("words", [])
            ],
        }
        for s in result["segments"]
    ]
    with open(out, "w", encoding="utf-8") as f:
        json.dump({"language": result["language"], "segments": segments}, f, ensure_ascii=False)
    return 0


if __name__ == "__main__":
    sys.exit(main())
